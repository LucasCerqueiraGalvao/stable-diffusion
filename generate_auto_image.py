#!/usr/bin/env python3
"""Run a ComfyUI workflow headlessly by editing prompt nodes by title."""

from __future__ import annotations

import argparse
import contextlib
import json
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import urlparse


MAIN_POSITIVE_TITLE = "Positive Prompt (Main)"
MAIN_NEGATIVE_TITLE = "Negative Prompt (Main)"
FACE_POSITIVE_TITLE = "Positive Prompt (Face)"
FACE_NEGATIVE_TITLE = "Negative Prompt (Face)"

UI_ONLY_TYPES = {"Note", "PrimitiveNode", "Reroute"}
MAX_SEED = 18446744073709551615
CONTROL_AFTER_GENERATE_VALUES = {"fixed", "increment", "decrement", "randomize"}
COMFYUI_STARTUP_TIMEOUT_SECONDS = 180.0
COMFYUI_SHUTDOWN_TIMEOUT_SECONDS = 15.0
LOCAL_COMFY_HOSTS = {"127.0.0.1", "localhost", "::1"}


@dataclass
class ManagedComfyServer:
    process: subprocess.Popen[str] | None
    started_by_script: bool
    stdout_log_path: Path | None = None
    stderr_log_path: Path | None = None


RUNTIME_CONFIG = Path(__file__).resolve().parent / "comfy-runtime.json"


def load_runtime() -> dict[str, Any] | None:
    """Optional separate ComfyUI runtime (see comfy-runtime.json); None keeps ComfyUI/."""
    if not RUNTIME_CONFIG.is_file():
        return None
    config = json.loads(RUNTIME_CONFIG.read_text(encoding="utf-8"))
    base = RUNTIME_CONFIG.parent

    def resolve(value: str) -> str:
        return str((base / value).resolve()) if (base / value).exists() else value

    return {
        "root": (base / config["root"]).resolve(),
        "python": (base / config["python"]).resolve(),
        "args": [resolve(arg) for arg in config.get("args", [])],
        "default_workflow": (base / config["default_workflow"]).resolve()
        if config.get("default_workflow") else None,
    }


def default_workflow_path() -> Path:
    runtime = load_runtime()
    if runtime and runtime["default_workflow"]:
        return runtime["default_workflow"]
    return (
        Path(__file__).resolve().parent
        / "ComfyUI"
        / "user"
        / "default"
        / "workflows"
        / "Auto Image 2.json"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Inject prompts into a ComfyUI workflow and run it through the local API."
        )
    )
    parser.add_argument("--main-prompt", required=True, help="Positive main prompt.")
    parser.add_argument("--face-prompt", required=True, help="Positive face prompt.")
    parser.add_argument(
        "--negative-prompt",
        required=True,
        help="Negative prompt for the main prompt and, by default, the face prompt too.",
    )
    parser.add_argument(
        "--face-negative-prompt",
        help="Optional face-specific negative prompt. Defaults to --negative-prompt.",
    )
    parser.add_argument(
        "--workflow",
        type=Path,
        default=default_workflow_path(),
        help="Path to the ComfyUI workflow JSON.",
    )
    parser.add_argument(
        "--server",
        default="http://127.0.0.1:8188",
        help="Base URL for the ComfyUI server.",
    )
    parser.add_argument(
        "--prefix",
        help="Filename prefix for the generated image. Defaults to the workflow name plus a timestamp.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="Optional base seed. When set, every seed-capable node gets a deterministic increment from this value.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=1800,
        help="Maximum time to wait for the workflow to finish.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=1.0,
        help="Polling interval while waiting for completion.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON with paths, prompt_id, time, and seeds.",
    )
    parser.add_argument(
        "--dump-api-json",
        type=Path,
        help="Optional path to write the converted API prompt JSON before execution.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build the API prompt and print metadata without queueing the workflow.",
    )
    return parser.parse_args()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req) as response:
            return json.load(response)
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} while POSTing to {url}: {body}") from exc


def get_json(url: str) -> Any:
    try:
        with request.urlopen(url) as response:
            return json.load(response)
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} while GET {url}: {body}") from exc


def normalize_server_url(server: str) -> str:
    return server.rstrip("/")


def detect_comfy_root(workflow_path: Path) -> Path:
    workflow_path = workflow_path.resolve()
    for parent in [workflow_path.parent, *workflow_path.parents]:
        if (parent / "main.py").exists() and (parent / "server.py").exists():
            return parent
    raise RuntimeError(
        f"Could not find the ComfyUI root above workflow {workflow_path}."
    )


def parse_server_endpoint(server: str) -> tuple[str, int]:
    parsed = urlparse(server)
    host = parsed.hostname or "127.0.0.1"
    if parsed.port is not None:
        return host, parsed.port
    if parsed.scheme == "https":
        return host, 443
    return host, 8188


def is_local_server_url(server: str) -> bool:
    host, _ = parse_server_endpoint(server)
    return host.lower() in LOCAL_COMFY_HOSTS


def server_healthcheck(server: str) -> bool:
    try:
        get_json(f"{server}/system_stats")
        return True
    except Exception:
        return False


def comfy_python_path(comfy_root: Path) -> Path:
    runtime = load_runtime()
    if runtime:
        return runtime["python"]
    candidates = [
        comfy_root / "venv" / "Scripts" / "python.exe",
        comfy_root / "python_embeded" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable).resolve()


def start_managed_comfy_server(comfy_root: Path, server: str) -> ManagedComfyServer:
    host, port = parse_server_endpoint(server)
    logs_dir = comfy_root / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stdout_log_path = logs_dir / "comfyui.auto.out.log"
    stderr_log_path = logs_dir / "comfyui.auto.err.log"
    runtime = load_runtime()
    # The runtime's own venv always wins: callers such as older Dream Weaver builds may
    # override comfy_python_path with the original ComfyUI venv, which cannot boot it.
    python_path = runtime["python"] if runtime else comfy_python_path(comfy_root)
    command = [str(python_path), "main.py", "--listen", host, "--port", str(port)]
    if runtime:
        # The runtime serves the original models and writes to the original output,
        # so saved image paths still resolve under comfy_root.
        command += runtime["args"]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    with stdout_log_path.open("a", encoding="utf-8") as stdout_log, stderr_log_path.open(
        "a", encoding="utf-8"
    ) as stderr_log:
        process = subprocess.Popen(
            command,
            cwd=str(runtime["root"] if runtime else comfy_root),
            stdout=stdout_log,
            stderr=stderr_log,
            creationflags=creationflags,
        )

    deadline = time.perf_counter() + COMFYUI_STARTUP_TIMEOUT_SECONDS
    while time.perf_counter() < deadline:
        if server_healthcheck(server):
            return ManagedComfyServer(
                process=process,
                started_by_script=True,
                stdout_log_path=stdout_log_path,
                stderr_log_path=stderr_log_path,
            )

        exit_code = process.poll()
        if exit_code is not None:
            raise RuntimeError(
                "ComfyUI exited while starting "
                f"(code {exit_code}). Check logs: {stdout_log_path} and {stderr_log_path}"
            )

        time.sleep(1.0)

    with contextlib.suppress(Exception):
        process.terminate()
    with contextlib.suppress(Exception):
        process.wait(timeout=COMFYUI_SHUTDOWN_TIMEOUT_SECONDS)

    raise RuntimeError(
        "Timed out waiting for the local ComfyUI server to start at "
        f"{server}. Check logs: {stdout_log_path} and {stderr_log_path}"
    )


def stop_managed_comfy_server(managed_server: ManagedComfyServer) -> bool:
    if not managed_server.started_by_script or managed_server.process is None:
        return False

    process = managed_server.process
    if process.poll() is not None:
        return False

    process.terminate()
    try:
        process.wait(timeout=COMFYUI_SHUTDOWN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        with contextlib.suppress(Exception):
            process.wait(timeout=5.0)
    return True


def ensure_comfy_server(comfy_root: Path, server: str) -> ManagedComfyServer:
    if server_healthcheck(server):
        return ManagedComfyServer(process=None, started_by_script=False)

    if not is_local_server_url(server):
        raise RuntimeError(
            f"ComfyUI server is not responding at {server}. Start it and try again."
        )

    return start_managed_comfy_server(comfy_root, server)


def sanitize_prefix(text: str) -> str:
    collapsed = re.sub(r"\s+", "_", text.strip())
    sanitized = re.sub(r"[^A-Za-z0-9_.-]", "_", collapsed)
    sanitized = re.sub(r"_+", "_", sanitized).strip("._")
    return sanitized or "AutoImage"


def default_prefix(workflow_path: Path) -> str:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return f"{sanitize_prefix(workflow_path.stem)}_{stamp}"


def find_nodes_by_type(workflow: dict[str, Any], node_type: str) -> list[dict[str, Any]]:
    return [node for node in workflow.get("nodes", []) if node.get("type") == node_type]


def find_node_by_title(
    workflow: dict[str, Any], title: str, expected_type: str | None = None
) -> dict[str, Any]:
    matches = [
        node
        for node in workflow.get("nodes", [])
        if node.get("title") == title
        and (expected_type is None or node.get("type") == expected_type)
    ]
    if not matches:
        hint = f" of type {expected_type}" if expected_type else ""
        raise RuntimeError(f"Could not find node titled '{title}'{hint}.")
    if len(matches) > 1:
        raise RuntimeError(f"Found multiple nodes titled '{title}'. Keep titles unique.")
    return matches[0]


def set_primitive_text(workflow: dict[str, Any], title: str, text: str) -> None:
    node = find_node_by_title(workflow, title, expected_type="PrimitiveNode")
    widget_values = node.setdefault("widgets_values", [])
    if not widget_values:
        widget_values.append(text)
    else:
        widget_values[0] = text


def link_map(workflow: dict[str, Any]) -> dict[int, list[Any]]:
    return {int(link[0]): link for link in workflow.get("links", [])}


def node_map(workflow: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {int(node["id"]): node for node in workflow.get("nodes", [])}


def get_input_metadata(node_info: dict[str, Any], input_name: str) -> dict[str, Any]:
    inputs = node_info.get("input", {})
    for section in ("required", "optional"):
        section_inputs = inputs.get(section, {})
        if input_name in section_inputs:
            spec = section_inputs[input_name]
            if (
                isinstance(spec, list)
                and len(spec) > 1
                and isinstance(spec[1], dict)
            ):
                return spec[1]
            return {}
    return {}


def extract_widget_state(
    node: dict[str, Any], node_info: dict[str, Any] | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_values = node.get("widgets_values") or []
    if isinstance(raw_values, dict):
        return dict(raw_values), {}

    values = list(raw_values)
    mapped: dict[str, Any] = {}
    after_generate: dict[str, Any] = {}
    cursor = 0

    for input_def in node.get("inputs", []):
        widget = input_def.get("widget")
        if not widget:
            continue
        if cursor >= len(values):
            break

        input_name = input_def["name"]
        mapped[input_name] = values[cursor]
        cursor += 1

        metadata = get_input_metadata(node_info or {}, input_name)
        next_value = values[cursor] if cursor < len(values) else None
        has_inline_control_widget = (
            input_name == "seed"
            and next_value in CONTROL_AFTER_GENERATE_VALUES
        )
        if (
            metadata.get("control_after_generate") or has_inline_control_widget
        ) and cursor < len(values):
            after_generate[input_name] = values[cursor]
            cursor += 1

    return mapped, after_generate


def primitive_value(node: dict[str, Any]) -> Any:
    values = node.get("widgets_values") or []
    if isinstance(values, dict):
        if len(values) == 1:
            return next(iter(values.values()))
        raise RuntimeError(
            f"Primitive node '{node.get('title')}' uses a widget dict that is not supported."
        )
    if not values:
        raise RuntimeError(f"Primitive node '{node.get('title')}' has no widget value.")
    return values[0]


def upstream_executable_nodes(
    source_node_id: int,
    nodes_by_id: dict[int, dict[str, Any]],
    links_by_id: dict[int, list[Any]],
) -> list[int]:
    source_node = nodes_by_id[source_node_id]
    source_type = source_node.get("type")

    if source_type == "PrimitiveNode":
        return []

    if source_type == "Reroute":
        input_links = [
            input_def.get("link")
            for input_def in source_node.get("inputs", [])
            if input_def.get("link") is not None
        ]
        if not input_links:
            return []
        upstream_link = links_by_id[int(input_links[0])]
        return upstream_executable_nodes(int(upstream_link[1]), nodes_by_id, links_by_id)

    return [source_node_id]


def collect_execution_order(
    workflow: dict[str, Any],
) -> list[int]:
    nodes_by_id = node_map(workflow)
    links_by_id = link_map(workflow)
    save_nodes = find_nodes_by_type(workflow, "SaveImage")
    if not save_nodes:
        raise RuntimeError("The workflow does not contain a SaveImage node.")

    ordered: list[int] = []
    seen: set[int] = set()

    def visit(node_id: int) -> None:
        if node_id in seen:
            return

        node = nodes_by_id[node_id]
        if node.get("type") in UI_ONLY_TYPES:
            return

        for input_def in node.get("inputs", []):
            incoming_link_id = input_def.get("link")
            if incoming_link_id is None:
                continue
            link = links_by_id[int(incoming_link_id)]
            for upstream_id in upstream_executable_nodes(
                int(link[1]), nodes_by_id, links_by_id
            ):
                visit(upstream_id)

        seen.add(node_id)
        ordered.append(node_id)

    for save_node in save_nodes:
        visit(int(save_node["id"]))

    return ordered


def resolve_link_value(
    incoming_link_id: int,
    nodes_by_id: dict[int, dict[str, Any]],
    links_by_id: dict[int, list[Any]],
) -> Any:
    link = links_by_id[int(incoming_link_id)]
    source_node_id = int(link[1])
    source_slot = int(link[2])
    source_node = nodes_by_id[source_node_id]
    source_type = source_node.get("type")

    if source_type == "PrimitiveNode":
        return primitive_value(source_node)

    if source_type == "Reroute":
        input_links = [
            input_def.get("link")
            for input_def in source_node.get("inputs", [])
            if input_def.get("link") is not None
        ]
        if not input_links:
            raise RuntimeError("Found a Reroute node without an upstream link.")
        return resolve_link_value(int(input_links[0]), nodes_by_id, links_by_id)

    return [str(source_node_id), source_slot]


def build_seed_plan(
    ordered_node_ids: list[int],
    nodes_by_id: dict[int, dict[str, Any]],
    object_info: dict[str, Any],
    explicit_seed: int | None,
) -> dict[int, int]:
    plan: dict[int, int] = {}
    system_random = random.SystemRandom()

    seed_nodes: list[int] = []
    for node_id in ordered_node_ids:
        node = nodes_by_id[node_id]
        if any(
            input_def.get("name") == "seed" and input_def.get("widget")
            for input_def in node.get("inputs", [])
        ):
            seed_nodes.append(node_id)

    if explicit_seed is not None:
        normalized = explicit_seed % (MAX_SEED + 1)
        for offset, node_id in enumerate(seed_nodes):
            plan[node_id] = (normalized + offset) % (MAX_SEED + 1)
        return plan

    for node_id in seed_nodes:
        node = nodes_by_id[node_id]
        node_info = object_info.get(node["type"])
        widget_values, after_generate = extract_widget_state(node, node_info)
        if after_generate.get("seed") == "randomize":
            plan[node_id] = system_random.randrange(0, MAX_SEED + 1)
        elif "seed" in widget_values:
            plan[node_id] = int(widget_values["seed"])

    return plan


def build_api_prompt(
    workflow: dict[str, Any],
    object_info: dict[str, Any],
    filename_prefix: str,
    explicit_seed: int | None,
) -> tuple[dict[str, Any], dict[int, int]]:
    nodes_by_id = node_map(workflow)
    links_by_id = link_map(workflow)
    ordered_node_ids = collect_execution_order(workflow)
    seed_plan = build_seed_plan(ordered_node_ids, nodes_by_id, object_info, explicit_seed)

    prompt: dict[str, Any] = {}

    for node_id in ordered_node_ids:
        node = nodes_by_id[node_id]
        node_type = node["type"]
        node_info = object_info.get(node_type)
        widget_values, _ = extract_widget_state(node, node_info)
        api_inputs: dict[str, Any] = {}

        for input_def in node.get("inputs", []):
            input_name = input_def["name"]
            incoming_link_id = input_def.get("link")

            if incoming_link_id is not None:
                api_inputs[input_name] = resolve_link_value(
                    int(incoming_link_id), nodes_by_id, links_by_id
                )
                continue

            if not input_def.get("widget"):
                continue

            if input_name == "seed" and node_id in seed_plan:
                api_inputs[input_name] = seed_plan[node_id]
                continue

            if input_name == "filename_prefix":
                api_inputs[input_name] = filename_prefix
                continue

            if input_name in widget_values:
                api_inputs[input_name] = widget_values[input_name]

        title = node.get("title") or (node_info or {}).get("display_name") or node_type
        prompt[str(node_id)] = {
            "class_type": node_type,
            "inputs": api_inputs,
            "_meta": {"title": title},
        }

    return prompt, seed_plan


def wait_for_history(
    server: str, prompt_id: str, timeout_seconds: float, poll_interval: float
) -> dict[str, Any]:
    deadline = time.perf_counter() + timeout_seconds
    history_url = f"{server}/history/{prompt_id}"

    while time.perf_counter() < deadline:
        result = get_json(history_url)
        if result:
            if isinstance(result, dict) and prompt_id in result:
                return result[prompt_id]
            return result
        time.sleep(poll_interval)

    raise TimeoutError(
        f"Timed out after {timeout_seconds:.1f}s waiting for prompt {prompt_id}."
    )


def output_root_for_type(comfy_root: Path, output_type: str) -> Path:
    if output_type == "temp":
        return comfy_root / "temp"
    return comfy_root / "output"


def extract_saved_images(history_entry: dict[str, Any], comfy_root: Path) -> list[str]:
    outputs = history_entry.get("outputs", {})
    image_paths: list[str] = []

    for node_id in sorted(outputs, key=lambda value: int(value)):
        node_output = outputs[node_id]
        for image in node_output.get("images", []):
            root = output_root_for_type(comfy_root, image.get("type", "output"))
            subfolder = image.get("subfolder") or ""
            path = root / subfolder / image["filename"]
            image_paths.append(str(path.resolve()))

    return image_paths


def run_workflow(args: argparse.Namespace) -> dict[str, Any]:
    workflow_path = args.workflow.resolve()
    if not workflow_path.exists():
        raise RuntimeError(f"Workflow not found: {workflow_path}")

    comfy_root = detect_comfy_root(workflow_path)
    server = normalize_server_url(args.server)
    managed_server = ensure_comfy_server(comfy_root, server)
    server_started = managed_server.started_by_script
    server_stopped = False

    try:
        object_info = get_json(f"{server}/object_info")
        workflow = load_json(workflow_path)

        face_negative = args.face_negative_prompt or args.negative_prompt
        set_primitive_text(workflow, MAIN_POSITIVE_TITLE, args.main_prompt)
        set_primitive_text(workflow, MAIN_NEGATIVE_TITLE, args.negative_prompt)
        set_primitive_text(workflow, FACE_POSITIVE_TITLE, args.face_prompt)
        set_primitive_text(workflow, FACE_NEGATIVE_TITLE, face_negative)

        filename_prefix = sanitize_prefix(args.prefix or default_prefix(workflow_path))
        api_prompt, seed_plan = build_api_prompt(
            workflow=workflow,
            object_info=object_info,
            filename_prefix=filename_prefix,
            explicit_seed=args.seed,
        )

        if args.dump_api_json:
            args.dump_api_json.write_text(
                json.dumps(api_prompt, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

        result: dict[str, Any] = {
            "workflow_path": str(workflow_path),
            "filename_prefix": filename_prefix,
            "seed_plan": {str(node_id): seed for node_id, seed in seed_plan.items()},
            "api_node_count": len(api_prompt),
            "server_started": server_started,
        }
        if managed_server.stdout_log_path:
            result["server_stdout_log_path"] = str(
                managed_server.stdout_log_path.resolve()
            )
        if managed_server.stderr_log_path:
            result["server_stderr_log_path"] = str(
                managed_server.stderr_log_path.resolve()
            )

        if args.dry_run:
            result["dry_run"] = True
            return result

        start = time.perf_counter()
        queue_response = post_json(f"{server}/prompt", {"prompt": api_prompt})
        prompt_id = queue_response.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(f"Unexpected queue response: {queue_response}")

        history_entry = wait_for_history(
            server=server,
            prompt_id=prompt_id,
            timeout_seconds=args.timeout_seconds,
            poll_interval=args.poll_interval,
        )
        elapsed = time.perf_counter() - start
        image_paths = extract_saved_images(history_entry, comfy_root)
        if not image_paths:
            raise RuntimeError(
                "Workflow finished but no saved images were found in history."
            )

        result.update(
            {
                "prompt_id": prompt_id,
                "elapsed_seconds": round(elapsed, 2),
                "image_paths": image_paths,
                "primary_image_path": image_paths[-1],
            }
        )
        return result
    finally:
        server_stopped = stop_managed_comfy_server(managed_server)
        if "result" in locals():
            result["server_stopped"] = server_stopped


def print_result(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    if result.get("dry_run"):
        print(f"workflow_path: {result['workflow_path']}")
        print(f"filename_prefix: {result['filename_prefix']}")
        print(f"api_node_count: {result['api_node_count']}")
        if result.get("seed_plan"):
            print("seed_plan:")
            for node_id, seed in result["seed_plan"].items():
                print(f"  {node_id}: {seed}")
        return

    print(f"prompt_id: {result['prompt_id']}")
    print(f"elapsed_seconds: {result['elapsed_seconds']}")
    print(f"primary_image_path: {result['primary_image_path']}")
    if result.get("seed_plan"):
        print("seed_plan:")
        for node_id, seed in result["seed_plan"].items():
            print(f"  {node_id}: {seed}")


def main() -> int:
    args = parse_args()
    try:
        result = run_workflow(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print_result(result, as_json=args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Stable Diffusion Workspace

This repository is the user's main Stable Diffusion workspace built around a vendored copy of ComfyUI plus selected custom nodes and a small local automation layer.

The goal of this monorepo is to keep the working code and project structure in one place while excluding heavyweight or machine-local artifacts such as models, generated outputs, caches, logs, databases, and virtual environments.

## What Is Included

- `generate_auto_image.py`: local automation script for running a ComfyUI workflow headlessly through the local API
- `ComfyUI/`: vendored ComfyUI codebase
- `ComfyUI/custom_nodes/`: vendored custom node packages used by this workspace
- `ComfyUI/user/default/workflows/Auto Image 1.json`
- `ComfyUI/user/default/workflows/Auto Image 2.json`
- `ComfyUI/constraints.txt`: local environment pinning currently used in this workspace

## Third-Party Components

This repository contains third-party source code copied into the tree on purpose. The original license files and notices are preserved in their component directories.

Included upstream components currently are:

- `ComfyUI`
- `ComfyUI-Manager`
- `ComfyUI-Crystools`
- `comfyui-easy-use`
- `comfyui-impact-pack`
- `comfyui-impact-subpack`
- `comfyui-inspire-pack`
- `rgthree-comfy`

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for licenses and [UPSTREAM_SOURCES.md](UPSTREAM_SOURCES.md) for origin and snapshot details.

## What Is Not Versioned

The repository intentionally ignores local or heavyweight data, including:

- `ComfyUI/models/`
- `ComfyUI/output/`
- `ComfyUI/temp/`
- `ComfyUI/logs/`
- `ComfyUI/venv/`
- most of `ComfyUI/input/`
- most of `ComfyUI/user/`
- runtime caches, local configs, snapshots, databases, and other machine-specific files inside custom nodes

The only files kept under `ComfyUI/user/` are the project workflows in `ComfyUI/user/default/workflows/`.

## Reproducing the Environment

1. Install Python 3.10+ on Windows.
2. Create a virtual environment, for example:
   - `py -3.10 -m venv ComfyUI\venv`
3. Activate it:
   - `ComfyUI\venv\Scripts\activate`
4. Upgrade pip and install core dependencies:
   - `python -m pip install --upgrade pip`
   - `pip install -r ComfyUI\requirements.txt`
5. If you want to reuse the current Torch pinning from this workspace, apply the local constraints in `ComfyUI\constraints.txt`.
6. Install any extra dependencies required by the vendored custom nodes as needed.
7. Place your model files manually under `ComfyUI\models\`.
8. Start ComfyUI from `ComfyUI\main.py`, or use `generate_auto_image.py` for the headless workflow flow.

## Running the Local Script

`generate_auto_image.py` reads `comfy-runtime.json`. With that file present it
defaults to `ComfyUI/user/default/workflows/Dream Weaver - Anima Fast.json` and,
when it has to start a server, boots the separate runtime described there instead
of `ComfyUI/main.py`. Without the file it falls back to `Auto Image 2.json` on the
original ComfyUI.

Example:

```powershell
python .\generate_auto_image.py --main-prompt "..." --face-prompt "..." --negative-prompt "..."
```

Pass `--workflow` to run another workflow, for example
`ComfyUI/user/default/workflows/Auto Image 2.json` (WAI Illustrious v16). Both
model families run on the new runtime; restart the server before switching between
them (see below).

Generated images are written by ComfyUI under `ComfyUI/output/`, which stays out of version control.

## Anima runtime (2026-12-12)

The original ComfyUI cannot load Anima. `runtime/` (ignored by Git) holds a
separate ComfyUI at commit `6e6edc66` with its own venv (torch 2.10 cu128) and a
newer Impact Pack; the other custom nodes are junctions to `ComfyUI/custom_nodes`.
`runtime/extra-model-paths.yaml` points it at `ComfyUI/models`, and the server
writes to `ComfyUI/output`, so models, workflows and outputs stay where they were.
The original ComfyUI and its venv are unchanged.

Run `./Start-Anima-ComfyUI.ps1` for the interactive UI at <http://127.0.0.1:8188>.
Use one server at a time on port 8188. Switching from Anima to WAI in the same
process hit a ComfyUI model-cache error (`NoneType.model_size`), so restart the
server between model families.

Anima files come from the official `circlestone-labs/Anima` repository at revision
`1bb9a04` (SHA256 in `ComfyUI/output/anima-comparison/manifest.json`):
`anima-aesthetic-v1.0.safetensors`, `qwen_3_06b_base.safetensors` and
`qwen_image_vae.safetensors`.

### Workflows

- `Dream Weaver - Anima Fast.json` (default): Anima Aesthetic v1.0, no LoRAs,
  er_sde + simple, 30 steps, CFG 4, 896x1344, one Face Detailer pass (guide 768,
  denoise 0.35). No upscale or hires. About 35 s per image once the model is loaded.
- `Auto Image 2 - Anima Aesthetic Tuned.json`: the full pipeline tuned from the
  model card. Hires 1.25x (1120x1680, inside the documented 1536^2 range) at denoise
  0.35, two face passes, then a 4x model + lanczos resize to 1344x2016.
- `Auto Image 2 - Anima Aesthetic.json`: the first comparison copy with WAI's
  sampler settings. Kept for provenance only.
- `Auto Image 2 - Simple.json` and `Auto Image 2 - Anima Aesthetic Simple.json`:
  base generation only, used in the speed comparison.

The scripts that build these workflows and run the comparisons are in
`ComfyUI/output/anima-comparison/v2/`. Results are archived in
`dream-weaver/benchmarks/results/image-generation/2026-12-12-anima`.

## Licensing Note

There is intentionally no single `LICENSE` file at the repository root right now.

This workspace mixes original local files with vendored third-party components under different licenses, including GPLv3, AGPLv3, and MIT. Preserve the per-component license files and review the licensing implications before publishing or redistributing the repository.

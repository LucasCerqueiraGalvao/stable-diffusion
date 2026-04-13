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

The local script defaults to `ComfyUI/user/default/workflows/Auto Image 2.json`.

Example:

```powershell
python .\generate_auto_image.py --main-prompt "..." --face-prompt "..." --negative-prompt "..."
```

Generated images are written by ComfyUI under `ComfyUI/output/`, which stays out of version control.

## Licensing Note

There is intentionally no single `LICENSE` file at the repository root right now.

This workspace mixes original local files with vendored third-party components under different licenses, including GPLv3, AGPLv3, and MIT. Preserve the per-component license files and review the licensing implications before publishing or redistributing the repository.

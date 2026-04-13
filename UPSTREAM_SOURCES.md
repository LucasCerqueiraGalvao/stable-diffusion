# Upstream Sources

This document records the source snapshots that existed locally before the repository was converted into a single-root monorepo.

## Active Nested Git Repositories Found During Migration

### `ComfyUI/`

- Remote: <https://github.com/comfyanonymous/ComfyUI.git>
- Commit: `2ee7879a0bdbf507bfd26f8b36eca2fef147c29d`
- Status observed before migration: dirty, with local untracked file `constraints.txt`

### `ComfyUI/custom_nodes/ComfyUI-Manager/`

- Remote: <https://github.com/ltdrdata/ComfyUI-Manager.git>
- Commit: `5aadc3af0099085bee5d7813d4e840a0585fd75b`
- Status observed before migration: no extra tracked modifications reported

These were the only active nested `.git` directories found under the workspace during the migration audit.

## Vendored Components Without Active Nested Git

The following source trees were present locally and retained inside the monorepo:

- `ComfyUI/custom_nodes/ComfyUI-Crystools/` -> <https://github.com/crystian/ComfyUI-Crystools>
- `ComfyUI/custom_nodes/comfyui-easy-use/` -> <https://github.com/yolain/ComfyUI-Easy-Use>
- `ComfyUI/custom_nodes/comfyui-impact-pack/` -> <https://github.com/ltdrdata/ComfyUI-Impact-Pack>
- `ComfyUI/custom_nodes/comfyui-impact-subpack/` -> <https://github.com/ltdrdata/ComfyUI-Impact-Subpack>
- `ComfyUI/custom_nodes/comfyui-inspire-pack/` -> <https://github.com/ltdrdata/ComfyUI-Inspire-Pack>
- `ComfyUI/custom_nodes/rgthree-comfy/` -> <https://github.com/rgthree/rgthree-comfy>

Several of these packages include `.tracking` files that were preserved to retain a local record of packaged source contents.

## Inactive `.gitmodules` References Preserved for Traceability

These `.gitmodules` files were found inside vendored code and were preserved as part of the upstream source trees:

- `ComfyUI/custom_nodes/comfyui-easy-use/.gitmodules`
  - submodule path `ComfyUI-Easy-Use-Frontend`
  - URL <https://github.com/yolain/ComfyUI-Easy-Use-Frontend.git>
- `ComfyUI/custom_nodes/comfyui-impact-pack/.gitmodules`
  - submodule path `subpack`
  - URL <https://github.com/ltdrdata/ComfyUI-Impact-Subpack>

No active nested `.git` directories were found for those referenced submodules in the local workspace at migration time.

## Local Layer Kept in This Monorepo

These files are treated as the workspace's local layer and remain versioned in the monorepo:

- `generate_auto_image.py`
- `ComfyUI/constraints.txt`
- `ComfyUI/user/default/workflows/Auto Image 1.json`
- `ComfyUI/user/default/workflows/Auto Image 2.json`

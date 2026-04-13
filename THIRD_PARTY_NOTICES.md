# Third-Party Notices

This repository vendors third-party source code directly in the tree. The original license files remain in each component directory and must be preserved.

| Component | Local Path | Origin | Snapshot | License |
| --- | --- | --- | --- | --- |
| ComfyUI | `ComfyUI/` | <https://github.com/comfyanonymous/ComfyUI> | commit `2ee7879a0bdbf507bfd26f8b36eca2fef147c29d`, package version `0.3.57` | GPLv3 |
| ComfyUI-Manager | `ComfyUI/custom_nodes/ComfyUI-Manager/` | <https://github.com/ltdrdata/ComfyUI-Manager> | commit `5aadc3af0099085bee5d7813d4e840a0585fd75b`, package version `3.36` | GPLv3 |
| ComfyUI-Crystools | `ComfyUI/custom_nodes/ComfyUI-Crystools/` | <https://github.com/crystian/ComfyUI-Crystools> | package version `1.27.3` | MIT |
| comfyui-easy-use | `ComfyUI/custom_nodes/comfyui-easy-use/` | <https://github.com/yolain/ComfyUI-Easy-Use> | package version `1.3.3` | GPLv3 |
| comfyui-impact-pack | `ComfyUI/custom_nodes/comfyui-impact-pack/` | <https://github.com/ltdrdata/ComfyUI-Impact-Pack> | package version `8.22.2` | GPLv3 |
| comfyui-impact-subpack | `ComfyUI/custom_nodes/comfyui-impact-subpack/` | <https://github.com/ltdrdata/ComfyUI-Impact-Subpack> | package version `1.3.5` | AGPLv3 |
| comfyui-inspire-pack | `ComfyUI/custom_nodes/comfyui-inspire-pack/` | <https://github.com/ltdrdata/ComfyUI-Inspire-Pack> | package version `1.21` | GPLv3 |
| rgthree-comfy | `ComfyUI/custom_nodes/rgthree-comfy/` | <https://github.com/rgthree/rgthree-comfy> | package version `1.0.2508241658` | MIT |

## Notes

- `ComfyUI` and `ComfyUI-Manager` were originally present as live nested Git repositories before this monorepo migration.
- The other custom node packages were present as vendored source trees without active nested `.git` directories, but with preserved metadata such as `pyproject.toml`, `README.md`, `LICENSE*`, and in several cases `.tracking`.
- Additional upstream references that appear inside vendored package docs or metadata remain part of the copied source tree and are not rewritten.

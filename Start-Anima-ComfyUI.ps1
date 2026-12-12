$ErrorActionPreference = 'Stop'
# Interactive ComfyUI on the runtime described in comfy-runtime.json (Anima support).
$config = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'comfy-runtime.json') | ConvertFrom-Json
$runtime = Join-Path $PSScriptRoot $config.root
$python = Join-Path $PSScriptRoot $config.python
if (-not (Test-Path -LiteralPath $python)) {
    throw 'The Anima runtime is missing. See the Anima section in README.md.'
}
$runtimeArgs = foreach ($arg in $config.args) {
    $candidate = Join-Path $PSScriptRoot $arg
    if (Test-Path -LiteralPath $candidate) { $candidate } else { $arg }
}
Write-Host 'ComfyUI Anima: http://127.0.0.1:8188 (Ctrl+C to stop)'
Push-Location $runtime
try {
    & $python (Join-Path $runtime 'main.py') --listen 127.0.0.1 --port 8188 @runtimeArgs
} finally {
    Pop-Location
}

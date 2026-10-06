param([switch]$Demo)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    throw 'Crie o ambiente e instale requirements.txt conforme o README.'
}
if ($Demo) { & '.\.venv\Scripts\python.exe' -m gamelens.mvp_demo }
else { & '.\.venv\Scripts\python.exe' -m gamelens }
exit $LASTEXITCODE

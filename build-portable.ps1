# Execute em Windows x64 com Python 3.12. Nunca usa a .venv pessoal.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
function Invoke-Python {
    & $script:buildPython @args
    if ($LASTEXITCODE -ne 0) { throw "Python falhou ($LASTEXITCODE): $args" }
}
if (-not (Test-Path '.venv-build\Scripts\python.exe')) {
    python -m venv .venv-build
    if ($LASTEXITCODE -ne 0) { throw 'Instale Python 3.12 x64 na máquina de build.' }
}
$script:buildPython = Join-Path $PSScriptRoot '.venv-build\Scripts\python.exe'
Invoke-Python -c "import struct, sys; assert sys.platform == 'win32' and sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8"
New-Item -ItemType Directory -Force -Path build | Out-Null
# Argos não faz parte do ZIP; evita instalar também seus runtimes Torch/spaCy.
Get-Content requirements.txt | Where-Object { $_ -notmatch '^argostranslate==' } | Set-Content 'build\requirements-portable.txt'
Invoke-Python -m pip install -r build/requirements-portable.txt -r requirements-build.txt
Invoke-Python -m pip install --no-deps -r requirements-ocr-games.txt
Invoke-Python -m pytest -q
$previousUserProfile = $env:USERPROFILE
$buildPath = $env:PATH
try {
    $env:USERPROFILE = Join-Path $PSScriptRoot 'build\home'
    New-Item -ItemType Directory -Force -Path $env:USERPROFILE | Out-Null
    $env:PADDLE_PDX_CACHE_HOME = Join-Path $PSScriptRoot 'build\model-cache'
    $env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = 'True'
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    Invoke-Python packaging/prepare_models.py
    Invoke-Python -m PyInstaller --clean --noconfirm YomiLens.spec
} finally {
    $env:USERPROFILE = $previousUserProfile
    $env:PATH = $buildPath
}
Invoke-Python packaging/prepare_ollama.py
Copy-Item -LiteralPath 'docs\PORTABLE-WINDOWS.md' -Destination 'dist\YomiLens\LEIA-ME.md'
Invoke-Python -m pip freeze | Set-Content -Encoding utf8 'dist\YomiLens\build-dependencies.txt'
$env:QT_QPA_PLATFORM = 'offscreen'
$resultPath = Join-Path $PSScriptRoot 'dist\portable-check.json'
if (Test-Path -LiteralPath $resultPath) { Remove-Item -LiteralPath $resultPath }
try {
    $previousPath = $env:PATH
    $previousKey = $env:OPENAI_API_KEY
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:OPENAI_API_KEY = ''
    $check = Start-Process -FilePath (Join-Path $PSScriptRoot 'dist\YomiLens\YomiLens.exe') -ArgumentList @('--self-test', 'portable-check.json') -WorkingDirectory (Join-Path $PSScriptRoot 'dist') -WindowStyle Hidden -PassThru
} finally {
    $env:PATH = $previousPath
    $env:OPENAI_API_KEY = $previousKey
}
if (-not $check.WaitForExit(600000)) {
    & "$env:SystemRoot\System32\taskkill.exe" /PID $check.Id /T /F | Out-Null
    throw 'Timeout no teste do executável.'
}
if ($check.ExitCode -ne 0) { throw 'Falha no teste do executável; veja dist\portable-check.json.' }
$report = Get-Content -Raw 'dist\portable-check.json' | ConvertFrom-Json
if (-not $report.ok -or -not $report.frozen) { throw 'O teste não confirmou o pacote congelado.' }
Copy-Item 'dist\portable-check.json' 'dist\YomiLens\portable-check.json'
if (Get-ChildItem 'dist\YomiLens' -Recurse -Force -File | Where-Object { $_.Name -like '.env*' -or $_.Name -eq 'mvp-settings.json' }) {
    throw 'Arquivo pessoal encontrado na distribuição.'
}
Invoke-Python packaging/zip_portable.py
Write-Host 'Pronto: dist\YomiLens-windows-x64.zip (distribua o ZIP completo).'

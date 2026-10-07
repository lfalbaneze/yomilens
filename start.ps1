param([switch]$Demo, [switch]$Atalho)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    if ($Atalho) { [void](New-Object -ComObject WScript.Shell).Popup('Prepare o ambiente conforme o README.', 0, 'YomiLens', 16) }
    throw 'Crie o ambiente e instale requirements.txt conforme o README.'
}
if (-not $Demo) {
    $useLocal = $true
    if (Test-Path -LiteralPath 'mvp-settings.json') {
        try {
            $backend = (Get-Content -LiteralPath 'mvp-settings.json' -Raw -Encoding UTF8 | ConvertFrom-Json).translation_backend
            $useLocal = -not $backend -or $backend -eq 'ollama'
        }
        catch { $useLocal = $true }
    }
    if ($useLocal) {
        try {
            & "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'iniciar-ollama-local.ps1') 2>&1 | Out-Null
            $localStarted = $LASTEXITCODE -eq 0
        } catch { $localStarted = $false }
        if (-not $localStarted) {
            $message = 'Ollama local nao iniciou. O aplicativo abrira para diagnostico: clique Testar traducao. Consulte o README para instalar/iniciar o servico.'
            if ($Atalho) { [void](New-Object -ComObject WScript.Shell).Popup($message, 0, 'YomiLens', 48) }
            else { Write-Warning $message }
        }
    }
}
if ($Atalho) {
    $module = if ($Demo) { 'gamelens.mvp_demo' } else { 'gamelens' }
    $appProcess = Start-Process -FilePath (Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe') -ArgumentList @('-m', $module) -WorkingDirectory $PSScriptRoot -Wait -PassThru
    exit $appProcess.ExitCode
}
if ($Demo) { & '.\.venv\Scripts\python.exe' -m gamelens.mvp_demo }
else { & '.\.venv\Scripts\python.exe' -m gamelens }
exit $LASTEXITCODE

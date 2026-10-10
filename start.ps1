param([switch]$Demo, [switch]$Atalho)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    if ($Atalho) { [void](New-Object -ComObject WScript.Shell).Popup('Prepare o ambiente conforme o README.', 0, 'YomiLens', 16) }
    throw 'Crie o ambiente e instale requirements.txt conforme o README.'
}
if ($Atalho) {
    $module = if ($Demo) { 'gamelens.mvp_demo' } else { 'gamelens' }
    $appProcess = Start-Process -FilePath (Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe') -ArgumentList @('-m', $module) -WorkingDirectory $PSScriptRoot -Wait -PassThru
    exit $appProcess.ExitCode
}
if ($Demo) { & '.\.venv\Scripts\python.exe' -m gamelens.mvp_demo }
else { & '.\.venv\Scripts\python.exe' -m gamelens }
exit $LASTEXITCODE

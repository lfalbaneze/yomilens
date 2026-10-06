# Abre somente o atalho do projeto e fecha apenas os processos criados por este teste.
param([switch]$Demo)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$name = if ($Demo) { 'YomiLens - Teste japones.lnk' } else { 'YomiLens.lnk' }
$shortcutPath = Join-Path $projectRoot $name
if (-not (Test-Path -LiteralPath $shortcutPath)) { throw 'Execute criar-atalhos.ps1 primeiro.' }
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
if ($shortcut.TargetPath -ne (Join-Path $PSHOME 'powershell.exe')) { throw 'Launcher incorreto.' }
$expectedArgs = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + (Join-Path $projectRoot 'start.ps1') + '" -Atalho' + $(if ($Demo) { ' -Demo' } else { '' })
if ($shortcut.Arguments -ne $expectedArgs) { throw 'Argumentos incorretos.' }
if ($shortcut.WorkingDirectory -ne $projectRoot) { throw 'Pasta inicial incorreta.' }
if ($shortcut.IconLocation -ne ((Join-Path $projectRoot 'assets\yomilens.ico') + ',0')) { throw 'Icone incorreto.' }
$started = Start-Process -FilePath $shortcutPath -WindowStyle Normal -PassThru
$ownedIds = @($started.Id)
try {
    $deadline = (Get-Date).AddSeconds(15)
    do {
        $pendingIds = @($started.Id)
        $ownedIds = @($started.Id)
        while ($pendingIds.Count) {
            $children = @(foreach ($parentId in $pendingIds) {
                Get-CimInstance Win32_Process -Filter "ParentProcessId=$parentId" |
                    Where-Object { $_.Name -in @('powershell.exe', 'pythonw.exe') }
            })
            $pendingIds = @($children | ForEach-Object { $_.ProcessId })
            $ownedIds += $pendingIds
        }
        $window = Get-Process -Id $ownedIds -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -like 'YomiLens*' } |
            Select-Object -First 1
        if (-not $window) { Start-Sleep -Milliseconds 100 }
    } until ($window -or (Get-Date) -gt $deadline)
    if (-not $window) { throw 'O atalho nao abriu a janela do YomiLens.' }
    Write-Output "PASS: $name abriu uma janela usando pythonw, sem terminal."
} finally {
    foreach ($ownedId in $ownedIds) {
        $process = Get-Process -Id $ownedId -ErrorAction SilentlyContinue
        if ($process -and $process.MainWindowHandle -ne 0) {
            [void]$process.CloseMainWindow()
            [void]$process.WaitForExit(3000)
        }
    }
    $remaining = Get-Process -Id $ownedIds -ErrorAction SilentlyContinue
    if ($remaining) { $remaining | Stop-Process }
}

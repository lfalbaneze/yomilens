param([switch]$SomentePasta)
$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$pythonw = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$icon = Join-Path $projectRoot 'assets\yomilens.ico'
foreach ($required in @($pythonw, $icon)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Arquivo ausente: $required. Prepare o ambiente conforme o README."
    }
}
$destinations = @($projectRoot)
if (-not $SomentePasta) { $destinations += [Environment]::GetFolderPath('Desktop') }
$shell = New-Object -ComObject WScript.Shell
$description = 'YomiLens: OCR japones e traducao para portugues brasileiro'
foreach ($destination in ($destinations | Select-Object -Unique)) {
    foreach ($entry in @(@('YomiLens', '-m gamelens'), @('YomiLens - Teste japones', '-m gamelens.mvp_demo'))) {
        $shortcutPath = Join-Path $destination ($entry[0] + '.lnk')
        $shortcut = $shell.CreateShortcut($shortcutPath)
        if ((Test-Path -LiteralPath $shortcutPath) -and ($shortcut.TargetPath -ne $pythonw -or $shortcut.Arguments -ne $entry[1]) -and $shortcut.Description -ne $description) {
            throw "Ja existe outro atalho em $shortcutPath. Ele foi preservado."
        }
        $shortcut.TargetPath = $pythonw
        $shortcut.Arguments = $entry[1]
        $shortcut.WorkingDirectory = $projectRoot
        $shortcut.IconLocation = "$icon,0"
        $shortcut.Description = $description
        $shortcut.Save()
        Write-Output "Atalho criado: $shortcutPath"
    }
}

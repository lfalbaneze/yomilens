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
    foreach ($name in @('YomiLens', 'YomiLens - Teste japones')) {
        $shortcutPath = Join-Path $destination ($name + '.lnk')
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $arguments = if ($name -eq 'YomiLens') { '-m gamelens' } else { '-m gamelens.mvp_demo' }
        if ((Test-Path -LiteralPath $shortcutPath) -and ($shortcut.TargetPath -ne $pythonw -or $shortcut.Arguments -ne $arguments) -and $shortcut.Description -ne $description) {
            throw "Ja existe outro atalho em $shortcutPath. Ele foi preservado."
        }
        $shortcut.TargetPath = $pythonw
        $shortcut.Arguments = $arguments
        $shortcut.WorkingDirectory = $projectRoot
        $shortcut.IconLocation = "$icon,0"
        $shortcut.Description = $description
        $shortcut.Save()
        Write-Output "Atalho criado: $shortcutPath"
    }
}

# Inicia somente o servidor local. Não instala, baixa modelos ou altera o firewall.
$ErrorActionPreference = 'Stop'
$listeners = @(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue)
if ($listeners | Where-Object { $_.LocalAddress -notin @('127.0.0.1', '::1') }) {
    throw 'Ollama já está exposto fora do loopback. Feche-o e reinicie este script; não use 0.0.0.0 nem abra a porta no firewall.'
}
if ($listeners.Count) {
    if (-not ($listeners | Where-Object { $_.LocalAddress -eq '127.0.0.1' })) {
        throw 'Ollama escuta apenas em IPv6. Feche-o e reinicie este script para usar 127.0.0.1:11434.'
    }
    Write-Host 'Serviço já escutando somente no loopback. YomiLens usa 127.0.0.1:11434 e recusa modelos cloud.'
    exit 0
}
$ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
$ollamaExecutable = if ($ollamaCommand) { $ollamaCommand.Source } else { Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe' }
if (-not (Test-Path -LiteralPath $ollamaExecutable)) {
    $ollamaExecutable = Join-Path $PSScriptRoot '.local-ollama\bin\ollama.exe'
    if (-not (Test-Path -LiteralPath $ollamaExecutable)) {
        throw 'Instale Ollama em https://ollama.com/download/windows e tente novamente.'
    }
    $env:OLLAMA_MODELS = Join-Path $PSScriptRoot '.local-ollama\models'
}
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
Start-Process -FilePath $ollamaExecutable -ArgumentList 'serve' -WindowStyle Hidden | Out-Null
Write-Host 'Ollama iniciado em segundo plano: 127.0.0.1:11434, cloud desabilitado. Aguarde alguns segundos e clique Testar tradução.'

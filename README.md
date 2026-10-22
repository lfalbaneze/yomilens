# YomiLens — tradução de jogos sobre o texto original

YomiLens combina a ideia de leitura (*yomi*) com uma lente sobre o texto do jogo.

**Windows portátil — japonês/inglês → PT-BR:** o fluxo de build gera um ZIP com
executável, OCR, Ollama independente e Qwen3 1.7B na CPU, para extrair e abrir sem
instalar Python ou Ollama e sem baixar modelos durante o uso. ZIP estimado em
1,9 GB, ainda em validação; o modelo menor pode perder qualidade frente ao 8B.
Veja [uso, build e limites](docs/PORTABLE-WINDOWS.md). Nenhuma chave OpenAI é
incluída; as seções seguintes também descrevem o uso pelo código-fonte.

**Nesta máquina, inglês → PT-BR usa Argos direto na CPU, OCR Latinos e desempenho Equilibrado. Nenhum modelo Ollama precisa ficar carregado.** Para usar o ajuste japonês descrito abaixo, escolha Ollama local/Qwen3 8B, **Japonês — jogos / pixelado (MeikiOCR)** no OCR e **Japonês** na origem local. O [MeikiOCR](https://github.com/rtr46/meikiocr) foi treinado para texto japonês de jogos e usa ONNX na CPU, com threads limitadas pelo modo de desempenho e sem espera ativa. Nos caminhos Paddle, recortes com pixels idênticos reutilizam o reconhecimento mesmo quando o fundo muda; a detecção continua procurando texto novo.

A confiança mínima padrão é 65%; a tela avisa quando o filtro esconde todos os textos. Traduções junto às bordas podem se expandir e se reposicionar dentro da seleção; se não houver espaço legível sem colisão, o aviso e a tabela continuam disponíveis. Um controle `/no_think` ou `/think` isolado no final da resposta é removido; respostas vazias, tags de raciocínio e controles no meio do texto continuam recusados. Reinicie o aplicativo para carregar as correções. Fontes pixeladas precisam ser verificadas no jogo; o modelo leve pode reconhecer menos detalhes que o pesado.

Implementa **captura de uma única região → PaddleOCR multilíngue local → tradução pt-BR → sobreposição nas caixas originais**. Em Configurações, escolha **Argos offline**, **Google Tradutor pela internet**, **Ollama local** ou **OpenAI paga**. Nenhum provedor aciona outro automaticamente. O painel mostra original, tradução, confiança, coordenadas, ID e status. Configurações antigas sem provedor explícito continuam usando Ollama; não são migradas silenciosamente para envio pela internet.

Abra **Configurações → Idioma / grupo do OCR** e escolha o grupo do jogo: japonês; chinês/japonês/inglês; latinos (inglês, espanhol, francês, alemão, português etc.); coreano; russo/ucraniano; outros cirílicos; árabe/persa/urdu; hindi/nepalês; tailandês; grego; tâmil; telugu; georgiano. **A seleção do modelo OCR é manual**. No Ollama, selecione também **Idioma de origem local**: não há detecção automática implementada. Japonês → português brasileiro foi exercitado com o modelo real; outros pares ainda precisam de validação. OpenAI continua pedindo identificação da origem por bloco. A cobertura depende dos modelos oficiais instalados e não garante literalmente qualquer idioma, fonte ou texto misto. Consulte a [cobertura multilíngue oficial do PaddleOCR](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html).

## Inglês, japonês e velocidade

Em **Configurações**, inglês usa **Idioma / grupo do OCR → Latinos** e **Origem da tradução local → Inglês**. O botão **Testar tradução** acompanha a origem inglesa ou japonesa e mostra a frase realmente enviada. Argos oferece essas duas origens; as demais ficam disponíveis no Ollama.

O caminho inglês do Argos carrega somente o pacote inglês → português brasileiro já instalado. No teste, o processo do tradutor ficou em aproximadamente **480 MB de RAM residente**, com dez traduções de **27–42 ms** após a primeira carga de 3,14 s. Com OCR, agrupamento e cálculo da sobreposição, o processo de teste chegou a **0,98 GB residentes** (2,33 GB de memória comprometida no Windows), sem GPU para a inferência. Isso não é um teto de memória nem uma medição do jogo ao vivo. Frases como “Só estou brincando.” e “Não baixe a guarda.” ficaram coerentes; termos e expressões ainda podem perder nuances.

Continuações inglesas em duas linhas longas, próximas e alinhadas, com pontuação no final, são agrupadas antes da tradução. Isso preserva a frase e reduz dois pedidos a um; menus curtos e frases já completas continuam separados. Textos sem essas pistas ainda podem ficar divididos.

O prompt local agora pede diálogo natural em PT-BR, preserva quem faz cada ação e usa somente os termos do glossário presentes na frase japonesa. Os testes corrigiram o professor Medarot, Densuke Land e o tipo de escola. O modelo ainda pode errar: `ちょっとみせてごらん`, sem espaços, continua invertendo “mostre” para “olhe”. O glossário não substitui falas completas por respostas prontas.

A comparação anterior do Qwen na RTX 4060 Ti mostrou mediana de 3,41 s em Equilibrado contra 0,22 s em Máxima rapidez, mas este último ocupou aproximadamente 5,6 GB de VRAM. Por esse custo, o inglês agora usa Argos. Se Ollama for escolhido, seus pesos são liberados após **dois minutos** sem novos pedidos, em vez de quinze; a próxima tradução pode exigir recarga. O cache de traduções continua reaproveitando falas repetidas nesta abertura.

Avaliação real, sem alterar as configurações salvas:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.argos_evaluation --source-language en
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation --source-language en --model qwen3:8b --resource-mode normal
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation --source-language ja --model qwen3:8b --resource-mode normal
```

## Texto pixelado

Nos cinco novos prints de diálogo de 9/10, o MeikiOCR passou a ler as falas corretamente em 100%, acima do filtro local de 83%. A integração acrescenta margem quando um texto ampliado encosta no limite da caixa e binariza texto claro ampliado antes de reduzir para os 32 pixels do reconhecedor. Isso corrigiu `様`, `学`, o prolongamento de `こんにちはー` e `デンスケランド`. A fala amarela antiga ainda lê corretamente em 50%; o menu verde de opções continua com erros. A escala permanece manual.

OCR correto não garante tradução correta: no teste anterior, TranslateGemma chamou `中学校` de “escola primária” e deixou parte de Medarot em japonês. Qwen com o ajuste de diálogo corrigiu esses casos. Veja os resultados e limites em `VALIDATION.md`; reinicie o aplicativo para carregar as correções.

No Argos e no Ollama, os títulos de Medarot 1–5, G, Navi e 2 Core, além de “Álbum de Medarots”, “Tempo de jogo” e “Manual de instruções”, usam o glossário local. Os títulos foram conferidos na [página oficial da coletânea](https://www.medarotsha.jp/classics_plus/). Isso evita saídas vazias ou nomes deformados pelo modelo, mas depende de o OCR ler o texto: logotipos inclinados, com contornos e imagens sobrepostas podem continuar ausentes da coluna Original.

No PNG do menu HD, escala 50% deixou Medarot G abaixo do filtro de 85%. Em 100%, G e Navi foram lidos corretamente. Uma nova seleção deixou Navi em 84%, ainda abaixo do filtro anterior: o mínimo local foi ajustado para 83%. Escala 100% e confiança 83% estão salvas nesta máquina; o print pixelado amarelo ainda lê melhor em 50%. Reduzir a confiança também pode admitir outros textos errados.

Use **Japonês — jogos / pixelado (MeikiOCR)**. Em **Escala da imagem para OCR**, 50% funcionou na fala amarela ampliada; 100% leu melhor o print verde. O ajuste só altera a entrada do OCR: captura, prévia e caixas mantêm as coordenadas originais. As falas completas foram lidas nos dois prints locais em aproximadamente 105–132 ms. Outros recortes e escalas ainda podem alterar caracteres; confiança alta não garante acerto. O Meiki tem limite de 48 caracteres por linha e 64 caixas, com leitura vertical ainda experimental.

Instalação do OCR de jogos (já feita nesta máquina; downloads só neste preparo):

```powershell
.\.venv\Scripts\python.exe -m pip install --no-deps -r requirements-ocr-games.txt
.\.venv\Scripts\python.exe -m gamelens.models --language japan_game
```

Instale primeiro `requirements.txt`. `--no-deps` reutiliza o OpenCV existente e evita instalar outra variante de `cv2`. Durante o jogo, os três modelos são carregados apenas do cache local `.models/meiki`; não há upload da captura nem download implícito.

Para repetir a comparação offline com modelos já instalados (o print não é incluído no repositório):

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.pixel_evaluation 'seu-print.png' --rect 95 755 1455 205
.\.venv\Scripts\python.exe -m tests.mvp.pixel_evaluation 'seu-print.png' --models japan_game --scale 50
```

`--rect` recebe x, y, largura e altura em pixels; omita para testar a imagem inteira. O relatório mostra texto bruto, confiança, aceitação pelo filtro e três leituras; a última altera um pixel do fundo. Os limites observados estão em `VALIDATION.md`.

## Abrir com dois cliques

Nesta máquina, há atalhos com ícone próprio na área de trabalho e nesta pasta:

- **YomiLens**: abre o aplicativo sem janela de terminal. Inicia/reutiliza Ollama somente quando esse provedor estiver selecionado; Google Tradutor e OpenAI não iniciam o serviço local.
- **YomiLens - Teste japones**: abre a janela de teste, agora com um seletor de vários idiomas.

Os atalhos abrem `pythonw` diretamente, sem passar pelo PowerShell. O painel principal abriu em 664 ms no teste desta máquina, e o demo em 473 ms; isso mede a janela, não a primeira tradução. O MeikiOCR prepara seus modelos em segundo plano depois de mostrar o painel, sem capturar a tela. A última área selecionada fica salva: depois de reabrir, **Start** retoma esse recorte; se o jogo mudou de posição ou monitor, use **Selecionar área** novamente. A captura só começa após Start ou uma nova seleção.

Ao soltar o arrasto, o painel confirma a seleção e mostra a primeira captura antes do resultado OCR. A prévia apareceu em 34–35 ms no teste nativo desta máquina; o reconhecimento e a tradução continuam em segundo plano.

Para recriar depois de baixar o projeto ou mover a pasta (após preparar o ambiente):

```powershell
powershell -ExecutionPolicy Bypass -File .\criar-atalhos.ps1
```

Os arquivos `.lnk` são locais e não entram no Git, pois contêm caminhos desta máquina. O script e os ícones em `assets/` estão versionados. Quando Ollama está selecionado, o aplicativo inicia o serviço local em segundo plano, sem bloquear a abertura, baixar modelos ou fazer pedidos de tradução. `start.ps1` também abre esse mesmo aplicativo; o demo não inicia Ollama. Somente a opção OpenAI usa `OPENAI_API_KEY` do ambiente do Windows; uma chave definida apenas em um PowerShell é herdada somente por aplicativos abertos por aquela sessão.

Verificação nativa dos atalhos (abre e fecha apenas as janelas iniciadas pelo próprio teste):

```powershell
powershell -ExecutionPolicy Bypass -File .\tests\mvp\windows_shortcut.ps1
powershell -ExecutionPolicy Bypass -File .\tests\mvp\windows_shortcut.ps1 -Demo
```

## Instalar no Windows PowerShell

Requisitos para OCR + Ollama: Windows 10 **22H2+** ou Windows 11, Python **3.12 x64**, desktop desbloqueado/interativo. O reconhecimento usa CPU; não precisa de CUDA. A tradução local usa os recursos disponíveis de CPU/GPU; o desempenho medido em uma RTX 4060 Ti não representa computadores sem GPU. Veja os [requisitos oficiais do Ollama no Windows](https://docs.ollama.com/windows).

```powershell
Set-Location 'C:\Users\user\Desktop\YomiLens'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m gamelens.models
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

O ambiente `.venv` e os modelos OCR já foram preparados nesta máquina. Alternativa sem script: `.\.venv\Scripts\python.exe -m gamelens`. Não é necessário ativar o ambiente virtual.

## Argos offline — inglês direto ou japonês via inglês

Argos 1.11.0 traduz **inglês → português brasileiro** diretamente com `en_pb` 1.9; para japonês, acrescenta `ja_en` 1.1 antes dessa etapa. Inglês não carrega nem exige o modelo japonês. Usa CPU, int8 e duas threads; os modelos ficam carregados no worker. Não há conta, chave, envio de texto ou fallback online. A instalação baixa arquivos públicos; a tradução usa somente arquivos locais. Os menus exatos `セーブ`, `ロード` e `終了` usam um pequeno glossário (Salvar, Carregar, Sair), incluindo a confusão OCR observada `ロ一ド`. Outras frases usam os modelos reais. O cache existente reaproveita resultados, e respostas canceladas/antigas continuam descartadas.

Instalação e testes (já executados nesta máquina):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m gamelens.argos_models
.\.venv\Scripts\python.exe -m tests.mvp.argos_evaluation
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --argos --resource-mode balanced --interval-ms 300 --stable-ms 150 --monitor 2 --preview logs/argos-smoke.png
```

Os modelos e arquivos de instalação ocupam aproximadamente 402 MB em `.models/argos`, além das bibliotecas Python. Fonte: [Argos](https://github.com/argosopentech/argos-translate), [pacotes oficiais](https://github.com/argosopentech/argospm-index), [espelho oficial usado](https://data.argosopentech.com/argospm/v1/), [MiniSBD](https://github.com/LibreTranslate/MiniSBD). O instalador é explícito; o aplicativo não baixa modelos ao traduzir. Mantenha os arquivos de licença/metadados dos pacotes. O OCR continua exigindo seus próprios modelos locais.

**Limites medidos:** primeira frase do teste isolado levou cerca de 3,1 s com carregamento; frases seguintes, 60–68 ms. Menus do glossário foram imediatos. Esses tempos não incluem captura/OCR. A qualidade varia: uma frase sobre espada ficou correta, mas uma frase sobre usar poção virou “Você usa drogas de recuperação?”. O intermediário inglês também pode permanecer na saída quando o OCR perde pontuação. Não há garantia de qualidade em diálogos ou itens desconhecidos. A configuração Argos atual aceita japonês; trocar apenas o grupo OCR não instala outro par de tradução.

## Google Tradutor pela internet, sem LLM local

Em **Configurações → Provedor de tradução**, escolha **Google Tradutor — internet, sem modelo local**. Foi a seleção anterior desta máquina; recebeu bloqueio HTTP 302 e foi substituída por Argos. O OCR continua no PC. Somente os textos reconhecidos na região selecionada são enviados por HTTPS a `translate.googleapis.com`; não são enviadas imagens, coordenadas, histórico ou chave OpenAI. Qualquer texto sensível que estiver na região também poderá ser enviado. A origem é detectada pelo serviço e o destino solicitado é `pt-BR`.

Não exige instalação, download de LLM, Ollama ou chave de API. É uma integração com endpoint **web experimental**, não a API oficial contratada do Google Cloud: pode mudar, limitar ou bloquear acesso, conforme o [aviso no fórum do Google](https://discuss.google.dev/t/translate-googleapis-com-translate-a/126639). Não há garantia sobre a arquitetura usada internamente pelo serviço remoto; não roda LLM de tradução neste computador.

O aplicativo permite **até dois pedidos Google simultâneos**, publica cada resposta assim que chega e reaproveita o cache. Um item lento não bloqueia todos os seguintes; cópias de um texto ainda em voo aguardam o mesmo resultado. O início dos pedidos continua separado por pelo menos 250 ms no provedor, sem aumentar o limite anterior de envios. Redirecionamentos HTTP 3xx e erros 403/429 interrompem novos envios automáticos; pause, aguarde e desligue/ligue Tradução para tentar novamente mais tarde. Não há tentativa de contornar bloqueios. Falta de internet, timeout ou resposta inválida aparece no diagnóstico. Não há fallback para Ollama ou API paga. O botão **Testar tradução** usa o mesmo provedor. O limite de gastos OpenAI não bloqueia Google Tradutor.

Nesta máquina, o intervalo foi ajustado para **300 ms** e a estabilização para **150 ms**. Equilibrado conserva duas threads OCR e descanso proporcional à duração da leitura; o piso desse descanso é 250 ms. Isso reduz a espera do aplicativo, mas não elimina a latência ou os bloqueios do Google.

Se o Google bloquear o acesso, o painel informa o erro e os itens sem tradução ficam como **API bloqueada**. Textos disponíveis no cache desta abertura continuam aparecendo nas caixas; o bloqueio não significa que os demais estão apenas demorando. O cache é apagado ao fechar o programa, e reiniciar não resolve um bloqueio do serviço.

Depois de atualizar o código, feche a janela antiga, abra pelo atalho e selecione a área do jogo. O processo antigo não recarrega o código/configuração sozinho.

Teste completo que envia somente as frases da janela de demonstração ao Google:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --google --resource-mode balanced --monitor 2 --preview logs/google-smoke.png
```

O argumento `--monitor 2` exige segundo monitor; remova-o para testar no principal. Não mova nem cubra a janela de demonstração durante o teste.

## Tradução local sem API paga (opção Ollama)

1. Instale o [Ollama oficial para Windows](https://ollama.com/download/windows). Reabra o PowerShell se `ollama` não estiver no PATH.
2. Inicie o serviço local e baixe o modelo (cerca de **5,2 GB**):

```powershell
Set-Location 'C:\Users\user\Desktop\YomiLens'
powershell -ExecutionPolicy Bypass -File .\iniciar-ollama-local.ps1
ollama pull qwen3:8b
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

3. Em **Configurações**, escolha **Ollama local**, **Idioma de origem local: Japonês** e **OCR: Japonês**. Salve, clique **Testar tradução** e confira o resultado. Depois selecione a região com texto, mantendo tradução e sobreposição ON. **Nenhuma chave OpenAI é necessária.**

Nesta máquina, o runtime portátil e o modelo já foram baixados em `.local-ollama/`, ignorada pelo Git. O script encontra esse runtime; basta iniciar o serviço e abrir YomiLens, sem repetir instalação/download. Em outras máquinas, use o instalador e o comando `ollama pull` acima.

O cliente usa exclusivamente **`http://127.0.0.1:11434`**, sem proxies, redirecionamentos ou destinos configuráveis. O script inicia com `OLLAMA_HOST=127.0.0.1:11434` e `OLLAMA_NO_CLOUD=1`, sem abrir firewall, e recusa um serviço já exposto fora do loopback. O provedor confirma metadados de pesos locais e recusa modelos cloud. Consulte a [configuração oficial do serviço local](https://docs.ollama.com/faq). Ollama ausente, modelo ausente, timeout e respostas inválidas aparecem no diagnóstico; o OCR continua funcionando.

Após o pedido de um modelo abaixo de 6 GB, o padrão passou a [Qwen3 8B](https://ollama.com/library/qwen3:8b), **5,2 GB de download**, com [`think: false`](https://docs.ollama.com/capabilities/thinking) para tradução direta. Arquivo de pesos, número de parâmetros e uso de RAM/VRAM são medidas diferentes; não há um limite rígido de memória de 6 GB. A seleção **Modelo local** também mantém TranslateGemma 4B (3,3 GB) como opção explícita, sem troca automática ou fallback.

Ambos usam **uma mensagem de usuário por texto**, nomes/códigos de idioma e somente resposta final; a instrução existente foi preservada nas comparações. Selecionar TranslateGemma continua usando seu [template oficial](https://ollama.com/library/translategemma:4b), com duas linhas vazias antes do texto. Não há histórico, ferramentas, envio de imagens ou schema JSON local. Tokens retornados pelo Ollama são processamento local, **sem cobrança de API**, com uso de memória, energia e CPU/GPU.

**Qualidade experimental:** falas isoladas, nomes e menus podem sair errados. Os resultados do Qwen3 e do TranslateGemma estão separados em [VALIDATION.md](VALIDATION.md). Mais parâmetros não garantem corrigir OCR errado. Se a GPU estiver ocupada por um jogo, Ollama pode usar CPU e ficar mais lento; os tempos dependem da memória disponível durante a sessão.

Para compartilhar, envie o código/ZIP do Git e estas instruções. Cada amigo instala as dependências e baixa seus próprios modelos. Não envie `.venv`, `.models`, `.local-ollama`, logs, configurações pessoais ou credenciais. O repositório privado exige acesso para clonar. **Pesos não são redistribuídos pelo projeto**: Qwen3 8B tem [licença Apache 2.0 incluída no modelo](https://ollama.com/library/qwen3:8b/blobs/d18a5cc71b84). A opção TranslateGemma usa os [termos Gemma](https://ollama.com/library/translategemma:4b/blobs/3e2c24001f9e); revise os [termos oficiais atuais](https://ai.google.dev/gemma/terms) antes de redistribuir derivados/pesos.

## OpenAI: opção paga explícita

Escolha **Configurações → Provedor: OpenAI** para usar a integração existente. Essa escolha revela modelo, tarifas e limite de custo. Não existe fallback do Ollama para esta opção.

## Configurar a API key e traduzir

No PowerShell que iniciará o programa:

```powershell
Set-Location 'C:\Users\user\Desktop\YomiLens'
$chave = Read-Host 'API key da OpenAI' -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $chave).Password
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

A chave vem exclusivamente da variável de ambiente `OPENAI_API_KEY`, herdada pelo aplicativo. Não é salva nas configurações nem exibida nos logs. `.env.example` contém apenas `OPENAI_API_KEY=` como modelo; `.env` está no `.gitignore`, mas **não é carregado automaticamente**. Os comandos acima configuram a variável nesta sessão; outra sessão requer configurá-la novamente ou uma variável de ambiente do Windows.

Deixe **Tradução: ON** e **Sobreposição: ON**, escolha o grupo OCR em Configurações e selecione as frases. A tradução aparece **em cima do texto original**, com um fundo escuro opaco que cobre a caixa detectada. A coluna **Tradução pt-BR** também fica disponível. Não é necessário apertar Traduzir a cada fala. Sem chave aparece **“Tradução indisponível — configure uma API key.”** Nenhuma tradução falsa é exibida. Tradução OFF mantém o OCR e evita novos pedidos à API; um pedido já enviado pode terminar, mas sua resposta é invalidada.

A implementação usa HTTPS da biblioteca padrão e a [API Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses), com [`text.format` e schema JSON estrito](https://developers.openai.com/api/docs/guides/structured-outputs). Não foi necessário adicionar SDK/dependências. O modelo inicial é [`gpt-4.1-mini`](https://developers.openai.com/api/docs/models/gpt-4.1-mini), configurável. O modelo escolhido deve suportar Responses e Structured Outputs e estar disponível na sua conta. A API pode gerar cobrança; somente textos reconhecidos são enviados, sem imagens ou coordenadas. O pedido usa `store: false`.

Abra a janela multilíngue de teste em outro PowerShell:

```powershell
Set-Location 'C:\Users\user\Desktop\YomiLens'
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

Alternativa: `.\.venv\Scripts\python.exe -m gamelens.mvp_demo`.

## Diagnosticar e testar a tradução real

O painel **Diagnóstico da tradução** mostra provedor, modelo e última tentativa. No modo local, mostra origem selecionada e disponibilidade do serviço/modelo após a tentativa; não consulta chave OpenAI nem afirma disponibilidade antes de testar. Na opção OpenAI, **“Chave detectada” significa somente que a variável existe no processo**, inclusive vazia; não confirma autenticação, saldo nem acesso ao modelo. Se configurar a variável do Windows depois de abrir o app, feche e abra novamente para herdar o ambiente atualizado. Nunca exiba/envie a chave ou copie seu conteúdo para relatórios.

Clique **Testar tradução** para enviar `こんにちは、旅人。村へようこそ。` ao **mesmo provedor, modelo e worker usados no jogo**, sempre japonês → pt-BR, sem alterar a origem escolhida para o jogo. Funciona mesmo com captura parada ou tradução automática OFF; não entra no overlay nem no cache do jogo. **Ollama usa recursos locais; somente OpenAI pode gerar cobrança de API.** Nenhum teste é enviado ao abrir o aplicativo. O botão fica bloqueado enquanto há uma tentativa em andamento; o OCR continua funcionando. Mudanças de configuração ou Pause/Stop podem cancelar a tentativa; uma resposta cancelada não é apresentada como sucesso.

O resultado mostra original, tradução, modelo realmente usado, tempo da tentativa (inclui retentativas se houver) e tokens de entrada/saída/total **somente quando informados pelo serviço**. Um sucesso significa resposta recebida e estrutura validada; não garante chamadas futuras nem qualidade linguística.

No Ollama, erros distinguem serviço inacessível, modelo ausente, modelo cloud recusado, timeout e resposta inválida/incompleta. Não há retentativa automática local. Na OpenAI, erros são classificados pelo HTTP e códigos estruturados: chave ausente/vazia, autenticação, saldo/quota, limite temporário, modelo/acesso, permissão, timeout/conexão e resposta inválida. Um 429 sem código específico informa que a causa não foi identificada. Corpos brutos e `error.message` não são exibidos nem registrados. Falhas não interrompem o OCR. Retentativas OpenAI continuam limitadas a três quando o consumo permite; timeout/conexão/5xx sem contagem completa bloqueiam novos envios. Quota/gastos/autenticação/modelo e 429 não identificado não são reenviados automaticamente. Um teste explícito bem-sucedido permite retomar o provedor após corrigir acesso/quota. As categorias seguem a [documentação oficial OpenAI de erros](https://developers.openai.com/api/docs/guides/error-codes); contagens vêm de `usage`, conforme a [documentação oficial de tokens](https://developers.openai.com/api/docs/guides/token-counting).

### Consumo e limite de custo

**Esta seção aplica-se à OpenAI.** Ollama mostra seus tokens e tempos separadamente, com custo de API US$ 0,00; limite pago zero ou consumo pago incompleto não bloqueiam o modo local. O histórico de consumo OpenAI desta abertura é preservado ao trocar de provedor.

O diagnóstico mostra **pedidos HTTP**, tokens de entrada/saída, entrada em cache da API e **custo estimado em USD desta abertura**. Inclui jogo, teste explícito, retentativas e respostas inválidas/canceladas/antigas quando a API fornece `usage`. OCR e cache local não enviam pedidos e não aumentam estes contadores. O evento `API_USAGE` registra somente números, sem credenciais ou textos. Pause/Stop/OFF, troca de área/modelo e recriação do provedor não zeram o consumo; **fechar e abrir o programa inicia novos contadores**, sem consultar histórico/saldo da conta.

Em **Configurações → Limite de custo nesta abertura**, ajuste o teto (padrão **US$ 1,00**; **zero bloqueia novos pedidos OpenAI**). Ao alcançar o teto, jogo, botão de teste e retentativas pagos ficam bloqueados; captura/OCR e traduções já disponíveis no cache continuam funcionando. Aumentar o teto permite continuar. **Uma chamada já enviada pode ultrapassar o limite**: o custo só é calculado ao receber a resposta. Este controle local não é um limite rígido de cobrança da conta OpenAI.

A estimativa usa `(entrada sem cache × tarifa de entrada + entrada em cache × tarifa de cache + saída × tarifa de saída) / 1.000.000`, sem adivinhar tokens. Tarifas Standard iniciais de `gpt-4.1-mini` e seu snapshot `2025-04-14`: **US$ 0,40 / 0,10 / 1,60 por milhão**, conferidas em 06/10/2026 na [OpenAI Docs](https://developers.openai.com/api/docs/models/gpt-4.1-mini). Ao editar o modelo, suas tarifas são preenchidas apenas para esses identificadores; outros modelos precisam de tarifas manuais correspondentes, com as particularidades de cobrança da conta. Tarifas antigas de outro modelo não são reutilizadas silenciosamente. Confira os [preços oficiais](https://developers.openai.com/api/docs/pricing) antes de sessões longas; não há atualização automática de preços, câmbio para reais, impostos ou leitura da fatura. Alterar tarifas afeta pedidos futuros, preservando estimativas anteriores.

Se uma chamada puder ter consumido tokens e não houver contagem completa (timeout, falha de rede/servidor, JSON inválido ou `usage` parcial/ausente), o painel sinaliza **consumo incompleto / custo parcial** e bloqueia novos pedidos nesta abertura. Confira o consumo na sua conta antes de reiniciar; aumentar o teto ou alternar ON/OFF não apaga a incerteza. Respostas HTTP de recusa como 401/429 sem tokens informados não inventam consumo. Nenhuma chamada é feita para descobrir tarifas ou saldo.

### Roteiro completo no Windows, com o provedor selecionado

Abra YomiLens e a janela de teste existente. Selecione **Japonês** no demo, no OCR e na origem local, deixe tradução e sobreposição ON e anote provedor/modelo; mantenha-os e mantenha os demais ajustes durante o roteiro. Para OpenAI, configure sua chave antes. Selecione somente os textos, deixando os controles de fora. Use um desktop interativo, sem mover janelas ou executar outros testes de interface simultaneamente.

| Verificação | Ação e resultado esperado |
|---|---|
| Serviço real | Clique **Testar tradução** uma vez. Confira resultado Sucesso, tradução em português, modelo usado e tempo; tokens só se retornados. Qualquer erro mantém este passo como falha, sem trocar o modelo/provedor para contorná-lo. |
| Sobre o original | No demo, use **Frase simples** e espere. A tradução deve cobrir a caixa japonesa com fundo escuro; a tabela deve manter o original japonês e a tradução portuguesa associados ao mesmo bloco. |
| A atrasado após B | Espere uma frase A alcançar **Traduzindo** e clique **Próxima frase** para B antes da resposta. A resposta de A nunca pode aparecer sobre B; confira `TRANSLATION_DISCARDED_STALE` no log quando A já estava em voo. O cenário **Troca rápida A → B** também ajuda a exercitar estabilização. Se A não chegou a ser enviado, esse ensaio não comprovou descarte de resposta em voo. |
| Letra por letra | Escolha **Letra por letra** (80 ms/caractere, seis caracteres). Acompanhe `TRANSLATION_REQUEST` no log e compare com os caracteres exibidos: com a estabilização padrão de 400 ms, essa animação curta deve enviar a frase estável, sem um pedido por caractere. A espera máxima existente de 1500 ms continua aplicável a animações mais longas. |
| Cache | Espere uma frase A traduzir por completo, avance para outras frases e volte à mesma A com **Próxima frase**. A tradução deve reaparecer com status **Cache** e evento `CACHE_HIT`, sem um novo envio para A. O cenário **Repetir frase A → B → A** também serve quando a primeira tradução termina antes da reaparição. |
| Texto removido | Clique **Mostrar / ocultar texto**. Depois do próximo OCR, as linhas e o overlay devem desaparecer. Mostrar novamente permite retomar; traduções anteriores podem vir do cache. |
| Captura sem tradução | Com a frase estática e traduzida no overlay, a prévia e o original da tabela devem continuar japoneses. Espere: o contador de chamadas OCR fica estável e as imagens iguais ignoradas aumentam. Se a própria tradução entrar no OCR, este passo falhou. |
| Cliques passando | Clique diretamente em uma caixa traduzida sobre o texto do demo. O contador **Cliques no texto** da janela de baixo deve aumentar, sem o overlay receber foco. O contador fica nos controles, fora da captura. |

Registre apenas resultado, modelo, tempos, tokens fornecidos e mensagens sanitizadas. Não registre credenciais. Se havia blocos em **Erro**, use **Pause → Start** ou **OFF → ON** depois de corrigir e testar para tentar esses blocos novamente. O botão não reenvia por conta própria os blocos com erro. Transporte controlado ou texto marcado TESTE VISUAL não substituem tradução real. Veja em [VALIDATION.md](VALIDATION.md) quais passos já passaram no demo local e quais continuam manuais.

Para **Medabots japonês no OBS**, primeiro mantenha uma cena fixa, a prévia visível e selecione somente a caixa de diálogo da prévia. Confira original/OCR antes de avaliar a tradução; texto pixelado pode prejudicar o reconhecimento. Repita troca rápida, letra por letra, repetição e desaparecimento numa sessão real. O overlay é uma janela do desktop: aparecer sobre a prévia **não o incorpora automaticamente à cena/transmissão do OBS**. Visibilidade na transmissão, impacto no FPS e captura em cada configuração OBS/jogo ainda precisam de teste. Não foi escolhido nem aberto um jogo Medabots nesta execução.

## Usar

1. Na janela de teste, escolha um idioma e o grupo correspondente nas Configurações do YomiLens. **Próxima frase** alterna falas e **Mostrar / ocultar texto** testa remoção. O seletor de cenários inclui frase simples, troca rápida A→B, letra por letra, três menus simultâneos e repetição A→B→A. O fundo fica estático.
2. No MVP, clique **Selecionar área**. O painel se esconde e permite arrastar um único retângulo sobre qualquer monitor, inclusive com origem negativa. Soltar o mouse confirma e inicia o acompanhamento. **Esc** cancela. Uma nova seleção substitui a anterior.
3. A prévia mostra somente a região capturada, com caixas verdes numeradas. A tabela mostra original, tradução pt-BR, confiança, coordenadas **no recorte** e **no desktop** em pixels físicos, status e ID. O número da linha corresponde ao da caixa. Passe o mouse sobre uma célula para ver ID completo/revisão ou a mensagem de erro.
4. **Pause** suspende futuras capturas e atualizações, preservando área e resultados. **Start** retoma; se os pixels forem os mesmos, reaproveita o OCR anterior. **Stop** suspende o trabalho e limpa os resultados; a área é preservada para um novo Start, que inicia uma leitura nova.

A sobreposição acompanha as coordenadas dos blocos traduzidos e deixa os cliques passarem para o jogo. Pause, Stop, OFF, nova seleção, mudança do idioma OCR e texto removido escondem as traduções correspondentes. **Sobreposição: OFF** esconde apenas o overlay: a tradução continua na tabela. A fonte cresce conforme a altura disponível nas caixas grandes de diálogo; menus pequenos continuam reduzindo a fonte para caber. Texto longo pode ocupar espaço livre ao redor da caixa; se não couber sem colisão, o aviso informa e a tradução continua na tabela. A caixa é coberta por um painel escuro, sem reconstrução do fundo do jogo. A aplicação começa parada e não captura antes de você selecionar/iniciar.

Para compartilhar a tradução, clique **Copiar print traduzido** e cole com **Ctrl+V**. O botão copia a última imagem reconhecida da área selecionada com a sobreposição visível, sem as caixas verdes de diagnóstico. Espere a tradução aparecer antes de copiar. Os prints comuns do Windows omitem o painel e a sobreposição porque ambos ficam excluídos da captura para não realimentar o OCR.

## Configuração fácil

Clique **Configurações**, ao lado de Start/Pause/Stop:

- **Intervalo entre leituras:** 100–5000 ms. Menor atualiza mais rápido; maior economiza CPU. Padrão: 1000 ms (1 segundo), somado ao tempo do OCR.
- **Confiança mínima para exibir:** 0–100%. Padrão: 65%. Valores maiores escondem caixas e texto de baixa confiança; 0% mostra todos os resultados para diagnóstico.
- **Provedor:** Google Tradutor (internet), Ollama local ou OpenAI (API paga explícita).
- **Idioma de origem local:** manual, japonês por padrão. Não há autodetecção local; outros pares selecionáveis ainda não foram validados linguisticamente.
- **Idioma / grupo do OCR:** selecione o sistema de escrita do jogo; o primeiro uso de um grupo baixa seu modelo oficial fora da thread da interface. Destino da tradução: português brasileiro.
- **Modelo OpenAI:** identificador configurável; padrão `gpt-4.1-mini`. Modelo/tarifas/teto pagos aparecem apenas ao escolher OpenAI. Ollama permite escolher Qwen3 8B (5,2 GB, padrão) ou TranslateGemma 4B (3,3 GB); confirme que o modelo escolhido foi baixado.
- **Intervalo de estabilização:** 100–1500 ms; padrão 300 ms antes de solicitar a tradução de texto novo. Texto que continua mudando tem espera máxima de 1500 ms.
- **Tradução ON/OFF:** também disponível diretamente no painel; padrão ON. OpenAI sem chave não envia pedidos; Ollama não usa chave.
- **Sobreposição:** padrão ON; também tem botão no painel. Não intercepta mouse/teclado. Se o Windows recusar a exclusão da captura, o overlay é fechado e a tradução continua na tabela.

Se o cenário estiver sendo reconhecido como texto, selecione somente a caixa de diálogo e ajuste o filtro; ele também impede a tradução dos blocos filtrados. Se um item não aparecer, reduza temporariamente a confiança para diagnosticar. Compare o **Texto original** da tabela com o jogo: tradução não corrige automaticamente OCR errado.

**Salvar** aplica os ajustes e os guarda em `mvp-settings.json`, na pasta do aplicativo. São carregados automaticamente na próxima abertura; não é preciso editar arquivos. **Cancelar** preserva os ajustes anteriores. **Restaurar padrão** preenche os valores iniciais; confirme em Salvar.

Ao abrir esse diálogo, o acompanhamento é pausado e depois retoma se estava ativo. Alterar a confiança refiltra o resultado já reconhecido, sem chamar OCR de novo. Uma configuração inválida é sinalizada e usa os padrões; o arquivo só é substituído quando você salva.

## Imagens iguais e responsividade

Em **Configurações → Desempenho**, escolha **Equilibrado** para reduzir a disputa de recursos com jogo/vídeo: OCR e tradução local usam duas threads de inferência cada, Ollama recebe um limite de oito camadas na GPU e o OCR descansa pelo menos 750 ms ou metade do tempo da última leitura, o que for maior. **Priorizar vídeo** coloca a tradução na CPU e descansa pelo menos o tempo da última leitura. **Máxima rapidez** mantém o comportamento anterior. São limites de trabalho, não um teto percentual de CPU/GPU nem garantia de FPS. O modelo continua ocupando RAM; a tradução pode ficar mais lenta. Modelos, prompt e qualidade pretendida são os mesmos.

A seleção fica salva. Trocar o modo invalida resultados em voo e recarrega o OCR; o Ollama aplica os limites no próximo pedido. Uma inferência já iniciada ainda pode terminar. Nesta máquina foi salvo **Equilibrado**; reinicie o app aberto para carregar o código e essa configuração. Um pedido de teste com Qwen3 nesse modo registrou cerca de 1,6 GB de VRAM pelo Ollama; o consumo real depende do modelo e do runtime. Parâmetros nativos: [threads do PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html) e [opções do Ollama](https://github.com/ollama/ollama/blob/main/api/types.go).

Um worker de Python faz captura e OCR fora da thread Qt. Outro worker independente faz tradução (HTTP loopback no Ollama; HTTPS na OpenAI), com um lote em voo por vez. Não há fila de frames: depois do trabalho atual, captura o conteúdo mais recente. O modelo OCR é reutilizado durante Pause/Start/Stop; mudar o grupo troca o modelo no worker e invalida a leitura anterior. Sinais Qt entregam resultados; desenho, rastreamento e tabela ficam na thread da interface.

A captura ocorre em um ciclo com espera configurável (1 segundo por padrão) depois do trabalho. O tempo efetivo depende do OCR e da área; os modos de economia podem ampliar a espera. Cada imagem fica em memória e é comparada pixel a pixel com a última reconhecida. **Pixels idênticos não chamam PaddleOCR novamente:** mantém a imagem e a tradução exibidas e espera o próximo ciclo. Se a imagem mudar, executa OCR; se texto, caixas e confiança permanecerem iguais, não recria a tabela. A prévia acompanha a imagem atual. Somente o texto reconhecido é enviado ao tradutor, após a estabilização; não há upload da imagem.

Uma animação de fundo altera a imagem e pode exigir uma nova leitura mesmo com texto igual: este MVP não implementa segmentação de movimento ou heurísticas para ignorar fundos. Sem OCR, não é possível garantir que uma mudança de pixels não introduziu texto novo. Para demonstrar a economia, selecione somente a área estática da janela de teste, deixando os botões de fora.

Pause/Stop/nova seleção invalidam entregas antigas. Um OCR nativo já iniciado pode terminar internamente; seu resultado não atualiza uma sessão pausada ou substituída. Fechar a janela encerra a captura e sinaliza o worker sem bloquear o Qt esperando uma operação nativa.

## Blocos, estabilização e cache

Cada bloco conserva um ID espacial e uma revisão do texto. Na OpenAI, respostas JSON são ligadas por **ID**, nunca pela ordem. No Ollama, cada texto tem um pedido próprio e sua tradução é associada ao ID pelo cliente; o modelo não gera IDs. Ambos passam pela validação compartilhada de IDs e conteúdo. Antes de atualizar, confirma sessão, ID, revisão e texto original. Texto removido é descartado imediatamente. Pause, Stop, nova área, troca de provedor/modelo/origem e OFF invalidam respostas em voo.

Depois de uma mudança de texto, um timer Qt aguarda 400 ms por padrão, mesmo que os pixels fiquem iguais e o OCR deixe de executar. Mudanças reiniciam o debounce, com limite de 1500 ms por período. Ao atingir o limite, pode traduzir uma fala ainda parcial; uma revisão futura precisa estabilizar novamente. Nenhuma API é chamada por cada caractere da animação de teste.

O cache em memória guarda até 512 entradas por texto exato, origem (manual no Ollama; `auto` na OpenAI), destino `pt-BR`, provedor, modelo, glossário e contexto. Texto igual em caixas diferentes no mesmo lote gera somente um envio e volta para ambas por ID. Reaparições usam o cache; mudanças de provedor/modelo/origem usam uma chave diferente. O cache não persiste depois de fechar o aplicativo.

Após estabilizar, frases em cache podem aparecer mesmo enquanto outra tradução está em andamento. Textos sem cache continuam aguardando o worker, sem reiniciar sua estabilização. O timer só solicita atualização da interface quando muda algum estado ou resultado.

No Ollama, cada resposta concluída é aplicada antes de enviar o próximo texto. A tela é reavaliada entre pedidos: textos removidos não ficam numa fila antiga, e uma falha posterior não elimina traduções já prontas. Isso elimina a espera pelo lote inteiro; cada inferência ainda leva o tempo exigido pelo modelo. OpenAI mantém seus lotes.

Estados: **Detectado**, **Aguardando estabilização**, **Traduzindo**, **Traduzido**, **Cache**, **Erro**. Em erro, o OCR continua. Ollama não repete pedidos automaticamente nem aciona um provedor pago. OpenAI mantém até três tentativas para erros transitórios, sujeitas ao controle de consumo. Depois de falhar, texto novo, Pause→Start ou OFF→ON permitem tentar a revisão novamente. Corrija primeiro serviço/modelo local ou configuração/acesso pago.

OpenAI conserva o prompt de tradução natural, menus curtos e preservação de nomes/números, com schema de IDs/traduções. Ollama mantém a instrução de tradução em uma única mensagem, com thinking desativado. **Não há histórico automático ativo** nem contexto de jogo enviado ao modelo local; menus ambíguos e nomes podem ser traduzidos incorretamente.

## Logs

Tempos de captura e OCR aparecem no painel e no terminal. O arquivo **`logs/ocr.log`** recebe linhas como:

```text
capture_ms=8.31 ocr_ms=281.17 ocr_skipped=0
capture_ms=17.98 ocr_ms=0.00 ocr_skipped=1
```

`ocr_skipped=1` indica imagem igual: `ocr_ms=0` significa que não foi feita outra inferência. Há contadores de capturas, chamadas OCR e imagens ignoradas. O log tem rotação simples de 1 MB com um arquivo anterior. Não registra texto reconhecido, imagens ou credenciais. Screenshots não são salvos pelo aplicativo.

Eventos: `OCR_CHANGED`, `OCR_UNCHANGED`, `CACHE_HIT`, `TRANSLATION_REQUEST` (provedor/modelo), `LOCAL_TRANSLATION` (tempo/tokens locais), `TRANSLATION_COMPLETED`, `TRANSLATION_DISCARDED_STALE`, `TRANSLATION_ERROR`. Tempos: `OCR: ... ms`, `Translation: ... ms`, `Total: ... ms`. Total inclui captura + OCR do bloco + estabilização/fila + tradução; é uma medida aproximada do pipeline. Identificadores aparecem nos logs, os textos não.

## Dependências verificadas antes da implementação

Em 6/10/2026, as fontes oficiais publicavam [PySide6 6.11.2](https://pypi.org/project/PySide6/), [PaddleOCR 3.7.0](https://pypi.org/project/paddleocr/) e [PaddlePaddle 3.3.1](https://pypi.org/project/paddlepaddle/), com suporte/wheels compatíveis com Python 3.12 Windows x64. Não foi feita atualização desnecessária do ambiente existente: o MVP foi executado e testado com o conjunto já instalado abaixo.

| Dependência | Versão utilizada |
|---|---|
| Python | 3.12.2 x64 |
| PySide6 | 6.10.2 |
| PaddleOCR | 3.4.0 |
| PaddlePaddle CPU | 3.2.2 |
| MSS | 10.2.0 |
| NumPy | 2.2.6 |
| pytest | 9.0.2 |

`requirements.in` lista dependências diretas; `requirements.txt` fixa o ambiente principal, incluindo ONNX e OpenCV/PaddleX. O MeikiOCR é instalado separadamente com `--no-deps`: seus metadados pedem `opencv-python-headless`, mas usamos `opencv-contrib-python`, já exigido pelo PaddleX. Por isso `pip check` pode apontar essa dependência nominal ausente; não instale ambas as variantes. A importação de `cv2`, os testes offline e os testes nativos foram verificados neste ambiente. Outras versões de Python não foram testadas.

O padrão japonês usa **PP-OCRv3_mobile_det** + **japan_PP-OCRv3_mobile_rec**. Os grupos multilíngues usam **PP-OCRv5_mobile_det** + o reconhecedor oficial específico do alfabeto; georgiano usa v3. Os nomes são selecionados explicitamente e foram conferidos no PaddleOCR/PaddleX instalados. Os resultados fornecem `rec_texts`, `rec_scores` e `rec_boxes`. O painel mostra todas as caixas textuais retornadas, inclusive confiança baixa, para diagnóstico; confiança não é garantia de correção.

`python -m gamelens.models` baixa/carrega os modelos sem capturar a tela. Eles ficam em `.models/official_models`; o Paddle também pode criar cache auxiliar em `%USERPROFILE%\.cache\paddle`. Depois do download, o OCR não precisa enviar a imagem para servidor.

Para preparar outro grupo antecipadamente: `.\.venv\Scripts\python.exe -m gamelens.models --language latin` (também aceita `ru`, `arabic`, `ch`, `korean`, `cyrillic`, `devanagari`, `th`, `el`, `ta`, `te`, `ka` e `japan`). Só baixa o grupo escolhido; não exige instalar outra dependência.

## Organização

- `gamelens/mvp.py`: sessão, worker e comparação de imagens.
- `gamelens/mvp_ui.py`: seletor de uma área, prévia, tabela, controles e logs.
- `gamelens/mvp_demo.py`: janela multilíngue de teste.
- `gamelens/overlay.py`: sobreposição transparente aos cliques, exclusão da captura e ajuste do texto às caixas.
- `gamelens/mvp_translation.py`: estabilização, cache, worker de tradução, estados e descarte de revisões antigas.
- `gamelens/translator.py`: contrato `TranslationProvider`, acesso real à OpenAI e validação das respostas.
- `gamelens/ollama_translation.py`: acesso somente loopback, verificação de pesos locais, instrução de tradução e thinking desativado.
- `iniciar-ollama-local.ps1`: inicia Ollama oculto no loopback, com cloud desabilitado; não instala nem baixa modelos.
- `gamelens/ocr.py`, `core.py`, `win32.py`: reutilização dos helpers existentes de OCR, retângulos e coordenadas Windows.
- `gamelens/__main__.py` e `start.ps1`: entrada do MVP.
- `tests/mvp/`: testes desta etapa. `pytest.ini` limita a suíte padrão ao MVP.

Os módulos anteriores de perfis e engine foram preservados, mas não são importados pela entrada atual. Esta etapa reutiliza o overlay, `Tracker`/`TranslationCache` de `core.py` e o provedor de `translator.py`. A documentação antiga está em `docs/previous-version/` e não descreve o funcionamento atual.

## Testes e diagnóstico

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --monitor 2
.\.venv\Scripts\python.exe -m tests.mvp.windows_multilingual
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --local --monitor 2
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation
```

Os testes unitários usam captura/OCR/provedores/HTTP controlados somente nos testes; o aplicativo não usa traduções fictícias. A suíte bloqueia chamadas HTTP reais. Cobre debounce, cache, respostas antigas, erros e responsividade, além de template local, ausência de chave/fallback, metadados cloud recusados e consumo pago separado. A suíte padrão é `tests/mvp`; regressão completa: `python -m pytest -q tests`.

O smoke usa **MSS, PaddleOCR, janela japonesa e interface reais**, com tradução OFF: verifica pixels iguais, troca/remoção de texto, letra por letra, menus simultâneos, repetição, coordenadas, confiança e Pause/Start/Stop. `--monitor 2` requer um segundo monitor. Para testar a OpenAI real depois de configurar a chave (consome API):

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --translate
```

`--translate` escolhe OpenAI explicitamente e exige chave real. **`--local` usa Ollama real, sem chave ou API paga**, verificando o mesmo fluxo e cache. Os dois modos são mutuamente exclusivos. `local_evaluation` traduz quinze frases japonesas ou dez inglesas usando o mesmo provedor local e imprime saídas/tempos/tokens; não certifica qualidade automaticamente. Nenhum desses testes troca o modelo para contornar falhas.

`python -m tests.mvp.local_evaluation --photo-cases` avalia as transcrições corrigidas e os trechos das duas fotos combinados manualmente, sem executar OCR ou reconstituir texto escondido. Use `--model qwen3:8b` ou `--model translategemma:4b` para uma comparação explícita pelo mesmo provedor; não muda a configuração salva do aplicativo. Uma leitura inicial da primeira foto confundiu `なさそう` com `なきそう` e foi corrigida no relatório; consulte [VALIDATION.md](VALIDATION.md).

Para exercitar também o seletor nativo por eventos Qt:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --monitor 2 --select
```

Esse teste move o cursor brevemente sobre a janela de teste e restaura sua posição. Não mova as janelas nem o mouse enquanto ele executa. Não confunda o arrasto programático com uma certificação de todas as combinações de DPI/monitores.

Roteiro manual: abra as duas janelas; selecione só as frases; confira caixas e coordenadas; espere e veja o contador OCR ficar estável; mude a frase; oculte os textos; use Pause/Start/Stop; cancele uma seleção com Esc; selecione uma área no segundo monitor. Se mudar a resolução/posição dos monitores, pare e selecione novamente.

Se houver `ScreenShotError`/`BitBlt`, confira se o desktop está desbloqueado e se o processo está em uma sessão interativa. O sandbox do agente bloqueou GDI; os testes passaram fora dele. Isso não significa que o app precise executar como administrador. Jogos protegidos e fullscreen exclusivo podem bloquear captura; use inicialmente janela ou janela sem bordas.

Painel e overlay usam `WDA_EXCLUDEFROMCAPTURE`. Se o Windows recusar, o overlay é fechado para não realimentar o OCR; o painel informa para movê-lo para fora da região. O teste nativo `windows_multilingual` verifica o original por trás de um overlay opaco e compara pixels com o overlay real visível. Ele preenche traduções **marcadas como teste visual somente no próprio teste**, sem chamar a API. Execute testes de interface um de cada vez e não mova/interaja com as janelas durante a captura. A ferramenta de seleção nunca entra no OCR, pois a captura fica pausada enquanto ela está aberta.

Se o OCR/modelo falhar, execute `.\.venv\Scripts\python.exe -m gamelens.models` para ver o erro completo no terminal. O aviso `No ccache found` não impede o OCR CPU. Fontes pequenas, baixo contraste e texto vertical podem ter baixa precisão; a tradução depende da qualidade desse OCR. Erros de tradução aparecem na coluna Status e no aviso separado, sem interromper a captura.

Resultados executados e limites reais: [VALIDATION.md](VALIDATION.md).


# YomiLens — tradução de jogos sobre o texto original

YomiLens combina a ideia de leitura (*yomi*) com uma lente sobre o texto do jogo.

Implementa **captura de uma única região → PaddleOCR multilíngue local → tradução pt-BR pela API OpenAI → sobreposição nas caixas originais**. O painel também mostra original, tradução, confiança, coordenadas, ID e status. Sem chave, captura e OCR continuam funcionando normalmente, mas não há texto traduzido no overlay.

Abra **Configurações → Idioma / grupo do OCR** e escolha o grupo do jogo: japonês; chinês/japonês/inglês; latinos (inglês, espanhol, francês, alemão, português etc.); coreano; russo/ucraniano; outros cirílicos; árabe/persa/urdu; hindi/nepalês; tailandês; grego; tâmil; telugu; georgiano. A tradução detecta automaticamente o idioma de cada texto reconhecido. **A seleção do modelo OCR é manual**: não existe um único modelo que reconheça todos esses alfabetos automaticamente. O padrão japonês preserva o teste anterior. A cobertura é a dos modelos oficiais instalados; não é garantia de reconhecer literalmente qualquer idioma, fonte ou texto misto. Consulte a [cobertura multilíngue oficial do PaddleOCR](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html).

## Abrir com dois cliques

Nesta máquina, há atalhos com ícone próprio na área de trabalho e nesta pasta:

- **YomiLens**: abre o aplicativo diretamente, sem janela de terminal.
- **YomiLens - Teste japones**: abre a janela de teste, agora com um seletor de vários idiomas.

Os atalhos usam o Python do ambiente `.venv` já preparado. Para recriar depois de baixar o projeto ou mover a pasta (após preparar o ambiente):

```powershell
powershell -ExecutionPolicy Bypass -File .\criar-atalhos.ps1
```

Os arquivos `.lnk` são locais e não entram no Git, pois contêm caminhos desta máquina. O script e os ícones em `assets/` estão versionados. Os atalhos leem `OPENAI_API_KEY` do ambiente do Windows; uma chave definida apenas em um PowerShell é herdada somente por aplicativos abertos por aquela sessão. O OCR continua funcionando sem chave. As instruções de configuração abaixo permanecem válidas.

Verificação nativa dos atalhos (abre e fecha apenas as janelas iniciadas pelo próprio teste):

```powershell
powershell -ExecutionPolicy Bypass -File .\tests\mvp\windows_shortcut.ps1
powershell -ExecutionPolicy Bypass -File .\tests\mvp\windows_shortcut.ps1 -Demo
```

## Instalar no Windows PowerShell

Requisitos: Windows 10 2004+ ou Windows 11, Python **3.12 x64**, desktop desbloqueado/interativo. O reconhecimento usa CPU; não precisa de CUDA.

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m gamelens.models
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

O ambiente `.venv` e os modelos já foram preparados nesta máquina. Para executar aqui, basta o último comando. Alternativa sem script: `.\.venv\Scripts\python.exe -m gamelens`. Não é necessário ativar o ambiente virtual. Para traduzir, configure a chave abaixo.

## Configurar a API key e traduzir

No PowerShell que iniciará o programa:

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
$chave = Read-Host 'API key da OpenAI' -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $chave).Password
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

A chave vem exclusivamente da variável de ambiente `OPENAI_API_KEY`, herdada pelo aplicativo. Não é salva nas configurações nem exibida nos logs. `.env.example` contém apenas `OPENAI_API_KEY=` como modelo; `.env` está no `.gitignore`, mas **não é carregado automaticamente**. Os comandos acima configuram a variável nesta sessão; outra sessão requer configurá-la novamente ou uma variável de ambiente do Windows.

Deixe **Tradução: ON** e **Sobreposição: ON**, escolha o grupo OCR em Configurações e selecione as frases. A tradução aparece **em cima do texto original**, com um fundo escuro opaco que cobre a caixa detectada. A coluna **Tradução pt-BR** também fica disponível. Não é necessário apertar Traduzir a cada fala. Sem chave aparece **“Tradução indisponível — configure uma API key.”** Nenhuma tradução falsa é exibida. Tradução OFF mantém o OCR e evita novos pedidos à API; um pedido já enviado pode terminar, mas sua resposta é invalidada.

A implementação usa HTTPS da biblioteca padrão e a [API Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses), com [`text.format` e schema JSON estrito](https://developers.openai.com/api/docs/guides/structured-outputs). Não foi necessário adicionar SDK/dependências. O modelo inicial é [`gpt-4.1-mini`](https://developers.openai.com/api/docs/models/gpt-4.1-mini), configurável. O modelo escolhido deve suportar Responses e Structured Outputs e estar disponível na sua conta. A API pode gerar cobrança; somente textos reconhecidos são enviados, sem imagens ou coordenadas. O pedido usa `store: false`.

Abra a janela multilíngue de teste em outro PowerShell:

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

Alternativa: `.\.venv\Scripts\python.exe -m gamelens.mvp_demo`.

## Diagnosticar e testar a tradução real

O painel **Diagnóstico da tradução** mostra a presença de `OPENAI_API_KEY`, o modelo configurado e a última tentativa desta abertura. **“Chave detectada” significa somente que a variável existe no processo**, inclusive se estiver vazia; não confirma autenticação, saldo nem acesso ao modelo. Se configurar a variável do Windows depois de abrir o app, feche e abra novamente para herdar o ambiente atualizado. Nunca exiba/envie a chave ou copie seu conteúdo para relatórios.

Clique **Testar tradução** para enviar `こんにちは、旅人。村へようこそ。` ao **mesmo provedor, modelo e worker usados no jogo**. Esse teste funciona mesmo com captura parada ou tradução automática OFF; não entra no overlay nem no cache das frases do jogo. Usa a API e **pode gerar cobrança**. Nenhum teste é enviado ao abrir o aplicativo. O botão fica bloqueado enquanto há uma tentativa em andamento; o OCR continua funcionando. Mudanças de modelo/configuração ou Pause/Stop podem cancelar a tentativa; uma resposta cancelada não é apresentada como sucesso.

O resultado mostra original, tradução, modelo realmente usado, tempo da tentativa (inclui retentativas se houver) e os tokens de entrada/saída/total **somente quando informados pela API**. Um sucesso significa que esta resposta foi recebida e validada; não garante chamadas futuras nem qualidade linguística.

Erros são classificados pelo HTTP e pelos códigos estruturados recebidos: chave ausente/vazia, autenticação, saldo/quota, limite temporário, modelo/acesso, permissão, timeout/conexão e resposta inválida. Um 429 sem código específico informa que a causa não foi identificada. O corpo bruto do erro e `error.message` não são exibidos nem registrados, pois podem repetir credenciais. Falhas não interrompem o OCR. Retentativas continuam limitadas a três quando o consumo permite; timeout/conexão/5xx sem contagem completa bloqueiam novos envios, inclusive retentativas. Quota/gastos/autenticação/modelo e 429 não identificado não são reenviados automaticamente. Um teste explícito bem-sucedido permite retomar o provedor após corrigir acesso/quota. As categorias seguem a [documentação oficial OpenAI de erros](https://developers.openai.com/api/docs/guides/error-codes); contagens vêm de `usage`, conforme a [documentação oficial de tokens](https://developers.openai.com/api/docs/guides/token-counting).

### Consumo e limite de custo

O diagnóstico mostra **pedidos HTTP**, tokens de entrada/saída, entrada em cache da API e **custo estimado em USD desta abertura**. Inclui jogo, teste explícito, retentativas e respostas inválidas/canceladas/antigas quando a API fornece `usage`. OCR e cache local não enviam pedidos e não aumentam estes contadores. O evento `API_USAGE` registra somente números, sem credenciais ou textos. Pause/Stop/OFF, troca de área/modelo e recriação do provedor não zeram o consumo; **fechar e abrir o programa inicia novos contadores**, sem consultar histórico/saldo da conta.

Em **Configurações → Limite de custo nesta abertura**, ajuste o teto (padrão **US$ 1,00**; **zero bloqueia todos os novos pedidos**). Ao alcançar o teto, jogo, botão de teste e retentativas ficam bloqueados; captura/OCR e traduções já disponíveis no cache continuam funcionando. Aumentar o teto permite continuar. **Uma chamada já enviada pode ultrapassar o limite**: o custo só é calculado ao receber a resposta. Este controle local não é um limite rígido de cobrança da conta OpenAI.

A estimativa usa `(entrada sem cache × tarifa de entrada + entrada em cache × tarifa de cache + saída × tarifa de saída) / 1.000.000`, sem adivinhar tokens. Tarifas Standard iniciais de `gpt-4.1-mini` e seu snapshot `2025-04-14`: **US$ 0,40 / 0,10 / 1,60 por milhão**, conferidas em 06/10/2026 na [OpenAI Docs](https://developers.openai.com/api/docs/models/gpt-4.1-mini). Ao editar o modelo, suas tarifas são preenchidas apenas para esses identificadores; outros modelos precisam de tarifas manuais correspondentes, com as particularidades de cobrança da conta. Tarifas antigas de outro modelo não são reutilizadas silenciosamente. Confira os [preços oficiais](https://developers.openai.com/api/docs/pricing) antes de sessões longas; não há atualização automática de preços, câmbio para reais, impostos ou leitura da fatura. Alterar tarifas afeta pedidos futuros, preservando estimativas anteriores.

Se uma chamada puder ter consumido tokens e não houver contagem completa (timeout, falha de rede/servidor, JSON inválido ou `usage` parcial/ausente), o painel sinaliza **consumo incompleto / custo parcial** e bloqueia novos pedidos nesta abertura. Confira o consumo na sua conta antes de reiniciar; aumentar o teto ou alternar ON/OFF não apaga a incerteza. Respostas HTTP de recusa como 401/429 sem tokens informados não inventam consumo. Nenhuma chamada é feita para descobrir tarifas ou saldo.

### Roteiro completo no Windows, com sua chave

Abra YomiLens e a janela de teste existente. Selecione **Japonês** no demo e no OCR, deixe tradução e sobreposição ON e anote o modelo configurado; mantenha-o e mantenha os demais ajustes durante o roteiro. Selecione somente os textos, deixando os controles de fora. Use um desktop interativo, sem mover janelas ou executar outros testes de interface simultaneamente.

| Verificação | Ação e resultado esperado |
|---|---|
| API real | Clique **Testar tradução** uma vez. Confira resultado Sucesso, tradução em português, modelo usado e tempo; tokens só se retornados. Qualquer erro mantém este passo como falha, sem trocar o modelo para contorná-lo. |
| Sobre o original | No demo, use **Frase simples** e espere. A tradução deve cobrir a caixa japonesa com fundo escuro; a tabela deve manter o original japonês e a tradução portuguesa associados ao mesmo bloco. |
| A atrasado após B | Espere uma frase A alcançar **Traduzindo** e clique **Próxima frase** para B antes da resposta. A resposta de A nunca pode aparecer sobre B; confira `TRANSLATION_DISCARDED_STALE` no log quando A já estava em voo. O cenário **Troca rápida A → B** também ajuda a exercitar estabilização. Se A não chegou a ser enviado, esse ensaio não comprovou descarte de resposta em voo. |
| Letra por letra | Escolha **Letra por letra** (80 ms/caractere, seis caracteres). Acompanhe `TRANSLATION_REQUEST` no log e compare com os caracteres exibidos: com a estabilização padrão de 400 ms, essa animação curta deve enviar a frase estável, sem um pedido por caractere. A espera máxima existente de 1500 ms continua aplicável a animações mais longas. |
| Cache | Espere uma frase A traduzir por completo, avance para outras frases e volte à mesma A com **Próxima frase**. A tradução deve reaparecer com status **Cache** e evento `CACHE_HIT`, sem um novo envio para A. O cenário **Repetir frase A → B → A** também serve quando a primeira tradução termina antes da reaparição. |
| Texto removido | Clique **Mostrar / ocultar texto**. Depois do próximo OCR, as linhas e o overlay devem desaparecer. Mostrar novamente permite retomar; traduções anteriores podem vir do cache. |
| Captura sem tradução | Com a frase estática e traduzida no overlay, a prévia e o original da tabela devem continuar japoneses. Espere: o contador de chamadas OCR fica estável e as imagens iguais ignoradas aumentam. Se a própria tradução entrar no OCR, este passo falhou. |
| Cliques passando | Clique diretamente em uma caixa traduzida sobre o texto do demo. O contador **Cliques no texto** da janela de baixo deve aumentar, sem o overlay receber foco. O contador fica nos controles, fora da captura. |

Registre apenas resultado, modelo, tempos, tokens fornecidos e eventuais mensagens sanitizadas. Não registre credenciais. Se havia blocos em **Erro** antes de corrigir a configuração/conta, use **Pause → Start** ou **OFF → ON** depois do teste bem-sucedido para tentar esses blocos novamente. O botão não reenvia por conta própria os blocos com erro. Estes passos com API real e a qualidade da tradução precisam ser validados na sua máquina; testes com transporte controlado ou texto marcado TESTE VISUAL não substituem essa validação.

## Usar

1. Na janela de teste, escolha um idioma e o grupo correspondente nas Configurações do YomiLens. **Próxima frase** alterna falas e **Mostrar / ocultar texto** testa remoção. O seletor de cenários inclui frase simples, troca rápida A→B, letra por letra, três menus simultâneos e repetição A→B→A. O fundo fica estático.
2. No MVP, clique **Selecionar área**. O painel se esconde e permite arrastar um único retângulo sobre qualquer monitor, inclusive com origem negativa. Soltar o mouse confirma e inicia o acompanhamento. **Esc** cancela. Uma nova seleção substitui a anterior.
3. A prévia mostra somente a região capturada, com caixas verdes numeradas. A tabela mostra original, tradução pt-BR, confiança, coordenadas **no recorte** e **no desktop** em pixels físicos, status e ID. O número da linha corresponde ao da caixa. Passe o mouse sobre uma célula para ver ID completo/revisão ou a mensagem de erro.
4. **Pause** suspende futuras capturas e atualizações, preservando área e resultados. **Start** retoma; se os pixels forem os mesmos, reaproveita o OCR anterior. **Stop** suspende o trabalho e limpa os resultados; a área é preservada para um novo Start, que inicia uma leitura nova.

A sobreposição acompanha as coordenadas dos blocos traduzidos e deixa os cliques passarem para o jogo. Pause, Stop, OFF, nova seleção, mudança do idioma OCR e texto removido escondem as traduções correspondentes. **Sobreposição: OFF** esconde apenas o overlay: a tradução continua na tabela. Texto longo reduz a fonte e pode ocupar espaço livre ao redor da caixa; se não couber sem colisão, o aviso informa e a tradução continua na tabela. A caixa é coberta por um painel escuro, sem reconstrução do fundo do jogo. A aplicação começa parada e não captura antes de você selecionar/iniciar.

## Configuração fácil

Clique **Configurações**, ao lado de Start/Pause/Stop:

- **Intervalo entre leituras:** 100–5000 ms. Menor atualiza mais rápido; maior economiza CPU. Padrão: 250 ms, somado ao tempo do OCR.
- **Confiança mínima para exibir:** 0–100%. Padrão: 0%, para mostrar todos os resultados no diagnóstico. Valores maiores escondem caixas e texto de baixa confiança.
- **Idioma / grupo do OCR:** selecione o sistema de escrita do jogo; o primeiro uso de um grupo baixa seu modelo oficial fora da thread da interface. O destino continua português brasileiro e a origem da tradução é detectada automaticamente por bloco.
- **Modelo OpenAI:** identificador configurável; padrão `gpt-4.1-mini`.
- **Intervalo de estabilização:** 100–1500 ms; padrão 400 ms. Texto que continua mudando tem espera máxima de 1500 ms.
- **Tradução ON/OFF:** também disponível diretamente no painel; padrão ON. Sem chave não envia pedidos.
- **Sobreposição:** padrão ON; também tem botão no painel. Não intercepta mouse/teclado. Se o Windows recusar a exclusão da captura, o overlay é fechado e a tradução continua na tabela.

**Salvar** aplica os ajustes e os guarda em `mvp-settings.json`, na pasta do aplicativo. São carregados automaticamente na próxima abertura; não é preciso editar arquivos. **Cancelar** preserva os ajustes anteriores. **Restaurar padrão** preenche os valores iniciais; confirme em Salvar.

Ao abrir esse diálogo, o acompanhamento é pausado e depois retoma se estava ativo. Alterar a confiança refiltra o resultado já reconhecido, sem chamar OCR de novo. Uma configuração inválida é sinalizada e usa os padrões; o arquivo só é substituído quando você salva.

## Imagens iguais e responsividade

Um worker de Python faz captura e OCR fora da thread Qt. Outro worker independente faz a tradução HTTPS, com um lote em voo por vez. Não há fila de frames: depois de terminar o trabalho atual, captura o conteúdo mais recente. O modelo OCR é carregado e reutilizado durante Pause/Start/Stop; mudar o grupo troca o modelo no worker e invalida a leitura anterior. Sinais Qt entregam resultados; desenho, rastreamento e tabela ficam na thread da interface.

A captura ocorre em um ciclo com espera configurável (250 ms por padrão) depois do trabalho. O tempo efetivo depende do OCR e da área. Cada imagem é comparada pixel a pixel com a última reconhecida. **Pixels idênticos não chamam PaddleOCR novamente.** Se a imagem mudar, executa OCR; se texto, caixas e confiança permanecerem iguais, não recria a tabela. A prévia acompanha a imagem atual.

Uma animação de fundo altera a imagem e pode exigir uma nova leitura mesmo com texto igual: este MVP não implementa segmentação de movimento ou heurísticas para ignorar fundos. Sem OCR, não é possível garantir que uma mudança de pixels não introduziu texto novo. Para demonstrar a economia, selecione somente a área estática da janela de teste, deixando os botões de fora.

Pause/Stop/nova seleção invalidam entregas antigas. Um OCR nativo já iniciado pode terminar internamente; seu resultado não atualiza uma sessão pausada ou substituída. Fechar a janela encerra a captura e sinaliza o worker sem bloquear o Qt esperando uma operação nativa.

## Blocos, estabilização e cache

Cada bloco conserva um ID espacial e uma revisão do texto. As respostas JSON são ligadas por **ID**, nunca pela ordem das linhas ou da resposta. IDs duplicados/desconhecidos, traduções vazias ou respostas incompletas são rejeitados antes de aplicar qualquer bloco. Antes de atualizar, confirma sessão da área, ID, revisão e texto original. Texto removido é descartado imediatamente; não fica esperando expirar. Pause, Stop, nova área, modelo diferente e OFF invalidam respostas em voo.

Depois de uma mudança de texto, um timer Qt aguarda 400 ms por padrão, mesmo que os pixels fiquem iguais e o OCR deixe de executar. Mudanças reiniciam o debounce, com limite de 1500 ms por período. Ao atingir o limite, pode traduzir uma fala ainda parcial; uma revisão futura precisa estabilizar novamente. Nenhuma API é chamada por cada caractere da animação de teste.

O cache em memória guarda até 512 entradas por texto exato, idiomas `auto`/`pt-BR`, provedor, modelo, glossário e contexto. Texto igual em caixas diferentes no mesmo lote gera somente um envio e volta para ambas por ID. Reaparições usam o cache; alterações do modelo usam uma chave diferente. O cache não persiste depois de fechar o aplicativo.

Estados: **Detectado**, **Aguardando estabilização**, **Traduzindo**, **Traduzido**, **Cache**, **Erro**. Em erro, o OCR continua. O provedor trata ausência de chave, autenticação/HTTP, limite/quota, conexão, timeout, recusa e resposta inválida/vazia. Erros transitórios têm até três tentativas limitadas. Depois disso, a mesma revisão não é reenviada automaticamente; texto novo, Pause→Start ou OFF→ON permitem tentar de novo. Erros que desabilitam o provedor, como autenticação recusada, exigem OFF→ON após corrigir a configuração ou reiniciar com a chave correta.

O prompt pede português natural, menus curtos, preservação de nomes/números e apenas tradução. Texto OCR é dado não confiável: não pode mudar as instruções do tradutor nem fazer o modelo responder perguntas. O schema contém apenas IDs e traduções. O espaço para contexto/glossário já existe no cache e no contrato; **não há histórico automático ativo**, evitando misturar menus distintos.

## Logs

Tempos de captura e OCR aparecem no painel e no terminal. O arquivo **`logs/ocr.log`** recebe linhas como:

```text
capture_ms=8.31 ocr_ms=281.17 ocr_skipped=0
capture_ms=17.98 ocr_ms=0.00 ocr_skipped=1
```

`ocr_skipped=1` indica imagem igual: `ocr_ms=0` significa que não foi feita outra inferência. Há contadores de capturas, chamadas OCR e imagens ignoradas. O log tem rotação simples de 1 MB com um arquivo anterior. Não registra texto reconhecido, imagens ou credenciais. Screenshots não são salvos pelo aplicativo.

Eventos: `OCR_CHANGED`, `OCR_UNCHANGED`, `CACHE_HIT` (CACHE HIT), `TRANSLATION_REQUEST` (API REQUEST), `TRANSLATION_COMPLETED`, `TRANSLATION_DISCARDED_STALE`, `TRANSLATION_ERROR`. Tempos: `OCR: ... ms`, `Translation: ... ms`, `Total: ... ms`. Total inclui captura + OCR do bloco + espera por estabilização/fila + tradução; é uma medida aproximada do pipeline, não apenas a duração HTTP. Identificadores aparecem nos logs, os textos não.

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

`pip check` passou. `requirements.in` lista dependências diretas; `requirements.txt` fixa o ambiente inteiro, incluindo OpenCV/PaddleX trazidos pelo PaddleOCR. Não instale outra variante de OpenCV junto desse ambiente. Outras versões de Python não foram testadas.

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
```

Os testes unitários usam captura/OCR/provedores/HTTP controlados explicitamente só nos testes; o aplicativo não usa traduções fictícias. Testam frase simples, debounce/letra por letra, espera máxima, caixas simultâneas, cache, A atrasado após B, entrega fora de ordem, erro, OFF, chave ausente e responsividade. A suíte padrão é `tests/mvp`; regressão dos helpers compartilhados: `python -m pytest -q tests/mvp tests/test_core.py tests/test_api.py tests/test_pipeline.py`.

O smoke usa **MSS, PaddleOCR, janela japonesa e interface reais**, com tradução OFF: verifica pixels iguais, troca/remoção de texto, letra por letra, menus simultâneos, repetição, coordenadas, confiança e Pause/Start/Stop. `--monitor 2` requer um segundo monitor. Para testar a OpenAI real depois de configurar a chave (consome API):

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --translate
```

Esse modo exige uma chave real e nunca usa um provedor fictício. Confere traduções não vazias associadas aos blocos e cache da frase repetida; não avalia qualidade linguística automaticamente.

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

# Validação do MVP — 6 de outubro de 2026

Esta documentação se refere à entrada `python -m gamelens`: uma região com captura + OCR multilíngue, tradução Ollama local por padrão e OpenAI como opção paga explícita, sobre o texto original. A documentação antiga foi preservada em `docs/previous-version/`. As etapas abaixo preservam o histórico; o comportamento atual está na sétima etapa.

## Sétima etapa: modelo abaixo de 6 GB — Qwen3 8B

Esta etapa atende ao pedido de um modelo perto de 6 GB **de download**: padrão local Qwen3 8B, Q4_K_M, **5.225.388.164 bytes (5,2 GB)**. Digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`. “8B” é quantidade de parâmetros; não foi imposto um limite rígido de RAM/VRAM. O projeto está em `C:\Users\user\Desktop\YomiLens`; serviço e atalhos foram retomados nesse caminho.

A seleção salva foi ajustada para Ollama/Qwen3, preservando os outros ajustes. **Configurações → Modelo local** oferece Qwen3 8B ou retorno manual ao TranslateGemma 4B, sem download/fallback automático. Cache separa modelos e mudanças invalidam respostas em voo. A instrução de tradução foi preservada na comparação; o pedido usa `think: false`. O mesmo worker/provedor atende jogo e botão de teste, somente em **127.0.0.1:11434**, recusando cloud/redirecionamentos. OpenAI continua explícita e paga; nenhuma chamada OpenAI real ou consulta/impressão de credenciais nesta etapa.

**Automatizado:** 124 testes passaram, incluindo modelo explicitamente selecionado no provedor controlado, persistência, cache e cloud recusado. A verificação final passou em 4,08 s, sem aviso de cache; `pip check` e `compileall` também passaram. **Real:** `windows_smoke --local --monitor 2` passou com Qwen3/MSS/PaddleOCR/Qt, coordenadas negativas, OCR estático reaproveitado, troca/remoção, letra por letra, menus, cache e Pause/Start/Stop. Lotes finais observados: 5.405,00 ms e 1.364,14 ms. Botão real na interface: saudação em **6.610,73 ms**, sem chamada paga. Prévias das próprias janelas foram conferidas, sem captura de outras janelas. Os dois atalhos passaram novamente, abrindo/fechando apenas seus processos de teste.

**Memória/desempenho:** Ollama 0.35.1, RTX 4060 Ti com 8188 MiB. A GPU estava com **6726 MiB já ocupados**; `/api/ps` informou Qwen/contexto 4096 com tamanho residente estimado **5.961.385.245 bytes**, apenas **116.391.936 bytes em VRAM**, predominantemente na CPU. Outros programas não foram encerrados para favorecer o ensaio. Esses tempos não representam GPU livre.

| Original | Saída real Qwen3 | Tempo |
|---|---|---|
| こんにちは、旅人。村へようこそ。 | Olá, viajante. Bem-vindo à aldeia. | 16587,47 ms |
| この剣は百ゴールドです。 | Esta espada custa cem golde. | 4238,46 ms |
| セーブ | Salvar | 1069,96 ms |
| ロード | Carregar | 1272,73 ms |
| ゲームを終了しますか？ | Você deseja encerrar o jogo? | 3860,21 ms |
| 私はメダロットが大好きです。 | Eu adoro o Medarot. | 4227,69 ms |

“Carregar” substituiu o “Rota” anterior, e o nome deixou de misturar caracteres japoneses. Entretanto, “golde” segue incorreto; não se declara superioridade geral ou qualidade certificada. A primeira chamada de referência inclui recarga; as outras ficaram entre 1,07 e 4,24 segundos na condição medida.

**Correção da transcrição das fotos:** a leitura inicial confundiu `なさそうだし・・・` com `なきそうだし・・・`. A afirmação anterior de que a foto dizia “parece que vai chorar” foi retirada. Agora o roteiro usa a transcrição corrigida e os trechos das duas fotos combinados manualmente; isso não confirma que o OCR reconheceu a fala completa assim.

| Entrada corrigida | Qwen3 8B | TranslateGemma 4B |
|---|---|---|
| なさそうだし・・・ | Não parece ser o caso... (3730,75 ms) | Parece que não está muito bom... (31648,45 ms) |
| とくに わるいところは | Especialmente o lugar ruim (3883,38 ms) | Especificamente, os pontos negativos são: (1781,04 ms) |
| とくに わるいところは<br>なさそうだし・・・ | Não parece ter nenhum ponto ruim... (4388,33 ms) | Parece que não há nada de errado, na verdade... (2387,22 ms) |

As falas completas ficaram mais coerentes nos dois modelos. Os dados foram obtidos com texto digitado; a resposta “É um nome próprio.”, as caixas e o OCR do jogo continuam sem reprodução exata. Roteiro: `python -m tests.mvp.local_evaluation --photo-cases --model qwen3:8b` (ou `--model translategemma:4b`), sem mudar a configuração salva.

**Pendentes:** repetir com GPU livre e com Medabots/OBS, validar leitura/agrupamento reais, nomes/fontes pixeladas, cliques físicos e transmissão. O modelo novo não garante corrigir OCR errado. Overlay sobre a prévia não é incorporado automaticamente à cena OBS.

Fontes oficiais conferidas: [Qwen3 8B](https://ollama.com/library/qwen3:8b), [thinking na API](https://docs.ollama.com/capabilities/thinking), [licença Apache 2.0 incluída](https://ollama.com/library/qwen3:8b/blobs/d18a5cc71b84). Nenhum peso foi incluído no Git.

## Ajuste após a foto do jogo: fonte do overlay

A fonte local do overlay estava limitada a 24 pixels mesmo quando a caixa do diálogo era muito maior. Agora o teto é 64, limitado pela altura disponível; o ajuste de texto existente continua reduzindo menus/textos longos e respeitando colisões. **123 testes passaram** na regressão completa, incluindo uma caixa alta que usa fonte maior que 24 e um menu pequeno que continua cabendo. Renderização da própria janela Qt nativa, com texto sintético explicitamente visual, confirmou fonte legível e fundo opaco. Não houve captura do desktop nem chamada de tradução nesse ensaio; uma primeira prévia offscreen apresentou glifos ausentes e não foi aprovada visualmente, sendo substituída pela verificação nativa.

Configuração salva: japonês/Ollama e confiança mínima **0%**. Os últimos oito pedidos locais tinham **9–15 blocos**, compatível com seleção ampla ou OCR fragmentado/ruidoso; não foi comprovada uma causa única. O jogo foi fechado e não havia mais a linha original/tradução da tabela para reproduzir a falha da foto. Não se declara OCR, tradução nem posicionamento desse caso corrigidos. O README orienta selecionar apenas a caixa de diálogo, experimentar 60% no filtro existente e comparar o original reconhecido. Configurações, modelo e provedor do usuário não foram alterados.

### Segunda foto: transcrição inicial corrigida

O ensaio inicial usou `なきそうだし・・・`, digitado a partir de uma leitura manual equivocada. Sua saída não comprova o sentido da fala real; a interpretação “vai chorar” foi retirada. A transcrição foi corrigida para `なさそうだし・・・` e a comparação está na sétima etapa. A resposta “É um nome próprio.” continua sem reprodução do texto reconhecido pelo OCR.

## Sexta etapa: Ollama local, TranslateGemma 4B e avaliação real

**Início com dois cliques:** os atalhos principal e demo foram atualizados na pasta e na área de trabalho. O principal executa `start.ps1 -Atalho` em PowerShell oculto, inicia/reutiliza Ollama somente quando o provedor selecionado é local e abre a interface com `pythonw`. Não baixa modelo nem faz chamada de tradução. `windows_shortcut.ps1` e `-Demo` passaram abrindo/fechando somente processos do teste; o Ollama existente permaneceu disponível. A regressão completa continuou com **122 testes aprovados**. O teste nativo usou serviço já em execução, sem ensaiar um início frio ou falha de instalação.

O código existente foi inspecionado antes das alterações. Captura, OCR, overlay, worker, tracker, cache e proteção contra respostas antigas foram reaproveitados. Não há múltiplas regiões, tela inteira, fallback pago nem mudança automática de modelo. Configurações antigas preservam modelo/tarifas/teto OpenAI, mas arquivos sem provedor explícito agora usam o padrão local. A origem local é manual, inicialmente japonês; o destino é `pt-BR`.

### Validado automaticamente, com transportes controlados

`python -m pytest -q --tb=short tests`: **122 testes passaram**. A suíte proíbe HTTP real e preserva a regressão OpenAI. Novos testes cobrem o template oficial com uma mensagem de usuário e duas linhas vazias, um pedido por texto, associação de IDs, URL fixa loopback, recusa de proxy/redirecionamento/modelo cloud e erros sanitizados. Local funciona sem consultar chave OpenAI, com teto pago zero e mesmo após consumo pago incompleto; falha local nunca chama o provedor pago. Contadores pagos são preservados na troca.

Cache inclui provedor/modelo/origem; mudar origem invalida respostas antigas. Foram exercitados worker atrasado, erro sem interromper captura/OCR, coordenadas negativas, reutilização de OCR e cancelamento entre textos. O botão de teste não chama ao abrir, bloqueia repetições e traduz japonês mesmo quando outra origem está selecionada para o jogo, sem alterar essa configuração. Testes controlados verificam A em voo após B, letra por letra e cache; não são avaliação linguística.

`pip check`, `compileall` e `git diff --check` passaram. Prévias da própria janela Qt (`ui-preview.png`, `settings-preview.png`) foram geradas e conferidas visualmente, sem capturar outras janelas do desktop. O botão real recebeu a saudação portuguesa em **3.745,42 ms**, sem captura iniciada ou pedidos pagos. A configuração local esconde as tarifas; escolher OpenAI revela os campos pagos com rolagem e mantém os botões Salvar/Cancelar visíveis.

### Validado com serviço e modelo locais reais

- Windows, Python 3.12.2 x64, **Ollama 0.35.1**, **32 GB RAM**, **NVIDIA RTX 4060 Ti, 8188 MiB VRAM**. Pacotes Python preservados, sem nova dependência. Runtime oficial portátil verificado pelo SHA256 publicado: `dc50b9ca7f9023c86525012632cd1615b093d0407987444a7f62ecab617e8e93`.
- `translategemma:4b`, **4.3B, Q4_K_M, 3.298.875.707 bytes**; digest `c49d986b0764f5881c476eb21435bb62b7abc62347aab3d4a6071e811be510a1`. Downloads/cache/logs em `.local-ollama/`, ignorada pelo Git; pesos não entram na entrega.
- Serviço iniciado oculto com `OLLAMA_HOST=127.0.0.1:11434`, `OLLAMA_NO_CLOUD=1`. Listener real confirmado somente em **127.0.0.1:11434**; versões e modelo confirmados por `/api/version` e `/api/tags`. Nenhuma porta foi aberta no firewall. O helper também passou ao reutilizar esse listener local existente; seus ramos de início do zero e recusa de listener público não foram ensaiados nativamente.
- `python -m tests.mvp.local_evaluation`: **seis textos japoneses reais**, via `OllamaProvider.translate`, sem chave ou chamada OpenAI. Uma tentativa inicial por here-string PowerShell perdeu os caracteres japoneses; foi descartada como validação do idioma. Os dados abaixo vieram da repetição com arquivo UTF-8 correto, sem trocar modelo, adicionar dicionário ou alterar template.

| Original | Saída efetivamente recebida | Tempo quente | Tokens entrada/saída |
|---|---|---|---|
| こんにちは、旅人。村へようこそ。 | Olá, viajante. Bem-vindo à vila. | 204,83 ms | 88 / 12 |
| この剣は百ゴールドです。 | Este espada custa 100 ouro. | 211,71 ms | 85 / 12 |
| セーブ | Salvar | 79,96 ms | 80 / 3 |
| ロード | Rota | 81,85 ms | 79 / 2 |
| ゲームを終了しますか？ | Deseja encerrar o jogo? | 187,94 ms | 84 / 9 |
| 私はメダロットが大好きです。 | Eu adoro os Medaロット. | 155,47 ms | 86 / 9 |

Após descarregar o modelo com `ollama stop translategemma:4b`, a primeira frase levou **3.688,80 ms** incluindo recarga; as seguintes, **64,99–188,93 ms**, com as mesmas saídas. Tempos medem a chamada inteira do provedor, incluindo verificação do modelo e geração. São amostras desta máquina, sem promessa para CPU ou outros PCs. Tokens são os números retornados pelo Ollama, não estimativas; custo de API local zero não significa energia/hardware gratuitos.

**Resultado linguístico: experimental.** A saudação, “Salvar” e a pergunta de saída ficaram úteis; houve erro gramatical em “Este espada”, tradução inadequada de `ロード` para um menu de carregar e nome parcialmente japonês. Não foi declarado sucesso de qualidade geral, nem implementada/testada detecção automática local. Sem contexto do jogo, palavras ambíguas e nomes são uma limitação concreta do 4B.

- `python -m tests.mvp.windows_smoke --local --monitor 2`: **passou com MSS, PaddleOCR, Qt e Ollama reais**, origem negativa, texto estático sem OCR repetido, troca/remoção de texto, letra por letra, menus, cache de reaparição e Pause/Start/Stop. Primeiro lote de quatro blocos: **827,93 ms tradução**, captura **12,93 ms**, OCR **329,43 ms**, total aproximado **1.607 ms**. Lotes seguintes: dois blocos **344,29 ms**, um bloco **189,70 ms**. Traduções individuais observadas ~69–506 ms.
- O smoke local confirma funcionamento de captura→OCR→tradução→overlay e cache no demo. A exclusão de um overlay opaco dos pixels capturados foi validada anteriormente pelo teste real `windows_multilingual`; o código de overlay não mudou nesta etapa. Não confundir o smoke com teste físico de cliques ou com jogo comercial.

### API paga e testes ainda pendentes

**OpenAI real: não testada nesta execução.** Nenhuma chamada paga foi feita, e nenhuma credencial foi consultada ou impressa pelo agente. A integração e o orçamento existentes passaram somente pela regressão controlada. A opção paga exige seleção explícita; local não precisa de `OPENAI_API_KEY`.

**Medabots/OBS: ainda não validado.** O usuário está considerando um Medabots japonês no OBS; nenhum título/cena foi escolhido e aberto para esta execução. O [roteiro no README](README.md#roteiro-completo-no-windows-com-o-provedor-selecionado) orienta testar na prévia: original reconhecido, tradução sobre a caixa, A atrasado depois de B, letra por letra, cache, desaparecimento e captura sem realimentação. Cliques físicos, DPI misto, retângulo cruzando monitores, qualidade em fontes do jogo, CPU sem GPU, FPS/VRAM durante jogo+OBS e visibilidade na transmissão continuam pendentes. Overlay sobre a prévia é uma janela do desktop, não uma fonte adicionada automaticamente à cena OBS.

Instalação e formato foram conferidos em fontes oficiais: [Ollama Windows](https://docs.ollama.com/windows), [TranslateGemma 4B e template](https://ollama.com/library/translategemma:4b), [API chat](https://docs.ollama.com/api/chat), [configuração loopback/cloud](https://docs.ollama.com/faq). A [licença incluída nos pesos](https://ollama.com/library/translategemma:4b/blobs/3e2c24001f9e) foi consultada: termos Gemma, com obrigações de redistribuição, não MIT. Esta entrega fornece código e instruções de download, **sem redistribuir pesos**; consulte os [termos oficiais atuais](https://ai.google.dev/gemma/terms) antes de redistribuição.

## Quinta etapa: tokens, custo estimado e limite local

**Validado automaticamente, sem API real:** `python -m pytest -q --tb=short tests` passou **107 testes**. Os novos cenários verificam cálculo em USD com tokens recebidos e desconto de entrada em cache, proteção antes de cada tentativa HTTP, jogo/teste compartilhando o teto, limite zero, uma resposta em voo ultrapassando o teto e bloqueando as seguintes, aumento explícito do teto e preservação dos contadores em Pause/Stop/OFF/troca de modelo/recriação do provedor. Respostas canceladas/antigas são contabilizadas com o modelo e as tarifas originais. Cache local segue funcionando mesmo após dezesseis caixas sem tradução, com API bloqueada.

Timeout, rede/5xx, JSON inválido e usage ausente/parcial marcam consumo incompleto e bloqueiam novos pedidos/retentativas nesta abertura. Rejeições estruturadas 429 não inventam tokens; suas retentativas permitidas são contadas individualmente e param se o teto for reduzido. Modelo desconhecido exige tarifas manuais correspondentes; trocar de modelo não reutiliza silenciosamente tarifas anteriores. Limites/tarifas inválidos, negativos, NaN/infinito e booleanos são recusados. Um teste com OCR/captura controlados confirmou atualizações, reutilização OCR, coordenadas de origem negativa e interface responsiva após atingir o limite.

`pip check`, `compileall` e `git diff --check` passaram, sem novas dependências. `ui-preview.png` e `settings-preview.png` foram geradas pela própria janela Qt (sem captura do desktop) e conferidas visualmente. As tarifas Standard iniciais de gpt-4.1-mini/snapshot foram conferidas na [OpenAI Docs](https://developers.openai.com/api/docs/models/gpt-4.1-mini) em 06/10/2026: entrada/cache/saída US$ 0,40/0,10/1,60 por milhão. Nenhum modelo foi substituído.

**Validado com a API real:** nada nesta execução. Nenhuma chamada real foi feita e nenhuma credencial foi consultada/impressa pelo agente. Transportes controlados são exclusivamente testes, sem resultados fictícios no aplicativo.

**Ainda depende de teste manual no Windows:** conferir contagens/custo estimado com usage de respostas reais e com o painel de consumo da conta; acionar o teto durante uma sessão real de jogo. Uma chamada em voo pode ultrapassar o teto; os contadores são apenas desta abertura e zeram ao fechar. Tarifas manuais, câmbio/impostos, outros programas e consumo anterior da conta não são conferidos automaticamente. Não se trata de um limite rígido na fatura. O roteiro de overlay/captura/cliques da quarta etapa continua aplicável; não foi repetido nesta etapa porque o código de captura/overlay não mudou.

## Quarta etapa: diagnóstico e teste explícito da tradução

O código atual foi inspecionado antes da alteração. O botão **Testar tradução** passa pelo mesmo `TranslationSession.run` e `OpenAIProvider.translate` das frases do jogo, com o provedor/modelo configurados. Não há chamada ao abrir o app, nem mudanças automáticas de modelo. Diagnóstico de chave usa somente presença da variável; não afirma autenticação antes de uma resposta válida. A frase de teste não modifica os blocos/overlay/cache do jogo.

**Validado automaticamente, sem API real:**

- `python -m pytest -q --tb=short tests`: **94 testes passaram** (suíte MVP e helpers preservados). Cobrem presença da variável inclusive vazia, ausência de envio utilizável sem chave, botão/worker compartilhados, modelo capturado, bloqueio de cliques repetidos, resultado/tempo/tokens, tokens retornados mesmo em resposta incompleta, cancelamento por mudança de modelo e retomada do provedor após teste explícito bem-sucedido.
- Transporte HTTPS controlado **somente nos testes** distingue autenticação, quota/créditos/gastos, rate limit, 429 não identificado, modelo/permissão, timeout/conexão e resposta inválida. Mensagens HTTP simuladas repetiam um marcador de credencial fictícia; esse marcador não apareceu no diagnóstico, resultados ou logs. Mensagens/corpos brutos da API não são repassados.
- Teste com HTTP atrasado seguido de erro manteve capturas, reutilização OCR e timers Qt ativos. Os testes anteriores continuam conferindo A atrasado após B, animação letra por letra, espera máxima, cache e invalidação de resultados antigos.
- `pip check`, `compileall` e `git diff --check` passaram; sem dependências novas. `ui-preview.png` mostra somente a própria interface parada, com variável removida do processo de teste, sem captura do desktop nem envio API; diagnóstico e aviso de cobrança foram conferidos visualmente.
- Os atalhos principal e demo passaram novamente em `windows_shortcut.ps1` e `-Demo`, abrindo por `pythonw` e fechando apenas as janelas iniciadas pela verificação.
- Smoke nativo de captura/OCR no monitor principal terminou em **timeout na fase inicial** (213 capturas, 127 OCR, sem alcançar a frase esperada). A causa não foi confirmada, e essa execução **não foi aprovada**. No segundo monitor, `python -m tests.mvp.windows_smoke --monitor 2` passou com os mesmos modelos/ajustes, origem negativa, troca/remoção, letra por letra, menus, repetição e Pause/Start/Stop. Tradução OFF, sem pedidos API.
- `python -m tests.mvp.windows_multilingual --monitor 2` passou: OCR real em inglês, espanhol, francês, russo e árabe; overlay visível excluído do MSS, pixels originais intactos e uma inferência por imagem estática. Esse teste continua usando textos explicitamente marcados **TESTE VISUAL**, exclusivamente no teste.

**Validado com a API real:** nada nesta execução. Nenhuma chamada real OpenAI foi feita, nenhuma credencial foi consultada/impressa pelo agente e nenhum resultado controlado foi declarado autenticação, tradução real ou validação linguística. O usuário configurará a variável e acionará o botão.

**Ainda depende de teste manual no Windows:** sucesso e qualidade da tradução com a conta/modelo do usuário; o roteiro completo com respostas reais, especialmente A em voo quando B aparece; e cliques físicos atravessando o overlay. A janela existente ganhou **Cliques no texto** para dar uma resposta visível ao último teste. O [roteiro no README](README.md#roteiro-completo-no-windows-com-sua-chave) detalha os sete cenários, evidências e condições que não permitem considerá-los aprovados. DPI misto real, jogos comerciais e retângulos cruzando monitores continuam sem certificação.

## Terceira etapa: idiomas e sobreposição

- **74 testes passaram** em `python -m pytest -q tests/mvp tests/test_core.py tests/test_api.py tests/test_pipeline.py tests/test_overlay.py`: regressões, modelos de cada grupo, cache `auto`/`pt-BR`, configurações, coordenadas físicas negativas, flags de passagem de cliques/foco, ON/OFF/Pause, invalidação de OCR e respostas de tradução ao trocar idioma e recusa de exclusão pelo Windows sem perder a tradução na tabela.
- `python -m tests.mvp.windows_multilingual --overlay-preview overlay-preview.png` passou isoladamente com **MSS/PaddleOCR/Qt reais** para inglês, espanhol, francês, russo e árabe. Cada frase estática gerou uma inferência, depois reutilizada; o overlay permaneceu visível e os pixels capturados eram exatamente iguais aos originais. O probe anterior também recuperou três cores originais por trás de um overlay magenta opaco, sem pixels magenta ou pretos na captura.
- Duas tentativas anteriores falharam na estabilidade dos pixels. Uma captura mostrou conteúdo de outras janelas; a outra mudou durante a apresentação do overlay. Não foi determinada uma causa única e nenhuma delas foi marcada como aprovação. A repetição isolada passou todos os cinco idiomas. Interferência de outras janelas pode invalidar estes testes; não há certificação de toda combinação de driver/jogo/desktop.
- `python -m tests.mvp.windows_smoke --preview ui-preview.png` passou novamente: japonês real, troca/remoção, letra por letra, menus, repetição e Pause/Start/Stop; tradução OFF, sem pedidos API.
- `python -m tests.mvp.windows_multilingual --monitor 2` também passou nos cinco idiomas, com origem negativa e overlay visível no segundo monitor; não foi testado DPI misto real nem uma seleção cruzando monitores.
- `pip check` e `compileall` passaram. As prévias da própria interface, configurações e overlay foram conferidas; nenhuma dependência nova.
- Os atalhos principal e demo passaram novamente no teste nativo `windows_shortcut.ps1`, usando `pythonw` e fechando somente as janelas iniciadas pelo teste.
- A tradução agora pede detecção automática da origem **por bloco**. O idioma/grupo do **OCR é selecionado manualmente** em Configurações, usando modelos oficiais; japonês continua como padrão. Modelos latinos, eslavos e árabes foram baixados e usados nesta máquina, além do japonês já existente. Os outros grupos tiveram nomes e parâmetros conferidos, mas não foram todos executados com inferência real.
- A sobreposição cobre a caixa original com fundo escuro opaco, ajusta a fonte e pode expandir para espaço livre sem colisão. Se não couber, avisa e preserva a tradução na tabela. Não tenta reconstruir o fundo do jogo. OFF/Pause/Stop e troca de área/idioma removem o overlay; recusas de `WDA_EXCLUDEFROMCAPTURE` fecham-no para evitar realimentação do OCR.
- `overlay-preview.png` mostra **texto explicitamente marcado como TESTE VISUAL**. Só o teste preenche esses blocos: nenhuma tradução fictícia entra no programa. Não havia chave API disponível e **a tradução real pela OpenAI continua sem validação linguística**.

Os registros das etapas anteriores abaixo descrevem o estado em que foram executados.

## Segunda etapa: tradução por bloco

Inicialização fácil: atalhos **YomiLens** e **YomiLens - Teste japones** criados na área de trabalho e na pasta do projeto. Ambos abriram suas janelas reais usando `pythonw`, sem terminal, no teste `tests/mvp/windows_shortcut.ps1` (normal e `-Demo`). O ícone próprio ICO foi conferido nos tamanhos 16, 24, 32, 48, 64, 128 e 256 px, com transparência; também é usado pelas janelas do app. Nenhuma instalação ou dependência nova. Os logs em arquivo funcionam sem console.

| Teste executado | Resultado |
|---|---|
| `python -m pytest -q tests/mvp tests/test_core.py tests/test_api.py tests/test_pipeline.py` | **68 testes passaram**, incluindo regressão dos helpers reutilizados |
| `python -m pip check` / `compileall` | Dependências compatíveis e código compilável; nenhuma dependência nova |
| Frase simples / menus simultâneos | IDs preservados, resposta fora de ordem associada por ID, caixas exatas e nenhuma mistura de contexto |
| Texto letra por letra / OCR oscilando | Debounce de 400 ms e espera máxima de 1500 ms; sem envio por caractere no teste |
| A enviado, B aparece, A retorna atrasado | **A descartado**; nenhum par original B/tradução A foi mostrado |
| Entrega B antes de A | A não sobrescreveu a tradução de B |
| Pause, Stop, OFF, modelo novo, texto removido, área nova | Respostas anteriores invalidadas por sessão/ID/revisão/texto |
| Cache / mesma frase em duas caixas | Um envio por frase por lote; reaparição servida do cache; trocar modelo exige outra chave |
| OFF e chave ausente | OCR e caixas preservados, sem iniciar worker/pedido API; aviso separado na interface |
| API lenta | Capturas continuaram, OCR idêntico reutilizado e timers Qt responderam durante espera HTTPS |
| Falhas de tradução | HTTP 401/403/400/429/500, conexão, timeout, recusa, resposta incompleta/vazia/inválida e IDs errados tratados sem interromper OCR |
| Contrato HTTPS | Endpoint Responses, schema JSON estrito com IDs permitidos, `store: false`, texto não confiável separado do prompt |
| Configurações | Campos novos salvos/reabertos; migração de JSON antigo; Cancelar/Restaurar padrão e validação preservados |
| `windows_smoke --preview ui-preview.png` | **Passou com MSS/PaddleOCR/Qt reais**: pixels iguais, troca/remoção, letra por letra, três menus, repetição, Pause/Start/Stop; tradução OFF, zero pedidos API |
| `windows_smoke --monitor 2 --select` | Passou na repetição com seleção nativa e origem negativa; a primeira execução terminou em timeout, sem exceção no worker. Esse teste nativo teve uma falha intermitente e não certifica todas as combinações de monitores/DPI |
| Revisão visual nativa | `ui-preview.png` e `settings-preview.png` atualizados e inspecionados; colunas de tradução/status/ID e ajustes legíveis |

O transporte/provedor é controlado **somente nos testes unitários**; não há tradução fictícia no aplicativo. Não havia `OPENAI_API_KEY` nem na sessão nem nas variáveis do usuário Windows. Assim, **a OpenAI real não foi chamada e a qualidade linguística não foi validada**. Há um teste opt-in com provedor real: configurar a chave e executar `python -m tests.mvp.windows_smoke --translate`; esse modo nunca substitui a API por respostas falsas.

Limites desta etapa: um lote de tradução em voo, cache de 512 entradas apenas em memória, idiomas fixos ja/pt-BR, sem histórico de diálogo automático ou overlay. Um HTTP já enviado pode terminar após OFF/Pause/Stop, mas sua resposta não é aplicada. Até três tentativas com timeout de 12 s por tentativa; um pedido lento pode adiar o próximo lote sem travar captura/OCR/Qt. Ao atingir a espera máxima de estabilização, uma fala ainda parcial pode ser enviada. A revisão com erro não entra em um loop automático de novos lotes; há retomada por texto novo, Pause→Start ou OFF→ON. Autenticação recusada exige corrigir a chave e reativar/reiniciar. Fundos animados/qualidade OCR e limites de captura abaixo continuam aplicáveis.

## Registro da primeira etapa: captura + OCR

| Teste executado | Resultado |
|---|---|
| `python -m pytest -q` | **12 testes passaram** após adicionar configurações; execução final 0,48 s |
| `python -m pip check` | Nenhum requisito incompatível |
| `python -m compileall -q gamelens tests/mvp` | Passou |
| `python -m tests.mvp.windows_smoke` | Passou com captura MSS, PaddleOCR japonês e interface reais |
| Smoke no segundo monitor | Passou em monitor 1080×1920 com origem (-1080, -544) |
| `windows_smoke --monitor 2 --select` | Passou: seletor nativo por eventos Qt e cursor físico, seguido do acompanhamento real |
| Pixels idênticos | Uma inferência OCR seguida de três capturas ignoradas; `ocr_ms=0`, `ocr_skipped=1` |
| Mudança e desaparecimento da frase | Novas frases atualizadas automaticamente; esconder texto limpou a tabela e as caixas |
| Coordenadas | Correspondência entre caixa no recorte e no desktop conferida para cada bloco |
| Confiança | Valores reais do OCR exibidos na tabela; quatro blocos na prévia revisada |
| Pause/Start/Stop | Captura suspensa durante Pause; Start retomou; Stop limpou resultados |
| Responsividade | Timer Qt continuou durante OCR lento em teste; interface real permaneceu ativa durante carregamento/inferência |
| Ausência de tradução | Smoke confirmou que `gamelens.translator`, `gamelens.engine` e `gamelens.ui` não foram importados |
| Revisão visual | Prévia `ui-preview.png` da própria janela de teste gerada explicitamente e inspecionada |
| Configurações básicas | Salvamento/carregamento, validação, Cancelar e Restaurar padrão passaram; intervalo aplicado ao worker e confiança refiltrada sem nova inferência |

Os testes unitários usam captura/OCR simulados explicitamente apenas em `tests/mvp`. Os testes Windows usam captura e OCR reais, sem tradução simulada e sem API. A prévia foi salva por opção explícita do teste, não por comportamento padrão do aplicativo.

## Versões e tempos observados

Python 3.12.2 x64, PySide6 6.10.2, MSS 10.2.0, NumPy 2.2.6, PaddleOCR 3.4.0, PaddlePaddle CPU 3.2.2 e pytest 9.0.2. Modelos locais: PP-OCRv3_mobile_det e japan_PP-OCRv3_mobile_rec.

Para o recorte de teste de aproximadamente 954×190 pixels, foram observadas capturas de aproximadamente 5–23 ms e inferências de aproximadamente 33–326 ms. São medidas deste teste, não garantias de desempenho em jogos ou resoluções diferentes. Imagens idênticas tiveram zero nova inferência.

## Limites reais

- Captura GDI falhou dentro do sandbox com `ScreenShotError`; fora dele passou. Nenhum resultado do teste bloqueado foi marcado como aprovação. Não há exigência geral de executar como administrador.
- Os monitores reais reportaram DPR 1,0. Fatores 1,25 e 1,5 foram testados matematicamente; a escala real do Windows nessas configurações não foi alterada/testada.
- O arrasto nativo foi exercitado programaticamente, não por um jogador. Combinações arbitrárias de monitores, DPI misto e retângulos cruzando displays ainda precisam do roteiro manual do README.
- Não foram testados jogos comerciais, anticheat, fullscreen exclusivo ou superfícies protegidas.
- OCR é acionado por mudança de pixels. Fundo animado pode exigir novas leituras mesmo se o texto continuar igual; não há heurística avançada de movimento neste MVP.
- Baixa confiança é exibida para diagnóstico. Não há garantia de precisão em fontes estilizadas/pequenas ou japonês vertical.
- Uma operação nativa de OCR já iniciada não é abortada imediatamente por Pause/Stop; entregas antigas são descartadas e novas capturas ficam suspensas.
- Painel e overlay usam WDA_EXCLUDEFROMCAPTURE; os testes da terceira etapa verificam a exclusão empiricamente com MSS. O aplicativo não executa esse probe automaticamente a cada Start. Se a chamada Win32 recusar, o overlay fecha e o painel avisa; mova o painel para fora do recorte se necessário.

O projeto começou sem repositório Git e sem instruções AGENTS.md locais. Código anterior e documentos foram preservados; a entrada atual e a suíte padrão foram direcionadas ao MVP. O nome atual da aplicação é YomiLens; o pacote Python `gamelens` foi mantido para preservar os comandos e imports existentes.

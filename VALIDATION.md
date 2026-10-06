# Validação do MVP — 6 de outubro de 2026

Esta documentação se refere à entrada `python -m gamelens`: uma região com captura + OCR multilíngue e tradução OpenAI opcional por bloco, sobre o texto original. A documentação antiga foi preservada em `docs/previous-version/`.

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

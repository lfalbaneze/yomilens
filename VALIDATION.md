# Validação do MVP — 7 de outubro de 2026

## Redução de memória para inglês — 10 de outubro de 2026

- Após o pedido para reduzir memória, inglês foi configurado em **Argos direto → PT-BR**, CPU/int8, duas threads e desempenho Equilibrado. Área, OCR Latinos, confiança 83%, escala e intervalos foram preservados. Qwen e TranslateGemma foram descarregados; `/api/ps` confirmou nenhum modelo Ollama residente. Não houve novo download. Ollama continua disponível por seleção explícita e agora usa `keep_alive=2m`, em vez de 15 minutos.
- Reaproveitado `en_pb` 1.9 já instalado. O carregador agora exige apenas as etapas necessárias para a origem selecionada e troca as etapas quando a origem muda; japonês mantém `ja_en` 1.1 → `en_pb` 1.9. A chave de cache distingue inglês e japonês. Configurações, aviso do provedor e teste de tradução mostram a origem correta; Argos oferece somente japonês e inglês na seleção.
- Dez frases inglesas reais pelo provedor: primeira chamada **3,14 s**, seguintes **27–42 ms**. Exemplos: “Pode me ajudar?”, “Fique de olho nele.”, “Só estou brincando.”, “Não baixe a guarda.”. Ainda há limitações linguísticas: “cem ouros” e “Não no meu turno.” podem ser menos naturais ou perder nuances. Relatório: `logs/translation-en-argos-final.json`, com conexões externas bloqueadas.
- Memória do processo de avaliação do tradutor: **479 MB residentes**, pico de 505 MB, **1,67 GB comprometidos** no Windows. Não é consumo de VRAM; Argos e seu separador de sentenças foram configurados para CPU. O processo inclui Python, Qt importado e bibliotecas nativas; os valores não representam apenas o arquivo de pesos nem um limite fixo.
- Integração real **OCR Latinos → agrupamento → Argos → encaixe da sobreposição** passou nas quatro imagens de teste inglesas, incluindo uma fala em duas linhas. As quebras visuais são convertidas em espaços somente na entrada inglesa do Argos, evitando que o modelo traduza cada linha como parágrafo independente; a coluna Original preserva as quebras. “Could you give me a hand\nwith this locked door?” virou “Pode me ajudar com essa porta trancada?”.
- Essa integração usou **0,98 GB de RAM residente**, pico de 0,985 GB e **2,33 GB comprometidos**. OCR: 121–275 ms; tradução carregada: 33–55 ms; primeira tradução: 1,14 s, com as bibliotecas do OCR já importadas. São números do processo de teste com fontes de demonstração, sem captura ao vivo ou medição de FPS. Relatório: `logs/english-argos-pipeline.json`.
- TranslateGemma 4B em Equilibrado foi comparado: aproximadamente 1,1 GB de VRAM e 0,69–1,22 s por frase carregada, mas mudou “Don't let your guard down” para “Não se deixe enganar.”. Não foi escolhido para o inglês. Relatório: `logs/translation-en-light.json`.
- **157 testes passaram**, incluindo carregamento inglês sem arquivos japoneses, troca de origem, cache separado, escolhas de idioma, cancelamento e preservação das linhas originais. Após juntar as quebras na entrada inglesa, os seis testes Argos e a integração real foram repetidos e passaram.

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.argos_evaluation --source-language en
```

## Inglês → PT-BR, diálogo e velocidade — avaliação anterior de 10 de outubro de 2026

- Pesos ausentes do Qwen3 8B repostos pelo Ollama (cerca de 5,2 GB). Nesta avaliação, a configuração usou `source_language=en`, `ocr_language=latin`, `ollama_model=qwen3:8b` e `resource_mode=normal`; depois foi substituída pelo Argos conforme a seção acima. Área, escala 100%, confiança 83%, intervalos e demais ajustes foram preservados. O aplicativo continua usando somente tradução local, sem fallback remoto.
- O prompt pede PT-BR natural e preservação dos participantes da ação. Termos japoneses do glossário entram somente quando presentes na frase; exemplos de partículas distinguem “veio ver o professor” de “o professor veio”. Inglês inclui o sentido monetário de `gold`. Menus exatos ainda evitam geração; falas completas passam pelo modelo real. O modelo fica carregado por até 15 minutos após o último pedido.
- Dez frases inglesas avaliadas pelo mesmo `OllamaProvider` nos modos Equilibrado e Máxima rapidez. Respostas iguais nos dois modos: `Could you give me a hand?` → “Você poderia me ajudar?”, `I'm just pulling your leg.` → “Estou só brincando com você.” e `This sword costs one hundred gold.` → “Esta espada custa cem moedas de ouro.” As saídas ainda podem ser menos naturais, como “Mantenha os olhos nele.” para `Keep an eye on him.`.

| Medida de tradução | Equilibrado | Máxima rapidez |
|---|---:|---:|
| Mediana, excluindo a primeira chamada de cada sequência | 3.408 ms | 221 ms |
| Faixa dessas nove chamadas | 2.928–4.481 ms | 162–324 ms |
| Memória de GPU informada pelo Ollama | 1,62 GB | 5,58 GB |

O ganho mediano foi de aproximadamente **15,4×**, com Qwen3 8B em uma RTX 4060 Ti de 8 GB. Não inclui captura, OCR, espera de estabilização ou carregamento. A primeira chamada após trocar o modo levou 66,7 s na comparação e 81,9 s no primeiro teste de integração; manter os pesos carregados evita repetir essa etapa em pausas curtas. Maior uso de GPU pode disputar recursos com o jogo. Registros: `logs/translation-en-balanced.json` e `logs/translation-en-fast.json`.

- Inglês em duas linhas agora usa o agrupamento conservador existente antes de chegar ao tradutor: alinhamento, proximidade, largura e pontuação final. O ponto final ASCII também é reconhecido. Menus curtos e frases já completas ficam independentes. Isso reduz duas chamadas a uma para as continuações reconhecidas; não cobre qualquer layout ou parágrafo de três ou mais linhas.
- Teste real offline **PaddleOCR Latinos → agrupamento → Qwen → `fit_text`**: quatro imagens de teste com Segoe UI, três frases simples e uma quebrada em duas linhas, todas reconhecidas exatamente acima de 97,5% de confiança. `Could you give me a hand\nwith this locked door?` virou uma única tradução: “Você poderia me ajudar com essa porta trancada?”. OCR de 154–335 ms e tradução de 217–487 ms, com modelo carregado; quatro encaixes aprovados. Relatório em `logs/english-pipeline.json`. São imagens de teste, não prints de um jogo inglês; conexões externas foram bloqueadas durante essa integração.
- Os sete prints japoneses passaram novamente por OCR → Qwen → `fit_text`, mantendo transcrições exatas e encaixe. O professor agora saiu como “Você veio novamente ver o professor Medarot?”, Densuke Land ficou preservado e `中学校` virou ensino fundamental II. Ainda há erros de nuance: uma execução inseriu “sua escola” onde o original diz “esta escola”; `ちょっとみせてごらん` sem espaços continua virando “Dá uma olhada aqui.”. As saudações podem ganhar uma pergunta implícita. Isso é melhora nos casos observados, não aprovação geral da tradução japonesa. Relatórios: `logs/translation-ja-final.json` e `logs/dialogue-qwen-pipeline.json`; chamadas da integração variaram de 0,12 a 3,52 s.
- O botão **Testar tradução** usa a frase inglesa quando a origem local é inglês, exibe o original efetivamente enviado e avisa quando o resultado pertence a outra origem/modelo. **155 testes passaram**, incluindo agrupamento inglês, menus independentes, glossário sem termos alheios, diagnóstico inglês e descarte de resultados de configurações anteriores. O jogo ao vivo e o impacto no FPS não foram medidos nesta rodada.

Para repetir, sem alterar as configurações salvas:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation --source-language en --model qwen3:8b --resource-mode normal --output logs/translation-en-fast.json
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation --source-language en --model qwen3:8b --resource-mode balanced --output logs/translation-en-balanced.json
.\.venv\Scripts\python.exe -m tests.mvp.local_evaluation --source-language ja --model qwen3:8b --resource-mode normal --output logs/translation-ja-final.json
```

## Prints reais de diálogo — 9 de outubro de 2026

- Nove PNGs da pasta `prints teste` foram comparados em 100% e 50%, com os modelos Meiki reais e conexões externas bloqueadas. Registros em `logs/dialogue-baseline.json` e `logs/dialogue-after.json`; as variantes de recorte, interpolação e margem estão nos demais arquivos `logs/dialogue-*.json`.
- Causa reproduzida: o detector cortava traços no limite da caixa; mudar apenas a confiança não corrigia o texto. A integração agora dá margem de 10% a caixas com texto ampliado (>32 px) tocando o limite, com coordenadas limitadas à imagem. Fontes menores preservam o caminho anterior, pois dar margem degradou saudações corretas a 50%. Texto claro ampliado é binarizado antes da redução, corrigindo `ケ` sem substituir nomes por frases fixas. A imagem original não é alterada.

| Print novo | Leitura com escala 100% | Confiança |
|---|---|---|
| `224407.png` | `おにい様どちらへ?` | 87,72% |
| `224423.png` | `すこしこの中学校をのぞいていくよ` | 88,19% |
| `224515.png` | `こんにちはー` | 88,18% |
| `224524.png` | `やあこんにちは` | 87,87% |
| `224636.png` | `ここがデンスケランドかぁ` | 90,53% |

Os nomes abreviados na tabela são os sufixos de `Captura de tela 2026-10-09 ...`. Essas cinco falas passaram pelo filtro local de 83%. O reconhecimento da imagem inteira levou aproximadamente 132–283 ms nessa execução; os tempos não incluem captura, carga inicial ou tradução e não são uma medição de desempenho durante o jogo.

- `pixel fodido.png` continua correto em 100%: `ここがデンスケランドかあ`, 90,39%. `pixel tela fodida.png` continua correto em 50%: `またメダロットはかせにあいにきたのかい?`, 86,31%; em 100% ainda erra parte da frase. O menu verde `224505.png` continua falhando em texto estilizado de baixo contraste. No menu HD antigo, os rótulos Medarot G e Álbum seguem corretos; Navi em 100% fica em 82,86%, abaixo do filtro de 83% nesse enquadramento, enquanto em 50% chega a 84,73%. Não foi baixado modelo nem alterada a configuração para esconder esses limites.
- Teste real OCR → filtro → Ollama TranslateGemma 4B → `fit_text`: sete transcrições verificadas por igualdade, sete respostas não vazias e sete traduções com espaço nas caixas. Resultado em `logs/dialogue-pipeline.json`. Isso verifica reconhecimento e encaixe, **não aprovação da qualidade linguística**: `中学校` virou “escola primária”, e a fala do professor Medarot virou “E o Medaロット também veio visitar?”. As demais respostas também podem perder nuances ou deformar nomes. A primeira carga levou cerca de 23 s; com o modelo carregado, as chamadas finais levaram aproximadamente 0,73–1,99 s, sem medir captura ou espera da interface.
- A comparação com Qwen 8B não iniciou: o serviço retornou HTTP 500 porque o arquivo GGUF indicado no manifesto está ausente. Não foi feito download nem troca automática de provedor/modelo. O serviço existente foi iniciado no loopback, com cloud desabilitado; a avaliação bloqueou conexões externas.
- **152 testes passaram**, incluindo um teste de caixas cortadas, texto claro/escuro, orientação vertical, limites da imagem, preservação de fontes pequenas e da imagem original. As caixas traduzidas foram verificadas pelo cálculo de layout; o jogo ao vivo não foi retestado nesta rodada.

Para repetir o OCR de um dos prints, com o filtro atual:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.pixel_evaluation 'prints teste/Captura de tela 2026-10-09 224407.png' --models japan_game --scale 100 --confidence 83
```

## Abertura e retomada da área

### Fala reconhecida sem tradução — TranslateGemma local

- A transcrição `ちょっと みせてごらん` chegou ao Argos, mas a etapa japonês → inglês retornou vazia. Remover espaços também retornou vazio; inserir pontuação mudou o resultado para “Let's go.”, alterando o sentido. Não é um bloqueio de captura ou uma espera da interface. O índice oficial ainda oferece o pacote japonês → inglês 1.1: https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json.
- O usuário escolheu testar outro modelo offline e autorizou o download de cerca de 3,3 GB. O manifesto do TranslateGemma existia, mas seu blob principal estava ausente. `ollama pull translategemma:4b` repôs os pesos e verificou SHA-256. Serviço somente em 127.0.0.1, cloud desabilitado; nenhum texto/imagem enviado a um tradutor remoto.
- Teste local da transcrição: com espaços, “Por favor, mostre-me.” em 6,19 s incluindo carga; sem espaços, “Dê uma olhada, por favor.” em 1,01 s com modelo carregado. A segunda formulação muda a nuance/perspectiva da fala: a resposta não vazia não garante fidelidade da tradução.
- Smoke nativo de **uma frase desenhada na demonstração**, sem usar o PNG original do jogo: `windows_smoke --local --model translategemma:4b --ocr-language japan_game --ocr-scale 100 --confidence 83 --resource-mode balanced --interval-ms 300 --stable-ms 150 --phrase 'ちょっと みせてごらん'` passou. Captura MSS e OCR Meiki reais reconheceram `ちょっとみせてごらん`; Ollama respondeu em 986 ms e a sobreposição ficou visível, com pixels desenhados. Total registrado 1,27 s. Não valida a fonte pixelada da imagem anexada, que não está salva na pasta de prints.
- TranslateGemma ativado explicitamente nas configurações locais, origem japonesa, preservando área, OCR e demais ajustes. Glossário de menus/Medarot compartilhado com Ollama para evitar regressão nos nomes e chamadas desnecessárias. **151 testes passaram**. Argos agora interrompe a cadeia quando a primeira etapa retorna vazio e informa que o modelo offline falhou; não há fallback para API paga ou Google.

- Imports medidos em 288 ms, criação/apresentação do painel em 237 ms e seletor em 108 ms. Carga isolada do MeikiOCR em 1.007 ms. Esses números vêm de processos de teste; não medem uma primeira abertura após reiniciar o Windows.
- Atalhos da pasta e da área de trabalho atualizados para `pythonw -m gamelens`, dispensando PowerShell na abertura. Teste nativo: janela principal em **664 ms**, demo em **473 ms**. Cada teste fechou somente seus próprios processos.
- MeikiOCR prepara no mesmo worker depois que o painel aparece; nenhum frame é capturado antes de Start/seleção. Start reaproveita o worker/modelo. A última região fica no arquivo de configurações e é restaurada sem iniciar captura. Ollama, quando selecionado, inicia seu serviço em segundo plano; Argos/Google/OpenAI não o iniciam.
- **147 testes offline passaram**, incluindo pré-carga sem captura, worker único, persistência com coordenadas negativas, retomada sem execução automática, preservação da configuração e falha do helper Ollama. Os tempos medidos de abertura não incluem a primeira tradução Argos, que ainda carrega seus modelos quando usada.

## OCR de jogos e CPU — atualização

### Confirmação da seleção

- A primeira captura é entregue à prévia antes do carregamento/leitura OCR. A prévia é descartada se a sessão tiver sido pausada, parada ou a área alterada; o worker não captura durante a preparação sem Start.
- **148 testes offline passaram**, incluindo prévia durante carregamento e reconhecimento bloqueados, além do descarte de captura antiga após Stop.
- Teste nativo `windows_smoke --select --selection-only --ocr-language japan_game --ocr-scale 50 --resource-mode balanced`: **34,14 ms** entre soltar o arrasto e receber a prévia, antes do resultado OCR. O smoke completo com escala 100% também passou, com prévia em 34,13 ms e tradução OFF. Esses tempos não medem a primeira tradução.
- O smoke completo com escala 50% confirmou a prévia em 35,17 ms, mas expirou na fase 6: o menu de demonstração produziu um bloco quando o teste esperava pelo menos três. A entrega da seleção passou; a leitura desse menu a 50% permanece limitada. A escala local foi preservada porque os prints pixelados exigem ajustes diferentes.

### Nomes de Medarot no Argos

- Teste local com o texto correto: `メダロット` e `メダアルバム` falharam com `argos_response`; G virou “Medalot G.”, 2 virou “Medallot2” e 弐CORE perdeu “Core”. A falha existe na tradução mesmo com OCR correto.
- Glossário existente ampliado para os títulos Medarot 1–5/G/Navi/2 Core e rótulos desta coletânea. Conferência dos títulos: https://www.medarotsha.jp/classics_plus/. Teste local posterior retornou Medarot, Medarot G, Medarot Navi, Medarot 2, Medarot 2 Core, Tempo de jogo, Manual de instruções e Álbum de Medarots em 0,35 s para o processo inteiro, sem carregar os modelos Argos.
- **149 testes passaram**. O teste novo verifica todos os termos por ID e falha se tentar carregar o modelo.
- PNG fornecido em `prints teste/Captura de tela 2026-10-07 200651.png`, recorte inicial x=13, y=2, w=1906, h=1077: a 50%, G foi lido corretamente com 83,25% e descartado pelo filtro de 85%; Navi saiu com caractere errado. A 100%, G atingiu 85,84%, Navi 88,02%, Álbum 93,71%, todos corretos. Três leituras, incluindo alteração de um pixel do fundo: OCR em 354–400 ms.
- Durante o trabalho a área foi reselecionada para x=13, y=0, w=1906, h=1079. Com 100%, Navi caiu para 84,00%, ainda correto; G ficou em 91,20% e Álbum em 94,02%. O filtro local foi ajustado para 83% e a escala para 100%, preservando a nova área. Teste OCR → filtro → Argos nesse recorte confirmou os três nomes e suas traduções, em 347,86 ms de OCR, com rede bloqueada. A confiança menor também admite “SHLOCTGAME”, uma leitura errada do cabeçalho inglês; não resolve toda a tela.
- Os logotipos grandes não foram lidos corretamente pelo Meiki nas duas escalas. Paddle maior precisão também falhou nos títulos desenhados; primeira leitura do recorte esquerdo levou 6,67 s. Não foi colocado como fallback, pois não resolveu a leitura e aumentaria o custo de CPU. O ajuste de escala resolve os títulos em texto normal, sem prometer leitura dos logotipos.

Integrado MeikiOCR 0.3.5, ONNX Runtime 1.30.0, somente CPU, duas threads no modo Equilibrado, uma thread entre operações e espera ativa desabilitada. Modelos baixados para `.models/meiki`; inferência e testes de prints bloquearam conexões de rede. Nenhuma imagem foi enviada. A instalação separada `--no-deps` evita conflito entre variantes de OpenCV.

- Print amarelo inteiro, escala 50%: `またメダロットはかせにあいにきたのかい?`, confiança 86,3%, 105–123 ms. Paddle server na mesma fala recortada: aproximadamente 1,23 s, nome incorreto, confiança 72,6%. As imagens/recortes diferem; estes números não são uma comparação controlada de latência total.
- Print verde inteiro, escala 100%: `ここがデンスケランドかあ`, confiança 90,7%, 118–132 ms. Rótulos periféricos START/SELECT ainda foram lidos incorretamente e rejeitados pelo filtro 85%.
- Escala importa: 50% na fala ampliada corrigiu caracteres; 100% foi melhor no print verde. Alguns outros recortes continuaram errando; não há garantia de leitura exata em qualquer jogo. O novo print do menu Puyo enviado no chat não estava disponível como arquivo local e não foi testado automaticamente.
- Paddle foi separado em detecção e reconhecimento usando os módulos existentes. Cache limitado a 128 hashes de recortes exatos, sem guardar imagens nesse cache. Fundo alterado fora das caixas não repete reconhecimento; texto novo continua detectado. No recorte amarelo, 1.232 ms na primeira leitura e 43–48 ms nas repetições, incluindo mudança de um pixel fora do texto. Nenhuma correção por dicionário dos nomes foi adicionada.
- **144 testes offline passaram**, incluindo escala, coordenadas negativas, filtros, limites de threads CPU, cache, texto novo e invalidação de trabalho após ajuste. Os smokes nativos com MSS/Paddle/Argos/overlay e MSS/Meiki/Argos/overlay reais passaram. No smoke Meiki, OCR com texto levou 74–124 ms; imagens idênticas tiveram zero nova inferência. Troca/remoção, letra por letra, menus, cache e Pause/Start/Stop foram exercitados. A primeira tradução Argos levou 3,29 s por carregar os modelos; demais pedidos, até 95 ms.

Configuração local: MeikiOCR, escala 50%, Equilibrado, confiança 85%; Argos mantido. O modelo possui limites de 48 caracteres por linha e 64 caixas. Não foi medido impacto no FPS do jogo real.

## Prints pixelados — comparação anterior com Paddle

Testados dois prints locais fornecidos pelo usuário: texto branco sobre fundo verde e texto marrom sobre fundo amarelo. Esses arquivos não são publicados no repositório. O Argos permaneceu selecionado; nenhuma imagem foi enviada a serviços de OCR.

- PP-OCRv3 japonês leve: falhou nos dois prints, mesmo recortados. No recorte amarelo, confiança de aproximadamente 17% e caracteres incorretos.
- PP-OCRv5 server: cerca de 0,8–1,1 s nos recortes e 2,6–3,1 s nas imagens inteiras na primeira comparação (CPU, duas threads). Reconheceu boa parte das falas, mas confundiu caracteres dos nomes; não é aprovação de exatidão.
- PP-OCRv5 mobile: recortes em aproximadamente 0,12–0,22 s, mas com erros; não foi integrado como solução.
- Cinza, limiarização, inversão, redimensionamento, suavização, mediana, margens maiores e segmentação manual de palavras não produziram leitura correta consistente. Esses tratamentos experimentais não foram aplicados ao OCR do aplicativo.
- Aumentar o limiar de detecção eliminou algumas caixas falsas, mas também suprimiu a fala em ajustes maiores. Não foi aplicado globalmente.

Configuração local conservadora: `japan_quality`, confiança 85%, Argos mantido. A fala amarela é rejeitada nesse filtro; uma leitura incorreta com confiança alta ainda pode passar. Não se declara resolvido o pedido de leitura pixelada rápida e sem erros. A interface agora orienta conferir o recorte antes de reduzir o filtro. Reiniciar o aplicativo carrega a configuração local.

Reprodução: `python -m tests.mvp.pixel_evaluation imagem.png --rect X Y LARGURA ALTURA`. O roteiro bloqueia conexões durante o teste e mostra saídas reais, inclusive as rejeitadas. Requer modelos instalados previamente; os tempos não incluem tradução, captura ou carregamento dos modelos.

Esta documentação se refere à entrada `python -m gamelens`: uma região com captura + OCR multilíngue e tradução sobre o original. Nesta máquina está selecionado Argos offline; os demais provedores permanecem opcionais. A documentação antiga foi preservada em `docs/previous-version/`. As etapas abaixo preservam o histórico.

## Argos offline — instalação e teste atual

- Instalados Argos 1.11.0, CTranslate2 4.8.2 e suas dependências. `pip check` passou. O servidor inicial recusou o download; os pacotes oficiais `ja_en` 1.1 e `en_pb` 1.9 foram baixados do espelho público `data.argosopentech.com/argospm/v1/`, com MiniSBD japonês/inglês do repositório oficial. Modelos, divisores de frases e arquivos de instalação ocupam 402.107.342 bytes em `.models/argos` (dependências Python à parte).
- Tradução CPU/int8, duas threads, carregamento reaproveitado e publicações individuais pelo worker existente. Sem fallback remoto, downloads implícitos na tradução ou inclusão de frases nos logs internos do Argos. Os pacotes ausentes geram instrução de instalação; cancelamento é conferido entre os dois estágios e depois da inferência. Uma inferência nativa iniciada ainda pode terminar internamente.
- Glossário exato para Salvar/Carregar/Sair e para a confusão OCR observada `ロ一ド`. O modelo sozinho havia retornado `# #` para `セーブ`; o glossário corrige esses termos, sem alegar que o modelo os traduziu. Respostas compostas apenas por símbolos são recusadas. O glossário participa da chave de cache.
- **165 testes passaram**. A instalação trouxe um pacote `tests` de dependência que colidia com os imports locais; `tests/__init__.py` resolveu a colisão. Cobertura nova: configuração/UI específica do Argos, pipeline dos dois estágios, reaproveitamento dos modelos/cache, falta de modelos, cancelamento e rejeição de saída ilegível. Nenhuma chamada paga foi feita.
- **Teste real isolado, com conexões bloqueadas por audit hook:** primeira frase 3.086 ms; frases seguintes 60–68 ms; menus de glossário 0,01–0,03 ms. Relatório: `logs/argos-evaluation.jsonl`. Esses tempos excluem captura e OCR.
- **Teste nativo real passou (exit 0):** `python -m tests.mvp.windows_smoke --argos --resource-mode balanced --interval-ms 300 --stable-ms 150 --monitor 2 --preview logs/argos-smoke.png`. Captura MSS, PaddleOCR, Argos, troca/remoção/menus, cache, Pause/Start/Stop e overlay com pixels visíveis, com conexões de rede bloqueadas no processo. Prévia da interface e do overlay inspecionada. Na execução final: OCR 47–265 ms nos trechos destacados; primeira tradução 1.244 ms (carregamento parcialmente compartilhado com imports OCR); demais traduções de modelo 26–93 ms. Totais registrados de cerca de 287–492 ms após aquecimento, e até 1.971 ms para o último item da primeira tela. O total medido começa no frame lido; não inclui a espera até capturar uma mudança que ocorreu entre frames.
- **Qualidade limitada:** “Esta espada é muito forte.” saiu correta, mas “Você usa drogas de recuperação?” ficou inadequada para uma poção. No OCR real, a saudação ficou “Olá! Bem-vindo ao Village.”. O teste confirma funcionamento e tempos, não qualidade linguística geral. Sem ajustes automáticos para esconder esses erros.
- Configuração do usuário salva como `argos`, mantendo intervalo 300 ms, estabilização 150 ms, confiança 65% e modo Equilibrado. Argos aqui traduz somente japonês para pt-BR, via inglês. O diagnóstico não exibe detalhes de serviços que não estão selecionados.

## Tradução pela internet — configuração final

**Diagnóstico específico do Google:** o painel deixou de exibir LLM, Ollama, OpenAI, modelo, tokens e custo pago quando Google está selecionado. Mostra estado atual, texto/resposta do teste, duração e pedidos Google; resultados de outro serviço não aparecem como teste Google. Falhas do teste atual também atualizam o aviso geral. Os **163 testes passaram**, com verificação dos textos visíveis antes do teste, após sucesso, após HTTP 302 e com resultado anterior de outro provedor. Apenas transportes controlados foram usados.

**Revisão do estado bloqueado:** a abertura posterior do aplicativo também recebeu HTTP 302 nos dois primeiros pedidos. O timer interrompia toda a tradução, inclusive consultas ao cache, e a sobreposição mostrava “aguardando” indefinidamente. Agora o bloqueio impede novos envios, mas mantém o cache utilizável; a interface informa o motivo mesmo quando a resposta de erro pertence a um texto que já saiu da tela. O botão de teste respeita o bloqueio. Um teste controlado verifica a caixa em português, ausência de novos pedidos e de atualizações repetidas em repouso. **163 testes passaram** na execução final; a primeira execução teve uma falha intermitente no teste preexistente de responsividade Qt (4 ticks em vez dos 5 esperados em 80 ms), que passou na repetição sem alteração. Nenhum pedido real ao Google foi feito nesta revisão. A janela aberta precisa ser reiniciada para carregar este código; reiniciar não resolve o bloqueio do serviço e o cache é somente em memória.

**Revisão de latência posterior:** os logs do jogo mostraram itens com tempo total de até 8,6 s, apesar de pedidos individuais bem menores. Foram implementados dois pedidos Google simultâneos, com publicação individual, deduplicação entre pedidos em voo, cancelamento de ambos e preservação do limitador global do provedor (250 ms entre inícios). Ollama/OpenAI continuam com um lote ativo. Intervalo salvo: 300 ms; estabilização: 150 ms; Equilibrado conserva descanso proporcional com piso de 250 ms.

**162 testes passaram** após essa revisão. Os testes controlados confirmaram que o segundo/terceiro item termina enquanto o primeiro continua lento, que uma cópia não gera envio duplicado, que o limitador é respeitado, que Pause cancela ambos os pedidos e que respostas antigas não entram na tela. O teste nativo posterior **não passou**: o Google retornou HTTP 302. Uma sondagem com somente a palavra de teste `hello` confirmou redirecionamento para `www.google.com/sorry/`, indicando bloqueio de tráfego automático. O redirecionamento não foi seguido; não houve tentativa de contornar o bloqueio. O provedor agora interrompe também em HTTP 3xx e preserva esse bloqueio mesmo que outro pedido simultâneo conclua ou falhe. **Não há medição real de ganho desta revisão enquanto o serviço está bloqueado.** Os tempos e a aprovação nativa abaixo pertencem à versão anterior, com pedidos em série.

Após autorização explícita do envio dos textos OCR a `translate.googleapis.com`, foi implementado Google Tradutor web com HTTPS/POST pela biblioteca padrão, sem nova dependência ou chave. Somente os textos são enviados. Os resultados continuam passando pelo contrato por ID, cancelamento, descarte de revisões antigas, cache e desenho no overlay. O serviço web é experimental e não constitui a API oficial contratada; pode mudar ou bloquear acesso.

`mvp-settings.json` foi salvo com `translation_backend: google`, preservando OCR japonês leve, confiança 65%, modo Equilibrado e demais opções. `start.ps1` não inicia Ollama ao selecionar Google ou OpenAI. Configurações antigas sem provedor explícito mantêm a escolha local anterior. Não houve chamada OpenAI, leitura de chave ou cobrança configurada nesta implementação.

**Regressão:** 157 testes passaram. A cobertura nova valida payload somente textual, segmentos da resposta, cache sem contexto não enviado, persistência/UI, ausência de chave/Ollama/fallback, cancelamento, conexão, timeout, JSON inválido, tamanho excessivo, HTTP 403/429 e bloqueio de reenvio automático. Após os últimos ajustes de rótulos, os 12 testes Google passaram novamente.

**Real:** `python -m tests.mvp.windows_smoke --google --resource-mode balanced --monitor 2 --preview logs/google-smoke.png` passou. Captura MSS, OCR Paddle, envio das frases de demonstração ao Google, sobreposição com pixels desenhados, cache, troca/remoção, animação, menus, coordenadas negativas e Pause/Start/Stop foram exercitados. Prévia do próprio overlay inspecionada: saudação, salvar, carregar e pergunta de saída em português.

Nesta execução, OCR com texto ficou entre **79 e 273 ms**; sete pedidos Google levaram **147–1.707 ms** cada, incluindo a espera do limitador quando aplicável. Repetições usaram cache sem novo envio. São medições da janela de teste de 954 × 190 pixels, não garantia para qualquer jogo/rede. O modelo leve pode perder precisão em fontes pequenas ou pixeladas.

A janela antiga ainda precisa ser fechada/reaberta pelo usuário: o controle de janelas disponível na sessão falhou com `Computer Use native pipe is unavailable`. Não foi encerrado à força o aplicativo do usuário. Os resultados Ollama abaixo são da etapa de diagnóstico anterior à escolha de Google Tradutor.

## OCR leve e itens na sobreposição — revisão atual

- Japonês padrão passou do reconhecedor server para `japan_PP-OCRv3_mobile_rec`, com detector v3 mobile. O server permanece selecionável como `japan_quality`. O detector limita o maior lado a 960 pixels; recortes de reconhecimento preservam os pixels originais. Nenhuma dependência nem modelo novo foi baixado. A sondagem de conectividade do PaddleX foi desativada, sem alterar validação TLS ou o antivírus.
- Captura da região selecionada, comparação exata de pixels e reutilização do modelo já existiam e foram preservadas. Nas imagens idênticas, o teste confirmou que não houve nova inferência.
- Correções: caixas junto às bordas podem se reposicionar/expandir dentro da seleção; filtro que remove todos os textos agora tem aviso visível; controles isolados no fim de uma tradução Qwen são removidos sem aceitar resposta vazia ou raciocínio; menus não herdam mais o tipo/contexto de um diálogo que ocupava a mesma posição. Contexto de diálogos explicitamente marcados e cache de cada provedor continuam cobertos pela regressão.
- `python -m pytest -q tests`: **145 testes passaram**, incluindo as regressões de borda, resposta local e transição diálogo/menu. O primeiro teste nativo revelou a herança indevida de contexto, corrigida antes da entrega.
- `python -m tests.mvp.windows_smoke --local --resource-mode balanced --preview logs/ocr-light-smoke.png`: execução real com MSS, PaddleOCR, Qwen3 e Qt; passou por troca/remoção, animação, menus simultâneos, cache, pausa/retomada/parada e overlay visível sem overflow. A imagem do próprio overlay foi inspecionada: saudação, Salvar, Carregar e pergunta de encerramento aparecem em português.
- Uma execução no modo Equilibrado registrou OCR com texto entre **83 e 2.785 ms**, em uma região de teste de **954 × 190 pixels**. Os logs anteriores tinham leituras de 29–56 segundos, mas eram outras imagens/cargas: **não é uma comparação controlada nem garantia de desempenho no jogo**. A tradução local ainda levou aproximadamente 2,4–11,3 segundos por pedido nessa execução. Não foi usada API paga. O OCR não usa LLM; a tradução permanece no Ollama.

A repetição final com `--monitor 2` também passou, incluindo coordenadas negativas: **74–254 ms de OCR com texto**, **1,1–4,8 s por tradução local**, e imagens idênticas sem inferência. Uma repetição intermediária no monitor principal foi interrompida após a captura deixar de permanecer estática; não foi usada como evidência de aprovação. O relatório de testes unitários e a aprovação no segundo monitor correspondem ao código final.

O modelo leve pode perder precisão em fontes pequenas/pixeladas. A validação foi feita na janela de teste do projeto, não no jogo do usuário. Reiniciar o app é necessário para carregar o código atualizado; a tentativa de reinício automático não foi possível porque o controle de janelas retornou `Computer Use native pipe is unavailable`. Os resultados das etapas abaixo descrevem versões anteriores.

## Ajuste de responsividade e avaliação de qualidade

**Reaproveitamento sem espera na fila:** o cache local agora ignora o histórico que o Ollama não recebe; repetir uma fala após outro diálogo reutiliza sua tradução. O agendador consulta todos os textos estabilizados antes de limitar pedidos novos, agrupa duplicatas no mesmo pedido e preserva a espera máxima dos textos adiados. OpenAI mantém o histórico na chave e o limite de 16 textos distintos por lote; Ollama mantém um por vez. **142 testes passaram** em `python -m pytest -q tests` (3,55 s), incluindo cache depois do limite da fila, duplicatas e diálogo repetido nos dois provedores. Verificação com provedores controlados; sem nova medição de FPS, latência real ou qualidade linguística. Reinicie o aplicativo para carregar a alteração.

**Entrega local por trecho:** os logs do uso posterior ao modo Equilibrado mostraram um lote de três textos levando 6.136 ms para liberar respostas, embora o primeiro pedido tivesse terminado em 2.435 ms. O agendador agora envia um texto por vez ao Ollama e publica seu resultado antes de iniciar o seguinte, reavaliando os textos presentes. Não aumenta concorrência ou limites de hardware. **136 testes passaram** em 3,40 s, incluindo primeiro resultado disponível antes do segundo, falha do segundo preservando o primeiro e terceiro texto removido nunca enviado. Esses testes controlam o provedor; não medem nova latência real nem certificam qualidade linguística. As imagens de diagnóstico existentes foram inspecionadas: uma é do demo, outra está preta; nenhuma reproduz o jogo do usuário.

**Controle de recursos adicionado após relato de impacto no vídeo:** modo Equilibrado salvo a pedido do usuário, com OCR/LLM em duas threads cada, oito camadas de tradução na GPU e descanso do OCR de pelo menos 750 ms ou metade da última inferência. A alternativa Priorizar vídeo usa tradução na CPU e descanso de pelo menos uma inferência inteira; Máxima rapidez preserva os parâmetros anteriores. Sem mudança de modelo, prompt, provedor ou dependências. O cache é preservado; trabalhos antigos são invalidados na troca de modo. **134 testes passaram** em 3,18 s, incluindo parâmetros efetivamente encaminhados aos dois motores, espera proporcional, persistência, restauração e invalidação.

**Teste local real do modo Equilibrado:** Qwen3 recebeu `Save game` e respondeu `Salvar jogo` em **6,13 s**, incluindo a troca de configuração/carregamento. `/api/ps` informou **1.624.359.566 bytes em VRAM** e tamanho residente estimado total de **5.961.395.730 bytes**. Não houve teste comparativo de FPS, OBS ou consumo percentual; não se afirma ausência de gargalo nem limite rígido de memória. O aplicativo já aberto precisa reiniciar para carregar a configuração salva. Nenhum outro aplicativo foi encerrado e nenhuma inferência OCR real extra foi iniciada para esta verificação.

O cache agora atende frases estabilizadas enquanto outro pedido ocupa o worker. Textos sem cache preservam sua espera máxima e são enviados quando o worker termina. O timer de 50 ms deixou de emitir atualizações quando nada mudou. **130 testes passaram** em `python -m pytest -q tests` (3,08 s); a regressão adicionada verifica cache durante pedido pendente, retomada dos textos novos e zero notificações nos 20 ticks sem mudanças. `git diff --check` passou. Isso reduz espera de cache e trabalho da interface; não acelera a inferência do modelo.

Um lote recente do log existente registrava OCR de **20.482 ms** e tradução de **2.738 ms**. Em ensaio separado, uma imagem sintética japonesa de 1000×240, renderizada com Qt nativo/Yu Gothic e reconhecida pelo mesmo PP-OCRv5_server_rec, levou **3.322–3.762 ms** nas três leituras seguintes à primeira, com os parâmetros atuais. Reduzir threads ou lote não trouxe ganho consistente: 4 threads/lote 6 levou 5.315–9.695 ms, 10 threads/lote 1 levou 2.711–4.306 ms e 1 thread/lote 1 levou 2.655–6.399 ms. Outros processos permaneceram ativos; estes intervalos não são um benchmark isolado nem uma previsão para jogos. Os quatro textos foram reconhecidos, mas as reticências viraram uma detecção espúria de baixa confiança. Uma primeira tentativa com Qt offscreen não renderizou japonês corretamente e foi descartada.

Também foram comparados dois prompts alternativos com Qwen3 real, em nove entradas japonesas existentes (seis frases/menus e três casos das fotos). Prompts menores não melhoraram a qualidade de maneira consistente: um trocou “Carregar” por “Carregando”; outro produziu “Medalots” para o nome. O erro de moeda “cem golde” virou “cem ouro”, ainda pouco natural. **Prompts, modelo e parâmetros OCR foram preservados**, sem afirmar ganho linguístico. Nenhuma chamada OpenAI, download de modelo ou captura nova do desktop ocorreu nessa avaliação. Reiniciar o aplicativo carrega a correção de responsividade.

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

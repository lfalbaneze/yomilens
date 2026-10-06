# YomiLens — OCR japonês para jogos

YomiLens combina a ideia de leitura (*yomi*) com uma lente sobre o texto do jogo.

Esta etapa prova **captura de uma única região → PaddleOCR japonês local → texto, caixas e confiança**. Há configurações básicas pela interface. Não há tradução, chamadas OpenAI, modo de monitor inteiro, múltiplas áreas, perfis ou instalador na aplicação atual.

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

O ambiente `.venv` e os modelos já foram preparados nesta máquina. Para executar aqui, basta o último comando. Alternativa sem script: `.\.venv\Scripts\python.exe -m gamelens`. Não é necessário ativar o ambiente virtual nem definir chave de API.

Abra a janela japonesa de teste em outro PowerShell:

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

Alternativa: `.\.venv\Scripts\python.exe -m gamelens.mvp_demo`.

## Usar

1. Na janela japonesa, há três frases alternáveis e opções de menu. **Próxima frase** muda o texto; **Mostrar / ocultar texto** testa remoção de resultados. O fundo fica estático.
2. No MVP, clique **Selecionar área**. O painel se esconde e permite arrastar um único retângulo sobre qualquer monitor, inclusive com origem negativa. Soltar o mouse confirma e inicia o acompanhamento. **Esc** cancela. Uma nova seleção substitui a anterior.
3. A prévia mostra somente a região capturada, com caixas verdes numeradas. A tabela mostra texto japonês, confiança e coordenadas **no recorte** e **no desktop**, em pixels físicos. O número da linha corresponde ao da caixa.
4. **Pause** suspende futuras capturas e atualizações, preservando área e resultados. **Start** retoma; se os pixels forem os mesmos, reaproveita o OCR anterior. **Stop** suspende o trabalho e limpa os resultados; a área é preservada para um novo Start, que inicia uma leitura nova.

Não há caixas desenhadas sobre o jogo nesta etapa: elas ficam na prévia para inspecionar a conversão de coordenadas. A aplicação começa parada e não captura antes de você selecionar/iniciar.

## Configuração fácil

Clique **Configurações**, ao lado de Start/Pause/Stop:

- **Intervalo entre leituras:** 100–5000 ms. Menor atualiza mais rápido; maior economiza CPU. Padrão: 250 ms, somado ao tempo do OCR.
- **Confiança mínima para exibir:** 0–100%. Padrão: 0%, para mostrar todos os resultados no diagnóstico. Valores maiores escondem caixas e texto de baixa confiança.

**Salvar** aplica os ajustes e os guarda em `mvp-settings.json`, na pasta do aplicativo. São carregados automaticamente na próxima abertura; não é preciso editar arquivos. **Cancelar** preserva os ajustes anteriores. **Restaurar padrão** preenche os valores iniciais; confirme em Salvar.

Ao abrir esse diálogo, o acompanhamento é pausado e depois retoma se estava ativo. Alterar a confiança refiltra o resultado já reconhecido, sem chamar OCR de novo. Uma configuração inválida é sinalizada e usa os padrões; o arquivo só é substituído quando você salva.

## Imagens iguais e responsividade

Um único worker de Python faz captura e OCR fora da thread Qt. Não há fila de frames: depois de terminar o trabalho atual, captura o conteúdo mais recente. O modelo é carregado uma vez por worker e reutilizado durante Pause/Start/Stop. Sinais Qt entregam resultados; desenho e tabela ficam na thread da interface.

A captura ocorre em um ciclo com espera configurável (250 ms por padrão) depois do trabalho. O tempo efetivo depende do OCR e da área. Cada imagem é comparada pixel a pixel com a última reconhecida. **Pixels idênticos não chamam PaddleOCR novamente.** Se a imagem mudar, executa OCR; se texto, caixas e confiança permanecerem iguais, não recria a tabela. A prévia acompanha a imagem atual.

Uma animação de fundo altera a imagem e pode exigir uma nova leitura mesmo com texto igual: este MVP não implementa segmentação de movimento ou heurísticas para ignorar fundos. Sem OCR, não é possível garantir que uma mudança de pixels não introduziu texto novo. Para demonstrar a economia, selecione somente a área estática da janela de teste, deixando os botões de fora.

Pause/Stop/nova seleção invalidam entregas antigas. Um OCR nativo já iniciado pode terminar internamente; seu resultado não atualiza uma sessão pausada ou substituída. Fechar a janela encerra a captura e sinaliza o worker sem bloquear o Qt esperando uma operação nativa.

## Logs

Tempos de captura e OCR aparecem no painel e no terminal. O arquivo **`logs/ocr.log`** recebe linhas como:

```text
capture_ms=8.31 ocr_ms=281.17 ocr_skipped=0
capture_ms=17.98 ocr_ms=0.00 ocr_skipped=1
```

`ocr_skipped=1` indica imagem igual: `ocr_ms=0` significa que não foi feita outra inferência. Há contadores de capturas, chamadas OCR e imagens ignoradas. O log tem rotação simples de 1 MB com um arquivo anterior. Não registra texto reconhecido, imagens ou credenciais. Screenshots não são salvos pelo aplicativo.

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

O modelo japonês é selecionado explicitamente com `lang='japan'` e `ocr_version='PP-OCRv3'`, usando detecção **PP-OCRv3_mobile_det** e reconhecimento **japan_PP-OCRv3_mobile_rec**, conforme a [documentação oficial PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html). Os resultados fornecem `rec_texts`, `rec_scores` e `rec_boxes`. O painel mostra todas as caixas textuais retornadas, inclusive confiança baixa, para diagnóstico; confiança não é garantia de correção.

`python -m gamelens.models` baixa/carrega os modelos sem capturar a tela. Eles ficam em `.models/official_models`; o Paddle também pode criar cache auxiliar em `%USERPROFILE%\.cache\paddle`. Depois do download, o OCR não precisa enviar a imagem para servidor.

## Organização

- `gamelens/mvp.py`: sessão, worker e comparação de imagens.
- `gamelens/mvp_ui.py`: seletor de uma área, prévia, tabela, controles e logs.
- `gamelens/mvp_demo.py`: janela japonesa de teste.
- `gamelens/ocr.py`, `core.py`, `win32.py`: reutilização dos helpers existentes de OCR, retângulos e coordenadas Windows.
- `gamelens/__main__.py` e `start.ps1`: entrada do MVP.
- `tests/mvp/`: testes desta etapa. `pytest.ini` limita a suíte padrão ao MVP.

Os módulos da etapa anterior foram preservados, mas não são importados pela entrada atual. Não há dependência de chave OpenAI nem caminho de tradução no MVP. A documentação anterior está preservada em `docs/previous-version/` e não descreve o funcionamento desta etapa.

## Testes e diagnóstico

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --monitor 2
```

Os testes unitários usam captura/OCR simulados explicitamente só nos testes. O smoke usa **MSS, PaddleOCR, janela japonesa e interface reais**, sem API: verifica pixels iguais, troca/remoção de texto, coordenadas, confiança e Pause/Start/Stop. `--monitor 2` requer um segundo monitor.

Para exercitar também o seletor nativo por eventos Qt:

```powershell
.\.venv\Scripts\python.exe -m tests.mvp.windows_smoke --monitor 2 --select
```

Esse teste move o cursor brevemente sobre a janela de teste e restaura sua posição. Não mova as janelas nem o mouse enquanto ele executa. Não confunda o arrasto programático com uma certificação de todas as combinações de DPI/monitores.

Roteiro manual: abra as duas janelas; selecione só as frases; confira caixas e coordenadas; espere e veja o contador OCR ficar estável; mude a frase; oculte os textos; use Pause/Start/Stop; cancele uma seleção com Esc; selecione uma área no segundo monitor. Se mudar a resolução/posição dos monitores, pare e selecione novamente.

Se houver `ScreenShotError`/`BitBlt`, confira se o desktop está desbloqueado e se o processo está em uma sessão interativa. O sandbox do agente bloqueou GDI; os testes passaram fora dele. Isso não significa que o app precise executar como administrador. Jogos protegidos e fullscreen exclusivo podem bloquear captura; use inicialmente janela ou janela sem bordas.

O painel tenta se excluir da captura com `WDA_EXCLUDEFROMCAPTURE`. Se o Windows recusar, informa para mover o painel para fora da região; não há validação avançada dessa exclusão no MVP. A ferramenta de seleção nunca entra no OCR, pois a captura fica pausada enquanto ela está aberta.

Se o OCR/modelo falhar, execute `.\.venv\Scripts\python.exe -m gamelens.models` para ver o erro completo de instalação/download no terminal. O aviso `No ccache found` não impede o OCR CPU. Fontes pequenas, baixo contraste e texto vertical podem ter baixa precisão. Não existe correção por IA nesta etapa.

Resultados executados e limites reais: [VALIDATION.md](VALIDATION.md).

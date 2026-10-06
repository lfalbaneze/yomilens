# GameLens Translator

Aplicativo desktop externo para Windows: captura contínua do monitor, OCR japonês local com coordenadas, tradução pela API oficial OpenAI e sobreposição de português brasileiro no lugar do original. Não modifica o jogo, não injeta código nem lê sua memória. Começa pausado.

## Instalar e executar

Windows 10 versão 2004 ou posterior / Windows 11, Python **3.12 x64**, desktop interativo. CPU é suficiente; CUDA não é necessária. Abra PowerShell nesta pasta:

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m gamelens.models
$env:OPENAI_API_KEY = 'sua-chave'
$env:GAMELENS_MODEL = 'gpt-4.1-mini'
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

O ambiente virtual já foi criado durante a implementação. Para usá-lo, basta definir a chave e executar `start.ps1`. Também pode iniciar diretamente com `.\.venv\Scripts\python.exe -m gamelens`; não precisa ativar o ambiente nem alterar permanentemente a política do PowerShell.

`GAMELENS_MODEL` define o modelo inicial; o campo da interface permite substituí-lo. Escolha um modelo disponível na sua conta que aceite Responses e Structured Outputs. O custo e a latência dependem dele; configure também o limite de gastos na conta do provedor. Não há tradução fictícia em produção. Sem chave, captura, OCR, regiões e diagnóstico continuam disponíveis; nenhuma tradução é desenhada.

O arquivo `.env.example` é documentação: arquivos `.env` **não são carregados automaticamente**. A chave é lida da variável de ambiente, nunca de perfis, logs ou código. Não há armazenamento de credenciais pela interface.

`requirements.in` registra as dependências diretas. `requirements.txt` fixa todo o ambiente resolvido e instalado em Windows/Python 3.12, incluindo PaddleX e OpenCV trazidos pelo PaddleOCR. Não instale simultaneamente outra variante de OpenCV. `pip check` passou neste ambiente. Outras versões de Python não foram validadas.

## Modelos OCR

`python -m gamelens.models` baixa e carrega os modelos oficiais **PP-OCRv3_mobile_det** e **japan_PP-OCRv3_mobile_rec**. A mesma inicialização ocorre no primeiro acompanhamento, em uma thread de trabalho. Modelos ficam em `.models/official_models`, ignorados pelo Git. Paddle pode criar diretórios auxiliares em `%USERPROFILE%\.cache\paddle`; isso não contém screenshots deste aplicativo.

A escolha explícita de PP-OCRv3 evita mudança implícita de modelo ao atualizar a biblioteca. O reconhecimento japonês e as caixas de localização são documentados pelo [PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html) e pelo [modelo japonês oficial](https://huggingface.co/PaddlePaddle/japan_PP-OCRv3_mobile_rec). O aplicativo usa PaddleOCR 3.4.0 e PaddlePaddle CPU 3.2.2, não a API antiga `ocr()` da série 2.

Na primeira execução é necessária internet para os modelos. Se uma fonte estiver lenta, o mesmo modelo oficial pode ser obtido pelo espelho Hugging Face:

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('PaddlePaddle/PP-OCRv3_mobile_det', local_dir='.models/official_models/PP-OCRv3_mobile_det'); snapshot_download('PaddlePaddle/japan_PP-OCRv3_mobile_rec', local_dir='.models/official_models/japan_PP-OCRv3_mobile_rec')"
```

Depois de baixar os dois modelos, pode dispensar a consulta de conectividade das fontes:

```powershell
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = 'True'
```

## Uso dos dois modos

1. Escolha o monitor. No modo **Tela inteira**, todos os blocos detectados recebem traduções próprias nas respectivas posições, incluindo menus e itens. Qualquer texto visível no monitor pode ser processado; o aplicativo não consegue distinguir informação privada de texto do jogo.
2. Opcionalmente associe o título exato da janela do jogo. Use **Atualizar janelas** para encontrá-la. Ao perder foco ou minimizar, o acompanhamento e novos envios param, o overlay é limpo e respostas antigas são invalidadas. Em branco, o monitor é acompanhado mesmo durante Alt+Tab.
3. Para **Áreas selecionadas**, abra Regiões → **Desenhar / mover / redimensionar**. Arraste no fundo para criar áreas; arraste seu interior para mover; arraste o canto inferior direito para redimensionar. Pode criar até 32 áreas, incluindo três ou mais simultaneamente. **Enter** confirma. **Esc** cancela o arrasto atual; fora de um arrasto cancela toda a edição. **Delete** exclui a área selecionada.
4. A tabela permite editar nome, coordenadas físicas, largura/altura, ativação e tipo **Diálogo**. Essa marca agrupa linhas horizontais da mesma fala e habilita contexto curto. Não marque regiões de menus como diálogo: itens permanecem separados. Recortes sobrepostos são deduplicados espacialmente; textos iguais em locais diferentes permanecem.
5. Clique **Iniciar**. Primeiro será validada a exclusão da captura no monitor escolhido. O teste mostra brevemente um pequeno padrão colorido local coberto por um overlay magenta; só começa o acompanhamento se a captura recuperar o padrão original.
6. Alterar modo, monitor, modelo ou janela associada pausa e invalida a sessão. Use **Iniciar** ou **Aplicar ajustes** para retomar com a configuração atual. A troca de modo não exige reiniciar o processo. Edição de regiões também pausa; confirme e inicie novamente.

Atalhos globais padrão: **Ctrl+Alt+F8** iniciar/pausar; **Ctrl+Alt+F9** editar regiões; **Ctrl+Alt+F10** mostrar/ocultar. Podem ser alterados na aba Desempenho e atalhos, com modificadores Ctrl/Alt/Shift/Win e letra, número ou F1–F24. **Aplicar ajustes** registra os atalhos e informa conflitos; um conjunto inválido não fica parcialmente registrado.

## Aparência e posicionamento

O overlay é transparente fora de blocos traduzidos; cada bloco tem fundo opaco por padrão. Cor, opacidade, fonte, tamanho mínimo/desejado, margem e contorno são ajustáveis. O português quebra linhas e reduz a fonte até o mínimo. Depois tenta expansão limitada a até duas vezes a largura, dentro do monitor e sem invadir outros blocos.

Quando não há espaço legível, o bloco não é cortado nem resumido: a interface informa a quantidade de traduções sem espaço. Ajuste fonte/margens ou o espaço no jogo. Aumentar a região melhora o recorte OCR, mas **não aumenta automaticamente a caixa detectada de cada texto**. Pode ser necessário usar uma fonte menor ou uma resolução maior. Essa política evita caixas em colisão, mas pode deixar um original sem tradução visível em layouts muito densos.

As regiões e caixas OCR usam pixels físicos do desktop. Recortes preservam o deslocamento do monitor; o overlay converte pixels pelo `devicePixelRatioF()` da própria janela. Win32 posiciona a janela no monitor físico, inclusive em coordenadas negativas, com DPI Per Monitor V2 configurado antes do Qt. Não há fator fixo de 1,25 ou 1,5 no código.

Perfis JSON incluem monitor/resolução, regiões, idiomas implementados, modelo, glossário, aparência, frequências, limites e atalhos. Não incluem chave, screenshots ou histórico. Ao carregar em outra configuração de tela, há aviso e as regiões ficam desativadas. Reposicione, confirme e ative antes de iniciar; coordenadas de áreas ativas fora do monitor são recusadas. Não há associação automática por executável: é usado o título público da janela.

## Continuidade, contexto e limites

Captura, OCR e tradução têm threads separadas. Há somente um frame aguardando OCR e um lote aguardando tradução, com prioridade ao conteúdo recente. O Qt recebe os resultados por sinais; desenha na thread da interface. Captura/OCR/tradução têm intervalos separados e tempos medidos na interface.

Frames idênticos reaproveitam a observação OCR, com uma releitura periódica. Animações podem exigir OCR novamente, mas blocos cujo texto não mudou não geram novas traduções. Estabilização curta e espera máxima tratam falas letra por letra. Caixa, sessão e revisão identificam cada resposta; frames iguais não invalidam traduções lentas. Mudança de texto limpa sua tradução anterior; desaparecimento expira após observações OCR sem o bloco. OCR muito lento aumenta o tempo para reconhecer desaparecimentos, mas não apaga texto estável entre leituras.

Cache limitado em memória considera texto, idiomas, provedor/modelo, glossário e contexto. Contexto de até duas falas fica no mesmo bloco marcado como diálogo; menus não recebem histórico. Ele é conservador e se perde quando o bloco desaparece ou muda muito de posição. No modo monitor inteiro, agrupamento automático só une uma continuação horizontal longa, alinhada e com pontuação final clara; diálogos ambíguos devem usar regiões marcadas. Não há análise semântica completa do layout.

Cada lote tem até 16 blocos. Respostas JSON são validadas por identificador; faltas, duplicatas ou IDs desconhecidos recusam o lote. O OCR é tratado como dados não confiáveis, e o retorno é desenhado como texto Qt. O provedor usa [Responses e Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses), HTTPS oficial e `store: false`. Essa opção não substitui a política de retenção da sua conta OpenAI.

Timeout de rede: 12 s por tentativa; no máximo três tentativas para falhas transitórias com espera progressiva. Tentativas, incluindo retries, contam nos limites por minuto e por sessão. Autenticação/erros não transitórios ou limite da sessão desabilitam novos envios até uma nova sessão. Não há requisições automáticas na primeira abertura. Uma chamada já enviada pode concluir após pausa/Alt+Tab; seu resultado não é aplicado, e novas tentativas são canceladas. `urllib` não aborta um socket HTTP em andamento imediatamente.

## Captura e compatibilidade

[WDA_EXCLUDEFROMCAPTURE](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity) é aplicado ao overlay, editor, painel e janelas Qt auxiliares. Diálogos nativos são desabilitados para permitir exclusão consistente. A fonte controlada do diagnóstico é a única janela intencionalmente capturável. O teste compara três patches coloridos antes/depois de um overlay opaco usando o mesmo backend **MSS/GDI**; sucesso da API Win32 sozinho não libera captura.

Se a verificação falhar, o acompanhamento permanece bloqueado. Não há fallback silencioso que esconda o overlay, nem outro backend entregue nesta versão. MSS funcionou no desktop testado, então não foi necessário substituir o backend. Drivers/Windows que não recuperem o conteúdo original precisam de uma implementação alternativa de captura e nova validação; não trate o teste como aprovado apenas porque SetWindowDisplayAffinity retornou sucesso.

Prioridade: jogos em janela ou janela sem bordas. **Monitor inteiro não significa fullscreen exclusivo.** Fullscreen exclusivo, superfícies protegidas, anticheat e drivers podem impedir a captura ou manter o overlay atrás do jogo. Não há mecanismos de contorno, nem promessa de compatibilidade universal. Fontes pequenas, efeitos de brilho, baixo contraste e japonês vertical podem ter baixa precisão; abaixo da confiança configurada nenhum texto é enviado. O modelo móvel prioriza texto horizontal. A janela de demonstração oferece texto vertical para avaliação, mas não há garantia de tradução vertical confiável.

## Diagnóstico e testes

Abra a fonte local em outro PowerShell:

```powershell
Set-Location 'C:\Users\user\Desktop\OCR'
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

Ela contém diálogos mutáveis, escrita letra por letra, menus independentes, item móvel/ocultável, japonês vertical e fundo animado. Pausar o fundo permite testar conteúdo estável. Associe o perfil à janela **Jogo de teste japonês** e use atalhos sem tirar seu foco.

Testes:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.windows_smoke
.\.venv\Scripts\python.exe -m tests.windows_e2e
.\.venv\Scripts\python.exe -m tests.windows_e2e --monitor 2
.\.venv\Scripts\python.exe -m tests.windows_app
```

`windows_smoke` valida MSS com overlay opaco real. `windows_e2e` usa janela japonesa, captura/OCR/overlay reais e texto português **fixo exclusivamente no teste**, sem chave nem chamada API. Confirma blocos separados, desenho opaco, igualdade da captura antes/depois, hit-test/foco e OCR em três regiões; também executa um caso vertical e informa o reconhecimento parcial. `--monitor 2` usa o segundo monitor, caso exista. `windows_app` abre a interface completa e inicia/pausa o acompanhamento OCR sem chave, verificando zero requisições. Execute esses testes separadamente, com desktop desbloqueado e sem encobrir/mover as janelas de teste. Os testes automatizados do provedor usam transporte simulado; nunca são selecionáveis como provedor do aplicativo.

Roteiro de aceitação local com chave real:

- Tela inteira: inicie sobre a demonstração, confira diálogo/item/três opções em locais distintos. Troque fala e menu. Nenhum botão de tradução deve ser necessário.
- Regiões: selecione diálogo, menu e item; marque apenas diálogo; mova, redimensione, renomeie, desative e exclua. Faça duas regiões se sobreporem e confira uma só caixa por original.
- Continuidade: pause o fundo; confirme que requisições param após traduzir. Ative escrita letra por letra; observe espera limitada. Oculte o item e aguarde sua expiração. Mova-o e verifique reposicionamento.
- Interação: clique nos botões da demonstração através do overlay. Confira que ele não recebe foco; somente o editor recebe mouse/teclado. Teste os três atalhos e um conflito com outro programa.
- Consistência: repita diagnóstico e alinhamento em monitor principal/secundário e escalas Windows 100%, 125%, 150%. Use um monitor à esquerda/acima. Confira que a tradução não vira OCR de português nem caixa preta.
- Robustez: remova chave, use chave inválida/modelo inválido, limite pequeno, desconecte internet; confira diagnóstico e responsividade. Pause/troque perfil enquanto traduz. Faça Alt+Tab com janela associada. Feche durante OCR/download e durante requisição.

Se aparecer `BitBlt`/`ScreenShotError`, verifique se há desktop desbloqueado/interativo; sandbox, sessão desconectada ou superfície protegida podem impedir captura. **Não execute como administrador por padrão**: o teste precisou de execução fora do sandbox do agente, não de uma exigência geral de privilégios elevados.

Se OCR falhar, execute `python -m gamelens.models` no terminal para ver o erro de instalação/download sem capturar a tela. Mensagem “No ccache found” não impede uso CPU. Se o modelo estiver incompleto, remova somente o diretório do modelo afetado dentro de `.models/official_models` e baixe novamente. Se o painel disser sem chave, defina a variável no mesmo PowerShell que inicia o processo. Se houver falha HTTP, confira credencial/modelo/saldo; não há detalhes da chave em logs.

## Validação desta entrega

Resultados executados e limitações estão em [VALIDATION.md](VALIDATION.md). Não há screenshots nem histórico textual salvos por padrão. A prévia de interface `ui-preview.png`, se presente, é um artefato explícito de revisão da implementação, não uma captura automática do jogo.

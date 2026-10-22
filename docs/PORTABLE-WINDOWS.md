# YomiLens portátil para Windows

O pacote é uma pasta distribuída em `YomiLens-windows-x64.zip`, com executável,
Python, DLLs, recursos Qt/PySide6, modelos OCR e o runtime independente do Ollama
com **Qwen3 1.7B na CPU**. Os pesos têm cerca de **1,36 GB** (aproximadamente
1,4 GB); os runtimes de GPU foram retirados. A proposta é extrair e abrir, sem instalar Python, pacotes ou
Ollama e sem baixar modelos no primeiro uso. A tradução local atende
**japonês → português brasileiro** e **inglês → português brasileiro**.

## Usar o ZIP

1. Baixe `YomiLens-windows-x64.zip`. No GitHub Actions, abra uma execução concluída
   de **Windows portable** e baixe o artefato **YomiLens-windows-x64**. O download
   do artefato contém o ZIP de distribuição; extraia também esse ZIP.
2. Extraia **a pasta inteira** para um local em que sua conta possa gravar, por
   exemplo `D:\Apps\YomiLens`. Não execute de dentro do ZIP nem copie apenas o
   `.exe`. Ao atualizar da versão 8B, use uma **pasta nova e vazia**: não reutilize
   `_internal/`, `.local-ollama/` ou `data/` antigos, que podem conservar os pesos
   grandes e as configurações anteriores.
3. Abra `YomiLens.exe`. Não é necessário executar como administrador.
4. Em **Configurações**, mantenha **Ollama local — sem API paga**, modelo **Qwen3
   1.7B**, e escolha os ajustes abaixo. O destino é sempre português brasileiro.

| Texto do jogo | Idioma / grupo do OCR | Origem da tradução local |
|---|---|---|
| Japonês pixelado | Japonês — jogos / pixelado (MeikiOCR) | Japonês |
| Japonês comum | Japonês — leve, ou Japonês — maior precisão (mais lento) | Japonês |
| Inglês | Latinos: inglês, espanhol, francês, alemão, português… | Inglês |

5. Clique **Salvar** e **Testar tradução**. A primeira tradução carrega os pesos
   e pode demorar. Não há identificação automática do idioma no modo local.
6. Clique **Selecionar área** e arraste somente sobre o texto do jogo. Confira
   a coluna Original: OCR errado também prejudica a tradução. **Pause**, **Start**
   e **Stop** controlam o acompanhamento. Comece com jogo em janela ou sem bordas.

Os quatro grupos OCR da tabela estão incluídos. Argos, TranslateGemma e outros
idiomas de origem não fazem parte desta distribuição portátil. As demais seções
do README descrevem também a execução pelo código-fonte e configurações usadas
na máquina de desenvolvimento; não são pré-requisitos para usar o ZIP.

## Dados e serviço local

Os recursos ficam em `_internal/`, os pesos de tradução e binários em
`.local-ollama/`, e os dados graváveis em `data/`, ao lado de `YomiLens.exe`.
Configurações, logs e diretório pessoal do serviço são próprios desta cópia.
Para transportar esta mesma edição com suas configurações, copie a pasta inteira,
incluindo `data/`. Para migrar de uma edição anterior, siga a extração limpa acima.
Um ZIP novo não inclui dados pessoais do computador de build.

O aplicativo inicia seu próprio processo Ollama oculto em
`http://127.0.0.1:11435`, com os modelos incluídos e cloud desabilitado, e encerra
os processos que criou quando fecha. Não depende do Ollama instalado no Windows
nem usa seus modelos pessoais. Se a porta 11435 estiver ocupada, feche a outra
instância; não abra duas cópias ao mesmo tempo. Em execução pelo código-fonte,
continua sendo usada a configuração anterior em `127.0.0.1:11434`.

O modo local processa OCR e tradução no computador. **Google Tradutor** exige
internet e envia os textos reconhecidos ao serviço remoto; **OpenAI** envia os
textos à API paga somente se esse provedor for escolhido. Não há troca automática
de provedor em caso de falha.

**Nenhuma chave OpenAI é incluída.** Para usar esse provedor opcional, configure
`OPENAI_API_KEY` no ambiente em que abrir o aplicativo; não coloque a chave no
código, no ZIP ou em arquivos de build. Uma variável definida somente em um
PowerShell é herdada apenas pelo aplicativo iniciado naquela mesma sessão:

```powershell
$env:OPENAI_API_KEY = 'sua-chave'
.\YomiLens.exe
```

Esse comando serve apenas como exemplo; não compartilhe o terminal nem seu
histórico com a chave real. A tradução local não precisa de conta ou chave.

## Gerar o pacote — somente para quem mantém o projeto

Requisitos de build: Windows x64, Python **3.12 x64**, PowerShell e internet para
baixar dependências, o ZIP oficial do Ollama e modelos públicos. A pessoa que
recebe o ZIP final não precisa desses programas de desenvolvimento.

Na raiz de uma cópia limpa do repositório:

```powershell
powershell -ExecutionPolicy Bypass -File .\build-portable.ps1
```

O script usa `.venv-build`, reaproveita os pins de `requirements.txt` sem Argos
(seus runtimes não são usados no ZIP), instala `requirements-build.txt` e
`requirements-ocr-games.txt`, executa a suíte padrão e prepara os modelos OCR em
`build/portable-models`. `YomiLens.spec` gera **onedir** com PyInstaller, coleta
módulos, fontes auxiliares, metadados e DLLs PaddleOCR/PaddlePaddle/PaddleX,
ONNX/MeikiOCR e usa os hooks Qt para recursos PySide6. Os caminhos distinguem
recursos empacotados de dados graváveis; não dependem da pasta atual do terminal.

Depois, `packaging/prepare_ollama.py` obtém o ZIP oficial **Ollama v0.40.8**,
confere seu SHA256, inclui somente o runtime CPU e baixa o manifesto e os blobs
de `qwen3:1.7b`. Cada blob é
validado pelo digest declarado no manifesto. O manifesto também tem SHA256
fixado no script: uma mudança no registro interrompe o build até revisão.
`.local-ollama/build-info.json` registra os hashes; os pesos não são versionados no Git.

Antes de criar o ZIP64, o script executa `YomiLens.exe --self-test portable-check.json` em Qt
offscreen, bloqueando conexões de rede durante o OCR. Também inicia o Ollama
incluído e pede duas traduções reais, em japonês e inglês, usando CPU; a checagem
exige respostas não vazias, sem certificar sua qualidade. O relatório
`portable-check.json` registra o resultado, os grupos OCR e as origens exercitadas.
`build-dependencies.txt` registra o ambiente efetivo. Uma falha interrompe o
build. O ZIP final é `dist/YomiLens-windows-x64.zip`, com a pasta `YomiLens/`.
O empacotador exclui `data/`; `.env` e configurações pessoais não são recursos
do pacote.

Alternativa: execute **Actions → Windows portable → Run workflow**. O fluxo usa
um runner Windows, executa o mesmo script e publica o ZIP como artefato por 14
dias. A execução automática em PR depende das permissões e da configuração de
Actions do repositório. Não há publicação automática de release.

## Validação — 22/10/2026

**Edição anterior com Qwen3 8B:** verificado em Windows 11 x64 com Python 3.12.10 na máquina de build:
173 testes passaram, incluindo os 16 testes de empacotamento. O executável
PyInstaller gerado passou no self-test com `PATH` limitado ao Windows, sem
Python/Ollama disponíveis nele: os quatro grupos OCR carregaram e executaram
inferência, e o Ollama incluído gerou respostas locais para japonês e inglês.
O servidor criado pelo teste foi encerrado ao concluir. Não houve chamada paga.

**Edição compacta com Qwen3 1.7B:** 180 testes passaram, incluindo 20 de
empacotamento e três que verificam CPU em todos os modos de desempenho. O preparo
real produziu 70.166.305 bytes de runtime CPU e 1.359.294.303 bytes de modelos,
sem os diretórios CUDA/Vulkan ou pesos 8B. O novo executável PyInstaller foi
gerado e passou no self-test congelado com PATH limitado ao Windows: os quatro
grupos OCR executaram inferência e o Ollama incluído respondeu em japonês e
inglês com `qwen3:1.7b` na CPU. O relatório confirma o modelo e o runtime; o
servidor criado foi encerrado. Metadados do Torch, que não faz parte do pacote,
são descartados para evitar arquivos extras e caminhos longos.

Uma avaliação local de oito frases gerou respostas nos dois idiomas. Houve
erros de sentido em japonês: `ちょっと みせてごらん` (um pedido para mostrar algo)
virou “Vou mostrar você.”. Dois prompts mais curtos também falharam; o prompt
original foi mantido. Essa amostra não certifica qualidade e demonstra a perda
de precisão que acompanha a redução do modelo.

A máquina de teste possui Python instalado; o teste acima verifica o pacote
congelado e seu isolamento do PATH, não certifica uma instalação limpa do Windows.
Captura em jogos, desempenho em outros PCs e qualidade de tradução não foram
certificados. Os limites abaixo continuam aplicáveis.

## Requisitos e limites

- Windows 10 22H2+ ou Windows 11 x64, com desktop interativo e permissão de
  gravação na pasta extraída. Windows ARM e 32 bits não são alvos deste build.
- Reserve, como **estimativa de planejamento ainda não medida**, 6–8 GB para
  ZIP, extração e dados. A estimativa do ZIP compacto é **cerca de 1,9 GB**, além
  do espaço da pasta extraída; confira o tamanho final do artefato gerado.
  Para build, mantenha a reserva conservadora de 30 GB ou mais: o preparo ainda
  baixa e guarda o ZIP oficial completo do Ollama (cerca de 1,6 GB) antes de
  selecionar os arquivos CPU.
- Recomendação inicial, **não um mínimo certificado**: 8 GB de RAM. OCR e
  tradução usam CPU e podem disputar recursos com o jogo. Esta edição não inclui
  bibliotecas de aceleração NVIDIA, AMD ou Vulkan e não precisa de driver de GPU
  para traduzir; não espere o desempenho do pacote anterior com GPU.
- O modelo 1.7B tem menor capacidade que o 8B. A economia de tamanho pode reduzir
  a qualidade: nomes, expressões e diálogos japoneses podem perder sentido.
  A validação de frases curtas não garante equivalência linguística entre eles.
- O executável não é assinado. Windows/antivírus podem pedir confirmação ou
  bloquear o arquivo; confirme a procedência e a execução de build do repositório
  antes de abri-lo.
- O self-test não certifica captura em jogos, todos os monitores/DPI, desempenho
  nem qualidade linguística. Não faz chamadas pagas.
  Teste manualmente o ZIP extraído, sem Python/Ollama instalados, nos dois idiomas,
  preferencialmente sem internet. Uma execução concluída de Actions prova apenas
  os passos e verificações registrados naquele build.
- Não há garantia de leitura de fontes estilizadas, texto vertical, jogos
  protegidos ou fullscreen exclusivo, nem de tradução sem erros. Ajuste o OCR
  e a região, compare o Original e consulte `data/logs/ocr.log` e `data/ollama.log`
  quando houver falha. Modelo ausente exige extrair novamente o ZIP completo.

## Licenças e referências

Mantenha as licenças e avisos junto ao pacote ao redistribuí-lo. O preparo do
Ollama copia sua licença e as camadas de licença declaradas pelo modelo para
`.local-ollama/licenses/`. Bibliotecas e pesos têm licenças próprias; incluir
um componente não transfere a propriedade dos seus arquivos.

- [Ollama no Windows e ZIP independente](https://docs.ollama.com/windows),
  [Ollama v0.40.8](https://github.com/ollama/ollama/releases/tag/v0.40.8) e
  [licença do Ollama](https://github.com/ollama/ollama/blob/v0.40.8/LICENSE).
- [Qwen3 1.7B: modelo e licença Apache 2.0](https://huggingface.co/Qwen/Qwen3-1.7B)
  e [pesos quantizados distribuídos pelo Ollama](https://ollama.com/library/qwen3:1.7b).
- [PyInstaller: caminhos em execução](https://pyinstaller.org/en/stable/runtime-information.html)
  e [hooks para módulos, dados e DLLs](https://pyinstaller.org/en/stable/hooks.html).
- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR),
  [PaddlePaddle](https://github.com/PaddlePaddle/Paddle),
  [PaddleX](https://github.com/PaddlePaddle/PaddleX),
  [MeikiOCR](https://github.com/rtr46/meikiocr),
  [ONNX Runtime](https://github.com/microsoft/onnxruntime) e
  [licenças Qt/PySide6](https://doc.qt.io/qtforpython-6/licenses.html).

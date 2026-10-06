# Validação executada — 6 de outubro de 2026

Ambiente: Windows x64, Python 3.12.2, PySide6 6.10.2, MSS 10.2.0, PaddleOCR 3.4.0, PaddlePaddle CPU 3.2.2. Nenhuma chave OpenAI disponível.

| Verificação executada | Resultado real |
|---|---|
| `python -m pytest -q` | **22 passaram**, execução final 0,49 s |
| `python -m pip check` | Nenhum requisito incompatível |
| `python -m compileall -q gamelens tests` | Passou |
| Abertura/fechamento de `MainWindow` | Passou; dois monitores detectados |
| Revisão visual da interface Qt | Prévia local renderizada e inspecionada |
| `python -m tests.windows_smoke` | Passou fora do sandbox: padrão original de três cores recuperado sob overlay magenta opaco |
| `python -m tests.windows_e2e` | Passou: cinco blocos japoneses, caixas opacas desenhadas, captura idêntica antes/depois do overlay, três regiões independentes |
| Hit-test e foco do overlay | Passaram no teste real: `WindowFromPoint` encontrou a janela original; foreground não mudou ao mostrar o overlay |
| `python -m tests.windows_e2e --monitor 2` | Passou no secundário 1080×1920 em (-1080, -544), incluindo hit-test |
| Caso vertical real, caracteres 北の森へ | Reconhecimento **parcial**: três blocos/caracteres esperados dos quatro; não aprovado como tradução vertical completa |
| `python -m tests.windows_app` | Passou: interface, validação automática, captura contínua/OCR reais, ausência de chave indicada, zero requisições e pausa |

Os 22 testes automatizados abrangem conversão de coordenadas com fatores 1 / 1,25 / 1,5 e origem negativa; deduplicação de regiões sobrepostas, inclusive quando o recorte vencedor muda; textos iguais em locais diferentes; revisão e resposta antiga; invalidação de sessão; expiração; escrita letra por letra com espera máxima; agrupamento explícito de diálogo e preservação de menus/blocos verticais; cache com contexto/modelo/glossário e limite de capacidade; perfis e validação; limite de tentativas; fila de frames limitada; tradução lenta com frames iguais; contrato Responses, IDs inválidos, autenticação, ausência de chave e três tentativas de rede.

## O que não foi validado

- Chamada autenticada **real** à OpenAI, qualidade das traduções, disponibilidade do modelo na conta, custos e latência da API. A integração HTTPS está implementada; contrato/retries foram verificados com transporte simulado. O português usado no teste integrado é fixo e existe somente em `tests/`.
- Alteração real da escala do Windows para 125% e 150%. Os dois monitores reais reportavam DPR 1,0. As conversões foram testadas matematicamente nesses fatores; isso não certifica o render do Windows nessas escalas.
- Jogabilidade de jogos comerciais, fullscreen exclusivo, anticheat ou superfícies protegidas.
- Qualidade geral em japonês vertical, fontes muito pequenas/estilizadas e layouts ambíguos. O caso vertical real foi parcial.
- Todas as combinações de edição de regiões, conflitos com atalhos de outros aplicativos, redimensionamentos/resoluções e falhas de rede reais durante uma partida. Há roteiro manual no README; não foram marcadas como aprovadas.
- Outro backend de captura ou fallback que esconde o overlay: não implementados. O backend entregue passou na máquina testada, e falhas futuras bloqueiam a captura.

## Limites do ambiente de execução

Dentro do sandbox do agente, GDI `BitBlt` falhou com `ScreenShotError`; fora dele, o teste real passou. A instalação completa do OCR também precisou sair do sandbox para acessar caches/downloads. Isso não significa que o aplicativo exija execução como administrador no desktop normal.

Um teste integrado foi inicialmente interrompido por erro de codificação do terminal ao imprimir “→”; a saída foi corrigida para UTF-8 e o teste foi repetido com sucesso. Outra execução foi encoberta por uma janela externa; a fonte passou a ficar sempre visível e o teste passou após a correção. Nenhuma dessas execuções interrompidas foi contada como aprovação.

O diretório inicial estava vazio, sem `.git` e sem `AGENTS.md`. Nenhuma alteração preexistente foi substituída; não foi criado commit nem repositório Git automaticamente.

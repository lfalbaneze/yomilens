# Validação do MVP — 6 de outubro de 2026

Esta documentação se refere à entrada atual `python -m gamelens`, que executa apenas captura + OCR de uma única região. A documentação da versão anterior foi preservada em `docs/previous-version/`.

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
- Não foi implementada validação avançada de exclusão da própria janela. O painel tenta WDA_EXCLUDEFROMCAPTURE e avisa se houver falha; mova-o para fora do recorte se necessário.

O projeto começou sem repositório Git e sem instruções AGENTS.md locais. Código anterior e documentos foram preservados; a entrada atual e a suíte padrão foram direcionadas ao MVP. O nome atual da aplicação é YomiLens; o pacote Python `gamelens` foi mantido para preservar os comandos e imports existentes.

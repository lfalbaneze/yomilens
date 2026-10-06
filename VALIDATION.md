# Validação do MVP — 6 de outubro de 2026

Esta documentação se refere à entrada `python -m gamelens`: uma região com captura + OCR e tradução OpenAI opcional por bloco, sem overlay. A documentação antiga foi preservada em `docs/previous-version/`.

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
- Não foi implementada validação avançada de exclusão da própria janela. O painel tenta WDA_EXCLUDEFROMCAPTURE e avisa se houver falha; mova-o para fora do recorte se necessário.

O projeto começou sem repositório Git e sem instruções AGENTS.md locais. Código anterior e documentos foram preservados; a entrada atual e a suíte padrão foram direcionadas ao MVP. O nome atual da aplicação é YomiLens; o pacote Python `gamelens` foi mantido para preservar os comandos e imports existentes.

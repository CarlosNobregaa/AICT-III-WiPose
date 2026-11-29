# CSI-Former com melhorias: experimentos

Complemento de [resultados.md](resultados.md), que traz a reprodução do artigo. Código em `scripts/experimento.py`; resultados completos (por ponto e por época) em `docs/experimentos/*.json`.

## Resultado no teste

| | Artigo | Nossa reprodução | Com melhorias, sem suavização | Com melhorias e suavização causal de 9 |
|---|---|---|---|---|
| PCK@5 | 0,5505 | 0,5553 | 0,6909 | 0,6952 |
| PCK@10 | 0,6445 | 0,6588 | 0,7736 | 0,7795 |
| PCK@20 | 0,7329 | 0,7469 | 0,8405 | 0,8490 |
| PCK@30 | 0,7831 | 0,7924 | 0,8746 | 0,8832 |
| PCK@40 | 0,8172 | 0,8229 | 0,8952 | 0,9043 |
| PCK@50 | 0,8417 | 0,8467 | 0,9102 | 0,9188 |
| Acurácia das 12 ações | não avaliada | 76,4% | 85,3% | 86,4% |

Um treino (semente 0), 30 épocas, pesos da última época. A configuração e a suavização foram escolhidas na validação, e o teste foi avaliado uma vez, no fim.

## Validação: uma mudança por vez

Treino com as repetições 1 a 7, avaliação na 8. Todos com 15 épocas, batch 32, LR 5e-4 com cosseno e semente 0.

| Configuração | PCK@5 | PCK@5 com suavização causal de 9 | Acurácia |
|---|---|---|---|
| Baseline | 0,5968 | 0,6219 | 80,9% |
| Janela de 9 frames (com entrada linear) | 0,6438 | 0,6538 | 84,5% |
| Regularização (weight decay 0,05, ruído 0,1, escala de amplitude 0,1) | 0,6089 | 0,6358 | 82,4% |
| Diagonal do SAM com peso 10 | 0,5968 | 0,6209 | 77,8% |
| Combinação (janela 9 + regularização) | 0,6515 | 0,6627 | 85,5% |

A acurácia desta tabela é sem suavização. Entraram na combinação as mudanças com ganho maior que 0,005 de PCK@5 sobre o baseline, regra fixada antes de ver os resultados.

## Cuidados ao interpretar

- **Uma semente só:** diferenças pequenas podem ser acaso.
- **Mais informação que o artigo:** a janela usa o CSI de 9 frames (até 0,4 s antes) e a suavização usa as previsões dos 8 frames anteriores. Nossa reprodução do CSI-Former usa um frame por vez.
- **A janela mudou junto com a entrada** (linear no lugar da bilinear), e os dois efeitos não foram separados.
- **Receita de treino diferente** da reprodução (batch, agenda do LR, número de épocas), então a diferença no teste não vem só da janela e da regularização.
- **Validação e teste não se comparam entre si:** são conjuntos diferentes.
- **Mesmas pessoas:** o teste são as repetições 9 e 10 de cada bloco de 10, e o treino as 1 a 8. Se cada bloco for um voluntário, como parece, o teste não mede generalização para pessoas novas. Isso vale também para o artigo, que usa a mesma divisão.

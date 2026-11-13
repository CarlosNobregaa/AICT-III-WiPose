# CSI-Former no Wi-Pose: resultados

AICT III, UFC. Reimplementação em PyTorch do CSI-Former (Entropy 2023, 25, 20), treinada e avaliada no Wi-Pose com a mesma divisão do artigo: 132.847 amostras de treino e 33.753 de teste, separadas por sequência e sem sobreposição.

## Resumo

| | Nossa implementação | Artigo (Tabela 2) |
|---|---|---|
| PCK@5 médio (teste) | **0,5553** | 0,5505 |
| PCK@10 | 0,6588 | 0,6445 |
| PCK@20 | 0,7469 | 0,7329 |
| PCK@30 | 0,7924 | 0,7831 |
| PCK@40 | 0,8229 | 0,8172 |
| PCK@50 | 0,8467 | 0,8417 |
| Acurácia na classificação das 12 ações | 76,4% (chute: 8,3%) | não avaliada |

Configuração do artigo: 12 camadas de atenção, batch 8, 50 épocas, Adam, LR caindo pela metade nas épocas 10, 20 e 35, e pesos da época de menor loss (a 50ª). O treino levou cerca de 4 h numa RTX 5060.

## O que mudou em relação à versão anterior

A versão anterior não aprendia: o PCK@5 ficava em 0,003 e quase tudo era classificado como "bend". As causas foram:

1. **Duas ações eram descartadas.** O código procurava `sit` e `stand`, mas os arquivos se chamam `sitdown` e `standup`. Com isso, cerca de 22,5 mil amostras ficavam de fora, e a rede tinha 12 saídas para 10 classes.
2. **O CSI estava embaralhado.** O h5py lê a matriz do MATLAB com os eixos invertidos, `(3,3,30,5)`. Um `view(150,3,3)` direto misturava pacotes, subportadoras e antenas. Agora a matriz é transposta de volta para 5×30×3×3 antes de virar 150×3×3 (eq. 5).
3. **A saída não seguia o artigo.** Era uma camada linear com 36 valores. Agora é o decodificador convolucional do artigo (conv 3×3 → BN → ReLU → conv 1×1), que gera o SAM 2×18×18 (eq. 2, 3 e 8). A pose é a diagonal do SAM.
4. **O PCK usava 5 pixels fixos e era medido no treino.** Agora segue as eq. 11 e 12, normalizado pelo diâmetro do tronco (ombro direito até quadril esquerdo), e é medido no conjunto de teste.
5. **Treino:** o CSI passou a ser normalizado (z-score por canal), o Transformer usa pré-normalização e o LR tem um aquecimento curto no início.

## Curvas de treino (Figura 4)

![Loss e PCK@5 por época](figuras/curvas_loss_pck5.png)

A loss cai de 52,6 para 6,8, com degraus visíveis em cada redução do LR (épocas 10, 20 e 35). O PCK@5 no teste sobe de 0,21 para 0,55 e se estabiliza a partir da época 35. O comportamento é o da Figura 4 do artigo.

## PCK por ponto do esqueleto (Tabela 2)

| Ponto | PCK@5 | Artigo | PCK@10 | PCK@20 | PCK@30 | PCK@40 | PCK@50 |
|---|---|---|---|---|---|---|---|
| Nose | 0,6023 | 0,5615 | 0,6927 | 0,7728 | 0,8099 | 0,8356 | 0,8563 |
| Neck | 0,6008 | 0,5910 | 0,7050 | 0,7870 | 0,8296 | 0,8607 | 0,8819 |
| RShoulder | 0,5980 | 0,5787 | 0,6996 | 0,7830 | 0,8256 | 0,8522 | 0,8743 |
| RElbow | 0,4517 | 0,4387 | 0,5794 | 0,6947 | 0,7571 | 0,7958 | 0,8296 |
| RWrist | 0,3788 | 0,3534 | 0,5035 | 0,6255 | 0,6896 | 0,7363 | 0,7719 |
| LShoulder | 0,5449 | 0,5432 | 0,6698 | 0,7727 | 0,8210 | 0,8533 | 0,8761 |
| LElbow | 0,4549 | 0,4484 | 0,5773 | 0,6928 | 0,7581 | 0,7986 | 0,8330 |
| LWrist | 0,4282 | 0,4041 | 0,5448 | 0,6645 | 0,7264 | 0,7706 | 0,8038 |
| RHip | 0,6097 | 0,6171 | 0,7254 | 0,8110 | 0,8573 | 0,8852 | 0,9058 |
| RKnee | 0,6753 | 0,7093 | 0,7791 | 0,8655 | 0,9027 | 0,9225 | 0,9365 |
| RAnkle | 0,7244 | 0,7422 | 0,8091 | 0,8674 | 0,8966 | 0,9146 | 0,9260 |
| LHip | 0,6039 | 0,6050 | 0,7193 | 0,8086 | 0,8551 | 0,8879 | 0,9079 |
| LKnee | 0,6619 | 0,6674 | 0,7817 | 0,8634 | 0,9023 | 0,9241 | 0,9388 |
| LAnkle | 0,6980 | 0,6904 | 0,7823 | 0,8442 | 0,8724 | 0,8930 | 0,9065 |
| REye | 0,6014 | 0,5918 | 0,6906 | 0,7693 | 0,8079 | 0,8320 | 0,8544 |
| LEye | 0,5639 | 0,5240 | 0,6689 | 0,7601 | 0,8058 | 0,8341 | 0,8566 |
| REar | 0,5872 | 0,6027 | 0,6863 | 0,7718 | 0,8107 | 0,8382 | 0,8594 |
| LEar | 0,2092 | 0,2391 | 0,2429 | 0,2906 | 0,3352 | 0,3777 | 0,4225 |
| **Média** | **0,5553** | **0,5505** | **0,6588** | **0,7469** | **0,7924** | **0,8229** | **0,8467** |

O padrão por ponto acompanha o do artigo. Tornozelos e joelhos são os pontos mais precisos, e os pulsos os mais difíceis. A orelha esquerda (LEar) fica muito abaixo dos outros pontos nas duas implementações, o que indica uma característica das anotações do próprio dataset, e não da rede.

## Matriz de confusão (classificação das 12 ações)

![Matriz de confusão](figuras/matriz_confusao.png)

A classificação não faz parte do artigo. Foi adicionada como uma cabeça extra sobre as features do extrator, treinada junto com a pose. A acurácia no teste é de 76,4%.

As classes mais acertadas são push (88%), circle, crouch e throw (86%). As confusões aparecem entre ações que se parecem num único instante: cada amostra tem só 50 ms de CSI (5 pacotes) e um frame de pose.

- run → walk (28%) e run → jump (14%): run é a classe mais difícil, com 49%;
- jump → walk (22%) e walk → jump/run (15% cada);
- sitdown → standup (18%) e standup → sitdown (9%): a postura intermediária é a mesma, só muda o sentido do movimento;
- pull ↔ push (8% nos dois sentidos).

## Esqueleto real × previsto

![Esqueleto real (verde) e previsto (rosa)](figuras/esqueleto_real_previsto.png)

Amostras aleatórias do teste. Em verde, a anotação do Alphapose; em rosa, a pose estimada apenas a partir do CSI.

## Pontos em que divergimos do artigo

| Ponto | Artigo | Nossa implementação | Motivo |
|---|---|---|---|
| Atenção | Performer (aproximação linear) | atenção softmax exata | Com 150 tokens, a atenção exata é barata. O Performer pode ser testado com `performer-pytorch`. |
| LR inicial | 5e-3 | 5e-4 com aquecimento de 1000 passos | 5e-3 tende a desestabilizar o Transformer padrão. O calendário de redução é o mesmo do artigo. |
| Perda | eq. 9 mostra a soma sobre os 18 pontos (diagonal do SAM) | eq. 9 aplicada ao SAM inteiro, com peso `c_i·c_j` fora da diagonal | A eq. 8 define a perda entre o SAM 3×18×18 e a saída 2×18×18. A confiança só pondera e não é treinada. |
| PCK | eq. 12: distância **ao quadrado** dividida pelo tronco | eq. 12 ao pé da letra | A convenção usual seria `distância / tronco ≤ a/100`. Mantivemos a fórmula do artigo para comparar com a Tabela 2. |
| Classificação | não existe | cabeça extra (MLP) | Necessária para a matriz de confusão. |

## Possíveis próximos passos

- Treinar com 4 e 8 camadas para reproduzir a comparação da Tabela 1.
- Classificar a ação usando vários frames seguidos da mesma sequência, o que deve separar run/walk/jump e sitdown/standup.

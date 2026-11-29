# Superando o CSI-Former no Wi-Pose

> Estimar a pose de uma pessoa, com 18 pontos do corpo, usando **apenas o sinal de Wi-Fi**.
> Primeiro reproduzimos o artigo. Depois, dando ao modelo a memória dos últimos instantes do sinal, passamos dele.

<table>
<tr>
<td align="center"><b>PCK@5 no teste</b><br><br><h2>0,5505 → 0,6952</h2>artigo → nosso modelo</td>
<td align="center"><b>Erros no PCK@5</b><br><br><h2>−32%</h2>em relação ao artigo</td>
<td align="center"><b>Acurácia das 12 ações</b><br><br><h2>76,4% → 86,4%</h2>nossa reprodução → nosso modelo</td>
</tr>
</table>

**Neste documento:** [Resultado](#resultado) · [O que mudamos](#o-que-mudamos) · [O que ajudou](#o-que-ajudou) · [Ponto a ponto](#ponto-a-ponto) · [As 12 ações](#as-12-ações) · [Como avaliamos](#como-avaliamos) · [Limitações](#limitações) · [Como reproduzir](#como-reproduzir)

## Resultado

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figuras/melhorias/pck_limiares_escuro.png">
  <img alt="PCK médio no teste nos limiares 5 a 50: o modelo com melhorias fica acima do artigo e da reprodução em todos" src="figuras/melhorias/pck_limiares_claro.png">
</picture>

| | Artigo (Tabela 2) | Nossa reprodução | Com melhorias | Com melhorias e suavização | Ganho sobre o artigo |
|---|:-:|:-:|:-:|:-:|:-:|
| **PCK@5** | 0,5505 | 0,5553 | 0,6909 | **0,6952** | **+0,145** |
| PCK@10 | 0,6445 | 0,6588 | 0,7736 | **0,7795** | +0,135 |
| PCK@20 | 0,7329 | 0,7469 | 0,8405 | **0,8490** | +0,116 |
| PCK@30 | 0,7831 | 0,7924 | 0,8746 | **0,8832** | +0,100 |
| PCK@40 | 0,8172 | 0,8229 | 0,8952 | **0,9043** | +0,087 |
| PCK@50 | 0,8417 | 0,8467 | 0,9102 | **0,9188** | +0,077 |
| Acurácia das 12 ações | não avaliada | 76,4% | 85,3% | **86,4%** | – |

O PCK é a fração de pontos que caem perto o bastante da posição anotada, e quanto maior, melhor. Usamos a fórmula do artigo ao pé da letra (eq. 11 e 12) e a mesma divisão de dados: 132.847 amostras de treino e 33.753 de teste.

A nossa reprodução e o artigo **empatam**: a diferença de 0,005 é menor que a oscilação entre épocas do treino. O salto vem do modelo novo.

## O que mudamos

O artigo usa um frame por vez, ou seja, 5 pacotes de Wi-Fi. Só que o corpo se move de forma contínua, e os frames vizinhos trazem muita informação sobre a pose atual.

```mermaid
flowchart LR
    A["<b>CSI</b><br>9 frames seguidos<br>o atual e os 8 anteriores"] --> B["<b>Entrada linear</b><br>150 tokens de<br>81 para 324 valores"]
    B --> C["<b>Transformer</b><br>12 camadas, 6 cabeças"]
    C --> D["<b>Decodificador</b><br>convolucional"]
    D --> E["<b>SAM</b> 2×18×18<br>a diagonal é a pose"]
    C --> F["<b>Classificador</b><br>12 ações"]
    E --> G["<b>Suavização causal</b><br>média com os 8 anteriores"]
    F --> G
    style A fill:#257de0,color:#ffffff,stroke:#257de0
    style B fill:#257de0,color:#ffffff,stroke:#257de0
    style G fill:#257de0,color:#ffffff,stroke:#257de0
```

*Em azul, o que é novo. O extrator, o decodificador, o SAM e a perda são os mesmos da nossa reprodução.*

| | Nossa reprodução | Modelo novo | Por que mudar |
|---|---|---|---|
| **Entrada** | 1 frame | **9 frames** (0,4 s de passado) | Dá ao modelo o movimento, e não só um instante |
| **Embedding** | interpolação bilinear 3×3 → 18×18 | **camada linear** 81 → 324 | Comporta os 9 frames e aprende como combiná-los |
| **Regularização** | dropout | dropout, **weight decay 0,05, ruído e variação de amplitude** | A reprodução decorava o treino |
| **Saída** | previsão de cada frame | **média com as 8 previsões anteriores** | Reduz o tremor entre frames |
| **Treino** | batch 8, 50 épocas, LR em degraus | batch 32, **30 épocas, LR em cosseno** | Treino mais curto: 1,7 h numa RTX 5060 |

A janela e a suavização são **causais**: só usam o presente e o passado, então não precisam esperar frames futuros.

## O que ajudou

Testamos uma mudança por vez em um conjunto de **validação**, sem tocar no teste.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figuras/melhorias/ablacao_escuro.png">
  <img alt="PCK@5 na validação: baseline 0,597; diagonal 0,597; regularização 0,609; janela 0,644; janela e regularização 0,651; com suavização 0,663" src="figuras/melhorias/ablacao_claro.png">
</picture>

| Configuração | PCK@5 | Ganho | Com suavização | Acurácia |
|---|:-:|:-:|:-:|:-:|
| Baseline | 0,5968 | – | 0,6219 | 80,9% |
| Diagonal do SAM com peso 10 | 0,5968 | 0 | 0,6209 | 77,8% |
| Regularização | 0,6089 | +0,012 | 0,6358 | 82,4% |
| Janela de 9 frames, com entrada linear | 0,6438 | **+0,047** | 0,6538 | 84,5% |
| **Janela + regularização** | **0,6515** | **+0,055** | **0,6627** | **85,5%** |

*Acurácia sem suavização. Os números da validação não se comparam com os do teste, porque são conjuntos diferentes.*

- **O contexto temporal é o que mais rende.** Sozinho, responde por +0,047 dos +0,055 da combinação.
- **A regularização soma pouco**, e com uma semente só parte do ganho pode ser acaso.
- **Dar mais peso à diagonal não funcionou:** o PCK@5 não mudou e a acurácia caiu. Ficou de fora.
- **A suavização ajuda menos quando já há janela:** +0,025 no baseline, +0,011 na combinação e +0,004 no teste.

## Ponto a ponto

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figuras/melhorias/pck_por_ponto_escuro.png">
  <img alt="PCK@5 por ponto do corpo, artigo contra modelo com melhorias: os 18 pontos melhoram" src="figuras/melhorias/pck_por_ponto_claro.png">
</picture>

Os 18 pontos melhoraram. Os pulsos e cotovelos, que são os mais difíceis depois da orelha esquerda, ganharam de 0,16 a 0,18 cada.

A **orelha esquerda (LEar)** continua muito abaixo, e o motivo está nos dados: 74,5% das anotações dela têm confiança menor que 0,1. Nesses casos, a posição anotada fica longe demais do nariz para ser uma orelha, então acertá-la exigiria prever um erro de anotação.

<details>
<summary><b>Tabela completa por ponto (PCK@5)</b></summary>

| Ponto | Artigo | Reprodução | Com melhorias | Ganho sobre o artigo |
|---|:-:|:-:|:-:|:-:|
| Nose | 0,5615 | 0,6023 | **0,7211** | +0,160 |
| Neck | 0,5910 | 0,6008 | **0,7561** | +0,165 |
| RShoulder | 0,5787 | 0,5980 | **0,7363** | +0,158 |
| RElbow | 0,4387 | 0,4517 | **0,6120** | +0,173 |
| RWrist | 0,3534 | 0,3788 | **0,5181** | +0,165 |
| LShoulder | 0,5432 | 0,5449 | **0,7190** | +0,176 |
| LElbow | 0,4484 | 0,4549 | **0,6102** | +0,162 |
| LWrist | 0,4041 | 0,4282 | **0,5794** | +0,175 |
| RHip | 0,6171 | 0,6097 | **0,7735** | +0,156 |
| RKnee | 0,7093 | 0,6753 | **0,8058** | +0,096 |
| RAnkle | 0,7422 | 0,7244 | **0,8431** | +0,101 |
| LHip | 0,6050 | 0,6039 | **0,7576** | +0,153 |
| LKnee | 0,6674 | 0,6619 | **0,8124** | +0,145 |
| LAnkle | 0,6904 | 0,6980 | **0,8134** | +0,123 |
| REye | 0,5918 | 0,6014 | **0,7184** | +0,127 |
| LEye | 0,5240 | 0,5639 | **0,7096** | +0,186 |
| REar | 0,6027 | 0,5872 | **0,7240** | +0,121 |
| LEar | 0,2391 | 0,2092 | **0,3036** | +0,064 |

</details>

## As 12 ações

A classificação não existe no artigo. É uma cabeça extra treinada junto com a pose.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figuras/melhorias/confusao_escuro.png">
  <img alt="Matriz de confusão das 12 ações no teste, com 86,4% de acerto" src="figuras/melhorias/confusao_claro.png">
</picture>

- **`run` foi de 49% para 80%** de acerto. Era a ação mais difícil, e a confusão com `walk` caiu de 28% para 10%.
- **Nem tudo melhorou.** `walk` confundida com `run` subiu de 15% para 20%, e `standup` com `sitdown` de 9% para 13%. `sitdown` com `standup` caiu pouco, de 18% para 16%.

### Como fica o esqueleto

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figuras/melhorias/esqueletos_escuro.png">
  <img alt="Esqueleto anotado e esqueleto previsto em uma amostra sorteada de cada ação" src="figuras/melhorias/esqueletos_claro.png">
</picture>

Uma amostra por ação, sorteada com semente fixa e sem escolher as melhores. Algumas erram bastante, como o `sitdown`.

## Como avaliamos

1. **Validação separada.** O teste oficial são as repetições 9 e 10 de cada bloco de 10 gravações. Para imitar isso, treinamos com as repetições 1 a 7 e escolhemos tudo na repetição 8.
2. **Regra fixada antes de ver os resultados.** Só entrou no modelo final o que ganhou mais de 0,005 de PCK@5 na validação.
3. **Teste avaliado uma vez.** O modelo final treinou com as repetições 1 a 8 e foi ao teste só no fim, com os pesos da última época.
4. **Nada escolhido pelo teste.** A suavização *centrada* de 9 frames deu 0,6991 no teste, acima dos 0,6952 que reportamos. Mantivemos a causal porque foi ela que venceu na validação.

## Limitações

| | |
|---|---|
| **Mais informação que o artigo** | Nosso modelo vê 9 frames, e com a suavização cada resultado depende de até 17. O ganho mostra o valor do contexto temporal, e não uma arquitetura melhor nas mesmas condições. |
| **Uma semente só** | O ganho total é muito maior que a oscilação entre épocas (cerca de 0,01), mas diferenças pequenas, como a da regularização, precisam de mais sementes. |
| **Efeitos misturados** | A janela mudou junto com a entrada linear, e a receita de treino também é outra. Não medimos cada parte no teste. |
| **Provavelmente as mesmas pessoas** | Cada ação tem 12 blocos de gravação e todos aparecem no treino e no teste. Se cada bloco for um voluntário, o teste não mede como o modelo se sai com alguém novo. Isso vale também para o artigo, que usa a mesma divisão. |

**Próximos passos:** repetir com mais sementes, separar janela de entrada linear, testar janelas maiores e avaliar deixando blocos inteiros fora do treino.

## Como reproduzir

Prepare o dataset e os caches como no [README](../README.md#como-rodar). Depois, com GPU:

```bash
# validação: baseline e combinação (~50 min cada)
python scripts/experimento.py --nome v_base --epocas 15 --batch 32 --lr 5e-4 --agenda cosseno
python scripts/experimento.py --nome v_comb --epocas 15 --batch 32 --lr 5e-4 --agenda cosseno \
    --entrada linear --janela 9 --wd 0.05 --ruido 0.1 --escala_amp 0.1

# modelo final, avaliado no teste (~1,7 h)
python scripts/experimento.py --nome final_s0 --avaliacao teste --epocas 30 --batch 32 --lr 5e-4 --agenda cosseno \
    --entrada linear --janela 9 --wd 0.05 --ruido 0.1 --escala_amp 0.1

# figuras deste documento (CPU)
python scripts/figuras_melhorias.py
```

| Arquivo | O que tem |
|---|---|
| [`scripts/experimento.py`](../scripts/experimento.py) | Modelo, treino e avaliação |
| [`docs/experimentos.md`](experimentos.md) | Resumo curto dos experimentos |
| [`docs/experimentos/`](experimentos) | Resultados completos, por ponto e por época |
| [`docs/resultados.md`](resultados.md) | A reprodução do artigo |

**Referência:** CSI-Former, *Entropy* 2023, 25, 20 ([PDF](CSI-Former_Entropy2023.pdf)). Trabalho da disciplina AICT III, UFC.

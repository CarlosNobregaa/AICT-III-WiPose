# CSI-Former no Wi-Pose (AICT III, UFC)

Reimplementação em PyTorch do CSI-Former ([Entropy 2023, 25, 20](docs/CSI-Former_Entropy2023.pdf)), que estima a pose humana (18 pontos) a partir do CSI de Wi-Fi, no dataset Wi-Pose.

## Conteúdo

| Caminho | O que é |
|---|---|
| `CSI_Former3_v3.ipynb` | Notebook atual: catálogo das 12 ações, sequência de frames, treino, curvas Loss/PCK@5, tabela de PCK, matriz de confusão e esqueleto real × previsto |
| `CSI_Former3_v3_executado.ipynb` | O mesmo notebook com as saídas do treino completo (12 camadas, 50 épocas) |
| `legado/CSI_Former3_v2.ipynb` | Versão anterior (gerada com o Gemini), mantida como referência |
| `scripts/teste_rapido.py` | Teste curto na CPU com um subconjunto dos dados |
| `docs/melhorias.md` | **Como superamos o artigo:** modelo com contexto temporal, experimentos, figuras e limitações |
| `scripts/experimento.py` | Treino do modelo com melhorias (e `scripts/figuras_melhorias.py`, que gera as figuras) |
| `docs/resultados.md` | Resumo dos resultados para o professor, com as figuras em `docs/figuras/` |
| `docs/` | Também o artigo e o histórico da conversa com o Gemini |
| `HANDOFF.md` | Estado do trabalho, bugs corrigidos, decisões e próximos passos |

## Como rodar

1. Extraia o dataset nesta pasta: `unrar x Wi-Pose.rar`. Isso cria `Wi-Pose/Train` e `Wi-Pose/Test`.
2. Instale as dependências: `pip install torch h5py numpy matplotlib seaborn scikit-learn` (torch com CUDA, se houver GPU).
3. Abra o notebook e rode as células em ordem. Na primeira vez, a Célula 5 cria `Wi-Pose/*_cache.npz` (aprox. 4 min).

O treino completo (12 camadas, 50 épocas) precisa de GPU: leva ~4 h numa RTX 5060.

## Resultado

| PCK@5 médio no teste | Artigo | Nossa reprodução | Com melhorias |
|---|:-:|:-:|:-:|
| | 0,5505 | 0,5553 | **0,6952** |

O modelo com melhorias usa 9 frames de CSI, regularização e suavização, e chega a 86,4% de acurácia nas 12 ações. Como e por quê: [docs/melhorias.md](docs/melhorias.md).

**Reprodução do artigo:** PCK@5 médio no teste de **0,5553**, contra 0,5505 no artigo (Tabela 2), e acurácia de 76,4% na classificação das 12 ações. Detalhes em [docs/resultados.md](docs/resultados.md).

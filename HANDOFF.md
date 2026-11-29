# Handoff: CSI-Former no Wi-Pose (AICT III)

Atualizado em 13/11/2026. Serve para retomar o trabalho (em outra máquina ou numa nova conversa com o Claude) sem precisar reconstruir o histórico.

## Situação em uma frase

O código que o Gemini gerou (`legado/CSI_Former3_v2.ipynb`) não aprendia: classificava quase tudo como "bend" e o PCK@5 ficava parado em cerca de 0,003. Foi reescrito em `CSI_Former3_v3.ipynb`, seguindo o artigo. **O treino completo rodou numa GPU em 13/11/2026 e reproduziu o artigo:** PCK@5 médio no teste de **0,5553** (artigo: 0,5505) e acurácia de classificação de **76,4%** nas 12 ações. Resultados e figuras em `docs/resultados.md`; o notebook com todas as saídas está em `CSI_Former3_v3_executado.ipynb`.

## O projeto

- **Disciplina:** AICT III (Ações Integradas de Ciência e Tecnologia III), UFC. O tema foi escolhido com o professor.
- **Objetivo:** recriar em Python/PyTorch o **CSI-Former** (Entropy 2023, 25, 20; PDF em `docs/CSI-Former_Entropy2023.pdf`), que estima a pose humana (18 pontos, padrão OpenPose/Alphapose) a partir do CSI de Wi-Fi, usando o dataset **Wi-Pose** (GitHub `NjtechCVLab/Wi-PoseDataset`).
- **O que o professor pediu ao longo do semestre:**
  1. Usar a perda da seção 3.5, com a confiança só ponderando, sem ser treinada.
  2. Desenhar o esqueleto das 12 ações.
  3. Mostrar a sequência de frames de 2 ações.
  4. Gerar a matriz de confusão.
  5. Gerar as curvas de Loss e PCK@5 por época (Figura 4, seção 4.3).
- **Histórico:** o professor rodou o v2 no PC dele e comentou que "a matriz não está mais zerada, mas classifica quase tudo como bend". Foi isso que motivou a reescrita.
- **Ponto atual:** v3 treinado e validado. Falta apresentar os resultados ao professor (`docs/resultados.md`).
- **Histórico completo com o Gemini:** 93 trocas, só texto e sem as imagens, em `docs/conversa-gemini.md`.

## O dataset (verificado nos arquivos)

- **Origem:** `Wi-Pose.rar` (1,5 GB). Extraído fica com 2,6 GB em `Wi-Pose/Train` (132.847 `.mat`) e `Wi-Pose/Test` (33.753 `.mat`). Os números batem com o artigo.
  - Download direto do Google Drive: `gdown 1WL6bJ-rSVdsclRt9RFc0l5hhtXYmfNg9 -O Wi-Pose.rar` (~1 min).
  - Para extrair, use `unrar x Wi-Pose.rar` (no Windows, o `UnRAR.exe` do WinRAR). O `7z` do PC Linux **não** abre esse RAR5 ("Unsupported Method").
- **Nomes dos arquivos:** `<ação>_<seq>-frame<NNN>.mat`. As ações são: `bend, circle, crouch, jump, pull, push, run, sitdown, standup, throw, walk, wave`. Atenção: é **sitdown/standup**, não sit/stand.
  - Cerca de 11 mil amostras por ação no treino e 2,7 a 2,9 mil no teste.
- **Divisão treino/teste:** feita por sequência. São 1.152 sequências no treino e 288 no teste, **sem sobreposição**, então não há vazamento.
- **Conteúdo de cada `.mat`** (lido com h5py):
  - `CSI`: shape `(3,3,30,5)`, float64, amplitude de 0 a 80 (média aprox. 18, desvio aprox. 11). O h5py inverte os eixos do MATLAB: o original é **5×30×3×3** (5 pacotes × 30 subportadoras × 3 antenas Tx × 3 antenas Rx). O correto é `h['CSI'][()].transpose(3,2,1,0).reshape(150,3,3)` (eq. 5 do artigo).
  - `SkeletonPoints`: shape `(1,54)`. Contém `[18 coordenadas verticais, 18 coordenadas horizontais, 18 confianças]`, em pixels (até ~615). Por isso os plots usam `x = linha 1` e `y = linha 0`.
  - Ordem dos pontos: Nose, Neck, RShoulder, RElbow, RWrist, LShoulder, LElbow, LWrist, RHip, RKnee, RAnkle, LHip, LKnee, LAnkle, REye, LEye, REar, LEar.
- **Caches:** `Wi-Pose/Train_cache.npz` e `Wi-Pose/Test_cache.npz`, com as chaves `csi (N,150,3,3)`, `esq (N,3,18)` e `rot (N,)`. São criados pela Célula 5 na primeira vez (aprox. 4 min no Linux, 12 min no Windows) e já existem nos dois PCs.

## Bugs encontrados no v2 (Gemini)

1. **Nomes das ações:** `sit`/`stand` não existem nos arquivos. O filtro descartava aprox. 22,5 mil amostras sem aviso (10 classes nos dados e 12 saídas na rede).
2. **CSI embaralhado:** `view(150,3,3)` direto sobre `(3,3,30,5)` misturava pacotes, subportadoras e antenas antes da interpolação bilinear.
3. **Saída fora do artigo:** usava `Linear(648→36)`. O artigo usa um decodificador conv 3×3 (150→32), seguido de BN, ReLU e conv 1×1 (32→2), que gera o **SAM 2×18×18** (eq. 2, 3 e 8).
4. **PCK com "5 pixels" fixos:** o artigo normaliza pelo diâmetro do tronco (ombro direito até quadril esquerdo, eq. 11 e 12). Além disso, o PCK era medido no treino.
5. **Desempenho:** sem normalização do CSI, abria um `.mat` por amostra e usava Transformer pós-LN com LR 1e-3.
6. **Remendos posteriores do Gemini:** multiplicou a perda da pose por 0,001 e depois sugeriu tirar a perda da pose do treino. Isso foge do artigo e não resolvia a causa.

## O que o v3 faz (Célula 5 do notebook)

- **Entrada:** CSI transposto corretamente e z-score por canal, com média e desvio do treino.
- **Codificador:** bilinear 3×3 → 18×18 (`align_corners=True`).
- **Extrator:** `nn.TransformerEncoder` com 150 tokens de dimensão 324, 6 cabeças, FF 1024, **pré-LN**, GELU e embedding posicional aprendido.
  - `N_CAMADAS = 12` por padrão, como na Tabela 1 do artigo.
- **Decodificador:** igual ao artigo. A pose é a **diagonal do SAM**.
- **Perda:** eq. 9 aplicada ao SAM inteiro, com peso `c_i·c_j` fora da diagonal e `c_i` na diagonal. As coordenadas ficam divididas por `ESCALA = 100` durante o treino.
- **PCK@5:** eq. 12 literal (`||S−G||² / TD ≤ a`), medido no **teste** a cada época. No fim imprime a tabela de PCK@5 a PCK@50 por ponto (formato da Tabela 2).
- **Classificação** (extra, para a matriz de confusão): uma cabeça MLP sobre a média dos tokens. A perda total é `L_pose + LAMBDA_CLS·L_class`, com `LAMBDA_CLS = 1`.
- **Otimização:**
  - Adam com batch 8 e 50 épocas.
  - LR `5e-4` com warmup de 1000 passos, caindo pela metade nas épocas 10, 20 e 35 (mesmo calendário do artigo).
  - Gradient clipping em 5.
  - Com GPU e `USAR_CUDA_GRAPH = True` (padrão): o dataset inteiro vai para a GPU e o passo de treino inteiro (forward, perdas, backward, clipping e Adam) é gravado num **CUDA Graph** e repetido, em **bf16**. Com batch 8 o gargalo era a CPU despachando kernels: o passo caiu de 61 ms para 18 ms (14 h → 4 h na RTX 5060). A matemática é a mesma; o último batch incompleto de cada época (7 amostras) é descartado.
  - Sem GPU, ou com `USAR_CUDA_GRAPH = False`: caminho antigo, com AMP fp16 + GradScaler na GPU ou fp32 na CPU. `scripts/teste_rapido.py` não tem o modo CUDA Graph (é só para CPU).
- **Pesos e histórico:** salva os pesos da época de menor loss (como no artigo) em `Modelos_CSIFormer/csiformer_melhor.pt` e o histórico em `Modelos_CSIFormer/historico.json`.
- **Saídas:** curvas (a) Loss e (b) PCK@5, tabela de PCK, matriz de confusão em % por linha e acurácia.
- **Célula 6:** esqueleto real (verde) × previsto (rosa) em amostras do teste.

### Decisões que divergem do artigo (e por quê)

| Ponto | Artigo | v3 | Motivo |
|---|---|---|---|
| Atenção | Performer (aproximação linear) | atenção softmax exata | Com 150 tokens a exata é barata. Se o professor exigir Performer, dá para usar `pip install performer-pytorch`. |
| LR inicial | 5e-3 | 5e-4 + warmup | 5e-3 tende a desestabilizar o Transformer padrão. Basta mudar `LR_INICIAL` para testar o valor original. |
| Tokens | não especifica | 150 tokens × 324 | Mantém a interpretação do v2 (atenção entre subportadoras/pacotes, coerente com a discussão do artigo). |
| PCK | eq. 12 é ambígua (distância **ao quadrado** / tronco) | eq. 12 literal | O usuário pediu fidelidade ao artigo. A convenção usual seria `dist/tronco ≤ a/100`; vale mencionar ao professor. |
| Perda | eq. 9 soma só os 18 pontos (diagonal), peso `c_i` | SAM inteiro, peso `c_i·c_j` fora da diagonal | A eq. 8 define a perda entre o SAM 3×18×18 e a saída 2×18×18; a eq. 9 mostra só a diagonal. Interpretação defensável, mas vale mencionar. |
| Classificação | não existe no artigo | cabeça extra | Pedido do professor (matriz de confusão). |

## O que foi validado

- **CPU (Linux, 12/11/2026):** Células 2, 3 e 4 com dados reais (12 ações no catálogo; no v2 eram 10). Teste de fumaça com `scripts/teste_rapido.py` (2 camadas, 4 mil amostras, 1 época): PCK@5 = 0,059, acurácia 13,6%.
- **GPU (Windows, RTX 5060, 13/11/2026):**
  - Teste de fumaça da Célula 5 (2 camadas, 1 época, dataset inteiro): PCK@5 = 0,289, acurácia 44%, 62 s por época.
  - **Notebook inteiro na configuração do artigo** (12 camadas, 50 épocas, batch 8, 13,2 M parâmetros): ~5 min por época, ~4 h no total.

| | v3 | Artigo |
|---|---|---|
| PCK@5 médio (teste) | **0,5553** | 0,5505 |
| PCK@10 / @20 / @50 | 0,6588 / 0,7469 / 0,8467 | 0,6445 / 0,7329 / 0,8417 |
| Pior ponto (PCK@5) | LEar 0,209 | LEar 0,239 |
| Época de menor loss | 50 | "entre 45 e 50" |
| Acurácia nas 12 ações | 76,4% | não existe |

- Curvas no formato da Figura 4: a loss cai de 52,6 para 6,8, com degraus nas reduções de LR (épocas 10, 20 e 35); o PCK@5 sobe de 0,21 para 0,55 e estabiliza a partir da época ~35.
- Matriz de confusão: as confusões são entre ações parecidas num instante de 50 ms (run/walk/jump, sitdown/standup, pull/push). Detalhes em `docs/resultados.md`.
- **Não validado:** caminho AMP fp16 sem CUDA Graph com o modelo completo; LR original do artigo (5e-3); Performer.

## Melhorias sobre o artigo (29/11/2026)

Branch `experimentos-melhorias`. O modelo de `scripts/experimento.py` (janela de 9 frames, entrada linear, regularização e suavização causal) chegou a **PCK@5 0,6952** e **86,4%** de acurácia no teste, com uma semente. Validação = repetição 8; o teste foi avaliado uma vez. Documento: `docs/melhorias.md`. Pesos e previsões só no PC Windows (`Modelos_CSIFormer/exp/`).

Pendências: mais sementes, separar o efeito da janela e da entrada linear, janelas maiores e avaliação deixando blocos inteiros fora do treino. O notebook v3 continua sendo a reprodução do artigo e não inclui essas mudanças.

## Próximos passos

1. **Apresentar ao professor** `docs/resultados.md` (bugs do v2, divergências do artigo, resultados e figuras).
2. Opcionais, se o professor pedir:
   - Rodar com 4 e 8 camadas para reproduzir a Tabela 1 (~1,5 h e ~3 h na RTX 5060).
   - Testar o LR original (`LR_INICIAL = 5e-3`) ou o Performer (`pip install performer-pytorch`).
   - Classificar usando vários frames seguidos da mesma sequência, para separar run/walk/jump e sitdown/standup.

## Ambiente

- **PC Linux, sem GPU** (`~/Documentos/AICT-III-WiPose`): não há PyTorch no Python do sistema.
  - Para testes, use o venv do projeto antigo: `~/Documentos/AICT-I-WiPose/.venv/bin/python` (torch 2.14 CPU, h5py, sklearn, seaborn).
  - Exemplo: `CAMADAS=2 EPOCAS=1 NTREINO=4000 NTESTE=1000 ~/Documentos/AICT-I-WiPose/.venv/bin/python -I scripts/teste_rapido.py`
- **PC Windows com GPU** (RTX 5060 8 GB, `C:\Users\cwna8\AICT-III-WiPose`, fora do OneDrive de propósito): dataset e caches já extraídos.
  - Python: venv do projeto antigo, `C:\Users\cwna8\OneDrive\Documents\Projetos Pessoais\AICT-I-WiPose\.venv` (torch 2.14+cu130, h5py, sklearn, seaborn, nbconvert). A RTX 5060 (Blackwell) exige torch com CUDA 12.8 ou mais novo.
  - Não há Triton no Windows, então `torch.compile` não funciona; por isso o CUDA Graph manual.
  - Treino completo sem abrir o Jupyter (as saídas vão para o notebook executado):
    `<venv>\Scripts\jupyter-nbconvert.exe --to notebook --execute --ExecutePreprocessor.timeout=-1 --output CSI_Former3_v3_executado.ipynb CSI_Former3_v3.ipynb`
  - Durante o treino: GPU a 99%, ~132 W, ~5 GB de VRAM.
- O notebook espera a pasta `Wi-Pose/` ao lado dele (a Célula 2 procura `./Wi-Pose/Train`).

## Como retomar com o Claude

Abra o Claude Code na pasta do repositório. O `CLAUDE.md` é lido automaticamente e aponta para este arquivo. Para continuar com resultados novos, cole o log da Célula 5 e as figuras (curvas e matriz) na conversa.

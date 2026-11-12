# Handoff: CSI-Former no Wi-Pose (AICT III)

Atualizado em 12/11/2026. Serve para retomar o trabalho (em casa, com GPU, ou numa nova conversa com o Claude) sem precisar reconstruir o histórico.

## Situação em uma frase

O código que o Gemini gerou (`legado/CSI_Former3_v2.ipynb`) não aprendia: classificava quase tudo como "bend" e o PCK@5 ficava parado em cerca de 0,003. Foi reescrito em `CSI_Former3_v3.ipynb`, seguindo o artigo. Num teste curto na CPU a rede já aprende. **Falta rodar o treino completo numa GPU** e comparar as curvas com a Figura 4 do artigo.

## O projeto

- **Disciplina:** AICT III (Ações Integradas de Ciência e Tecnologia III), UFC. O tema foi escolhido com o professor.
- **Objetivo:** recriar em Python/PyTorch o **CSI-Former** (Entropy 2023, 25, 20; PDF em `docs/CSI-Former_Entropy2023.pdf`), que estima a pose humana (18 pontos, padrão OpenPose/Alphapose) a partir do CSI de Wi-Fi, usando o dataset **Wi-Pose** (GitHub `NjtechCVLab/Wi-PoseDataset`).
- **O que o professor pediu ao longo do semestre:**
  1. Usar a perda da seção 3.5, com a confiança só ponderando, sem ser treinada.
  2. Desenhar o esqueleto das 12 ações.
  3. Mostrar a sequência de frames de 2 ações.
  4. Gerar a matriz de confusão.
  5. Gerar as curvas de Loss e PCK@5 por época (Figura 4, seção 4.3).
- **Ponto atual:** o professor rodou o v2 no PC dele e comentou que "a matriz não está mais zerada, mas classifica quase tudo como bend". Foi isso que motivou a reescrita.
- **Histórico completo com o Gemini:** 93 trocas, só texto e sem as imagens, em `docs/conversa-gemini.md`.

## O dataset (verificado nos arquivos)

- **Origem:** `Wi-Pose.rar` (1,5 GB). Extraído fica com 2,6 GB em `Wi-Pose/Train` (132.847 `.mat`) e `Wi-Pose/Test` (33.753 `.mat`). Os números batem com o artigo.
  - Para extrair, use `unrar x Wi-Pose.rar`. O `7z` desta máquina **não** abre esse RAR5 ("Unsupported Method").
- **Nomes dos arquivos:** `<ação>_<seq>-frame<NNN>.mat`. As ações são: `bend, circle, crouch, jump, pull, push, run, sitdown, standup, throw, walk, wave`. Atenção: é **sitdown/standup**, não sit/stand.
  - Cerca de 11 mil amostras por ação no treino e 2,7 a 2,9 mil no teste.
- **Divisão treino/teste:** feita por sequência. São 1.152 sequências no treino e 288 no teste, **sem sobreposição**, então não há vazamento.
- **Conteúdo de cada `.mat`** (lido com h5py):
  - `CSI`: shape `(3,3,30,5)`, float64, amplitude de 0 a 80 (média aprox. 18, desvio aprox. 11). O h5py inverte os eixos do MATLAB: o original é **5×30×3×3** (5 pacotes × 30 subportadoras × 3 antenas Tx × 3 antenas Rx). O correto é `h['CSI'][()].transpose(3,2,1,0).reshape(150,3,3)` (eq. 5 do artigo).
  - `SkeletonPoints`: shape `(1,54)`. Contém `[18 coordenadas verticais, 18 coordenadas horizontais, 18 confianças]`, em pixels (até ~615). Por isso os plots usam `x = linha 1` e `y = linha 0`.
  - Ordem dos pontos: Nose, Neck, RShoulder, RElbow, RWrist, LShoulder, LElbow, LWrist, RHip, RKnee, RAnkle, LHip, LKnee, LAnkle, REye, LEye, REar, LEar.
- **Caches:** `Wi-Pose/Train_cache.npz` e `Wi-Pose/Test_cache.npz`, com as chaves `csi (N,150,3,3)`, `esq (N,3,18)` e `rot (N,)`. São criados pela Célula 5 na primeira vez (aprox. 4 min) e já existem nesta máquina.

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
  - AMP (precisão mista) quando há CUDA.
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
| Classificação | não existe no artigo | cabeça extra | Pedido do professor (matriz de confusão). |

## O que foi validado e o que não foi

- **Validado nesta máquina** (sem GPU; CPU Intel, aprox. 0,8 s por passo com batch 8 e 2 camadas):
  - **Células 2, 3 e 4:** rodaram com os dados reais. O catálogo agora mostra as 12 ações; no v2 apareciam 10.
  - **Teste de fumaça com `scripts/teste_rapido.py`** (mesma lógica da Célula 5; 2 camadas, 4 mil amostras, 1 época, batch 8): L_pose caiu de 634 para 159. No teste, deu PCK@5 (eq. 12) = 0,059 e acurácia = 13,6%, contra 8,3% do chute.
- **Não validado:**
  - A Célula 5 do notebook rodando de ponta a ponta.
  - O caminho CUDA/AMP.
  - Treino longo. Um teste com 30 mil amostras e 4 épocas foi interrompido a pedido do usuário, porque levaria aprox. 2 h na CPU.

## Próximos passos

0. **Subir este repositório para o GitHub** (privado, nome `AICT-III-WiPose`). Ficou pendente em 12/11/2026 por dois motivos:
   - o token do `gh` nesta máquina expirou, então é preciso rodar `gh auth login -h github.com -p https -w`;
   - a rede em uso bloqueava o GitHub ("Não há rota para o host"; parecia Wi-Fi institucional).

   Depois do login, numa rede liberada: `gh repo create AICT-III-WiPose --private --source . --push`.
1. **Rodar o v3 numa GPU** (PC de casa ou do professor).
   - A primeira época imprime o tempo. Estimativa: aprox. 2 h para 50 épocas com 12 camadas.
   - Se estiver lento, use `N_CAMADAS = 8` ou `4` (o artigo compara essas quantidades).
2. **Comparar com a Figura 4:** a loss deve cair rápido e estabilizar, e o PCK@5 deve subir de aprox. 0,1 para aprox. 0,55.
3. **Se o PCK estagnar cedo:**
   - testar `LR_INICIAL` 1e-3 ou 2e-4;
   - testar `LAMBDA_CLS` 0,1 (menos competição com a pose);
   - conferir se `hist['loss_pose']` está caindo.
4. **Se a classificação ficar fraca:**
   - Lembrar que cada amostra tem só 50 ms de CSI (5 pacotes). Ações parecidas num único instante (bend/crouch, sitdown/standup) vão se confundir, e isso é esperado.
   - Uma melhoria possível seria classificar usando vários frames seguidos da mesma sequência.
5. **Levar ao professor:**
   - a lista de bugs acima;
   - a tabela de divergências do artigo;
   - as curvas, a tabela de PCK e a matriz de confusão.

## Ambiente

- **Esta máquina** (Linux, sem GPU): não há PyTorch no Python do sistema.
  - Para testes, use o venv do projeto antigo: `~/Documentos/AICT-I-WiPose/.venv/bin/python` (torch 2.14 CPU, h5py, sklearn, seaborn).
  - Exemplo: `CAMADAS=2 EPOCAS=1 NTREINO=4000 NTESTE=1000 ~/Documentos/AICT-I-WiPose/.venv/bin/python -I scripts/teste_rapido.py`
- **No PC com GPU:** precisa de torch com CUDA, h5py, numpy, matplotlib, seaborn e scikit-learn. O notebook espera a pasta `Wi-Pose/` ao lado dele (a Célula 2 procura `./Wi-Pose/Train`).

## Como retomar com o Claude

Abra o Claude Code nesta pasta (`~/Documentos/AICT-III-WiPose`). O `CLAUDE.md` é lido automaticamente e aponta para este arquivo. Para continuar com resultados novos, cole o log da Célula 5 e as figuras (curvas e matriz) na conversa.

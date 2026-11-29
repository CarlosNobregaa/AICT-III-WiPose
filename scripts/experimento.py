"""Experimentos para melhorar o CSI-Former (além do artigo).

Mesma base do notebook (SAM, perda eq. 9, PCK eq. 11-12), com opções para testar melhorias:
  --janela K        usa o CSI dos K frames mais recentes da mesma sequência (causal: t-K+1..t)
  --entrada linear  embedding linear (9*K -> 324) no lugar da interpolação bilinear
  --agenda cosseno  LR com cosseno (em vez dos degraus do artigo); --wd liga o weight decay (AdamW)
  --ema D           média móvel exponencial dos pesos (avaliação com os pesos EMA)
  --ruido S         ruído gaussiano no CSI normalizado durante o treino
  --escala_amp S    multiplica a amplitude bruta de cada amostra por exp(S*N(0,1)) no treino
  --perda huber|l1  no lugar de L2; --huber_beta em pixels
  --peso_diag W     peso extra da diagonal do SAM (as posições, que o PCK mede)

Seleção de modelo: --avaliacao val treina com as repetições 1-7 e avalia na 8. O teste oficial são as
repetições 9 e 10 dos mesmos blocos de 10, então a validação imita a divisão do dataset. O teste só
deve ser usado na configuração final (--avaliacao teste, treina com 1-8 e avalia uma vez, no fim).
No fim também mede a suavização temporal das previsões (causal e centrada).

Exemplo (GPU):
  python scripts/experimento.py --nome base --batch 64 --lr 1e-3 --epocas 15 --agenda cosseno
Teste do código sem GPU:
  python scripts/experimento.py --nome cpu --cpu --limite 12 --camadas 1 --epocas 1 --batch 32
Precisa dos caches Wi-Pose/*_cache.npz criados pelo notebook.
"""
import argparse, copy, json, math, os, re, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ACOES = ['bend', 'circle', 'crouch', 'jump', 'pull', 'push',
         'run', 'sitdown', 'standup', 'throw', 'walk', 'wave']
R_OMBRO, L_QUADRIL = 2, 11
ESCALA = 100.0
LIMIARES = (5, 10, 20, 30, 40, 50)
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


# ---------------- dados ----------------
def carregar(parte):
    """Dicionário com csi (N,150,9), esq (N,3,18), rot (N,), seq (id da sequência), frame e rep (1 a 10)."""
    d = np.load(os.path.join(RAIZ, 'Wi-Pose', f'{parte}_cache.npz'))
    csi, esq, rot = d['csi'], d['esq'], d['rot']
    nomes = sorted(f for f in os.listdir(os.path.join(RAIZ, 'Wi-Pose', parte)) if f.endswith('.mat'))
    assert len(nomes) == len(rot), 'cache e pasta não batem'
    partes = [re.fullmatch(r'([a-z]+)_(\d+)-frame(\d+)\.mat', n).groups() for n in nomes]
    assert all(ACOES[r] == p[0] for r, p in zip(rot, partes)), 'ordem do cache difere da pasta'
    num = np.array([int(p[1]) for p in partes])
    return dict(csi=csi.reshape(-1, 150, 9), esq=esq, rot=rot, seq=rot * 1000 + num,
                frame=np.array([int(p[2]) for p in partes]), rep=(num - 1) % 10 + 1)


def filtrar(d, mascara):
    return {k: v[mascara] for k, v in d.items()}


def limites_seq(seq):
    """Início e fim (exclusivo) da sequência de cada amostra; as amostras vêm ordenadas por sequência."""
    cortes = np.flatnonzero(np.r_[True, seq[1:] != seq[:-1]])
    fins = np.r_[cortes[1:], len(seq)]
    return np.repeat(cortes, fins - cortes), np.repeat(fins, fins - cortes)


def tabela_janela(seq, frame, K, passo):
    """Índices (N,K) dos frames t-(K-1)*passo .. t. Usa o número real do frame: se faltar um, pega o
    mais recente anterior a ele; antes do começo da sequência, repete o primeiro."""
    ini, fim = limites_seq(seq)
    tab = np.empty((len(seq), K), np.int64)
    for a in np.unique(ini):
        b = fim[a]
        f = frame[a:b]
        alvo = f[:, None] - np.arange(K)[::-1] * passo
        tab[a:b] = a + np.maximum(np.searchsorted(f, alvo, side='right') - 1, 0)
    return tab


def suavizar(v, seq, frame, antes, depois):
    """Média de v (N,...) nos frames t-antes .. t+depois que existirem na mesma sequência."""
    ini, fim = limites_seq(seq)
    plano = v.reshape(len(v), -1).astype(np.float64)
    out = np.empty_like(plano)
    for a in np.unique(ini):
        b = fim[a]
        f = frame[a:b]
        soma = np.vstack([np.zeros((1, plano.shape[1])), np.cumsum(plano[a:b], 0)])
        e = np.searchsorted(f, f - antes, side='left')
        d = np.searchsorted(f, f + depois, side='right')
        out[a:b] = (soma[d] - soma[e]) / (d - e)[:, None]
    return out.reshape(v.shape)


# ---------------- SAM e perda ----------------
def montar_sam(esq):
    p, c = esq[:, :2], esq[:, 2]
    pi = p.unsqueeze(-1).expand(-1, -1, -1, 18)
    pj = p.unsqueeze(-2).expand(-1, -1, 18, -1)
    olho = torch.eye(18, dtype=torch.bool, device=esq.device)
    G = torch.where(olho, pi, pi - pj)
    C = torch.where(olho, c.unsqueeze(-1).expand(-1, -1, 18), c.unsqueeze(-1) * c.unsqueeze(-2))
    return G, C


def perda_pose(S, esq, tipo='l2', peso_diag=1.0, beta_px=20.0):
    G, C = montar_sam(esq)
    if peso_diag != 1.0:
        C = C * (1 + (peso_diag - 1) * torch.eye(18, device=C.device))
    S = S.float()
    if tipo == 'huber':
        erro = F.smooth_l1_loss(S, G, reduction='none', beta=beta_px / ESCALA).sum(1)
    elif tipo == 'l1':
        erro = (S - G).abs().sum(1)
    else:
        erro = ((S - G) ** 2).sum(1)
    return (C * erro).sum((1, 2)).mean()


def escalar_amplitude(x, s, m_d):
    """Equivale a multiplicar o CSI bruto por s antes da normalização. x (B,150,9K), s (B,1,1), m_d (1,150,1)."""
    return s * x + (s - 1) * m_d


# ---------------- modelo ----------------
class CSIFormerV4(nn.Module):
    def __init__(self, entrada='bilinear', janela=1, camadas=12, cabecas=6, dim_ff=1024, dropout=0.1):
        super().__init__()
        assert entrada == 'linear' or janela == 1, 'bilinear só com janela 1'
        self.entrada = entrada
        if entrada == 'linear':
            self.emb = nn.Linear(9 * janela, 324)
        self.pos = nn.Parameter(torch.zeros(1, 150, 324))
        camada = nn.TransformerEncoderLayer(324, cabecas, dim_ff, dropout, batch_first=True,
                                            norm_first=True, activation='gelu')
        self.extrator = nn.TransformerEncoder(camada, camadas, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(324)
        self.dec1 = nn.Conv2d(150, 32, 3, padding=1)
        self.bn = nn.BatchNorm2d(32)
        self.dec2 = nn.Conv2d(32, 2, 1)
        self.cls = nn.Sequential(nn.LayerNorm(324), nn.Linear(324, 128), nn.GELU(),
                                 nn.Dropout(dropout), nn.Linear(128, 12))

    def forward(self, x):                      # x: (B,150,9K)
        B = x.size(0)
        if self.entrada == 'bilinear':
            x = F.interpolate(x.reshape(B, 150, 3, 3), size=(18, 18), mode='bilinear',
                              align_corners=True).reshape(B, 150, 324)
        else:
            x = self.emb(x)
        t = self.norm(self.extrator(x + self.pos))
        S = self.dec2(F.relu(self.bn(self.dec1(t.reshape(B, 150, 18, 18)))))
        return S, self.cls(t.mean(1))


def pose_do_sam(S):
    return torch.diagonal(S.float(), dim1=-2, dim2=-1) * ESCALA


# ---------------- avaliação ----------------
@torch.no_grad()
def prever(model, X, idx):
    """Poses (N,2,18) em pixels e log-probabilidades (N,12)."""
    model.eval()
    poses, logp = [], []
    for k in range(0, len(idx), 256):
        i = idx[k:k + 256]
        x = X[i].permute(0, 2, 1, 3).reshape(len(i), 150, -1)
        with torch.autocast(X.device.type, dtype=torch.bfloat16, enabled=X.device.type == 'cuda'):
            S, lg = model(x)
        poses.append(pose_do_sam(S).cpu())
        logp.append(F.log_softmax(lg.float(), 1).cpu())
    model.train()
    return torch.cat(poses).numpy(), torch.cat(logp).numpy()


def metricas(pose, logp, esq, rot, limiares=LIMIARES):
    """PCK eq. 12 por ponto (todos os pontos, como no artigo), PCK só em pontos com c >= 0,1, e acurácia."""
    gt, vis = esq[:, :2], esq[:, 2] >= 0.1
    td = np.maximum(np.linalg.norm(gt[:, :, R_OMBRO] - gt[:, :, L_QUADRIL], axis=1), 1.0)
    d2 = ((pose - gt) ** 2).sum(1) / td[:, None]
    ok = np.stack([d2 <= a for a in limiares])
    return dict(pck=ok.mean(1).tolist(), pck_media=ok.mean((1, 2)).tolist(),
                pck_vis=[float(o[vis].mean()) for o in ok], acc=float((logp.argmax(1) == rot).mean()))


# ---------------- treino ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--nome', required=True)
    ap.add_argument('--camadas', type=int, default=12)
    ap.add_argument('--dim_ff', type=int, default=1024)
    ap.add_argument('--dropout', type=float, default=0.1)
    ap.add_argument('--epocas', type=int, default=50)
    ap.add_argument('--batch', type=int, default=8)
    ap.add_argument('--lr', type=float, default=5e-4)
    ap.add_argument('--wd', type=float, default=0.0)
    ap.add_argument('--agenda', choices=['artigo', 'cosseno'], default='artigo')
    ap.add_argument('--warmup', type=int, default=1000)
    ap.add_argument('--janela', type=int, default=1)
    ap.add_argument('--passo_janela', type=int, default=1)
    ap.add_argument('--entrada', choices=['bilinear', 'linear'], default='bilinear')
    ap.add_argument('--perda', choices=['l2', 'l1', 'huber'], default='l2')
    ap.add_argument('--huber_beta', type=float, default=20.0, help='em pixels')
    ap.add_argument('--peso_diag', type=float, default=1.0)
    ap.add_argument('--lambda_cls', type=float, default=1.0)
    ap.add_argument('--ema', type=float, default=0.0)
    ap.add_argument('--ruido', type=float, default=0.0)
    ap.add_argument('--escala_amp', type=float, default=0.0)
    ap.add_argument('--avaliacao', choices=['val', 'teste'], default='val')
    ap.add_argument('--semente', type=int, default=0)
    ap.add_argument('--cpu', action='store_true', help='só para testar o código')
    ap.add_argument('--limite', type=int, default=0, help='usa só N sequências por conjunto (teste do código)')
    cfg = ap.parse_args()
    if not cfg.cpu and not torch.cuda.is_available():
        ap.error('sem GPU; use --cpu apenas para testar o código')
    print(vars(cfg), flush=True)
    torch.manual_seed(cfg.semente)
    dev = torch.device('cpu' if cfg.cpu else 'cuda')
    usar_grafo = dev.type == 'cuda'

    tr = carregar('Train')
    if cfg.avaliacao == 'val':
        av, tr = filtrar(tr, tr['rep'] == 8), filtrar(tr, tr['rep'] <= 7)
    else:
        av = carregar('Test')
    if cfg.limite:
        def reduzir(d):
            escolhidas = np.random.default_rng(0).permutation(np.unique(d['seq']))[:cfg.limite]
            return filtrar(d, np.isin(d['seq'], escolhidas))
        tr, av = reduzir(tr), reduzir(av)
    print(f"treino {len(tr['rot'])} | avaliação ({cfg.avaliacao}) {len(av['rot'])}", flush=True)

    def para(a, dt=torch.float32):
        return torch.as_tensor(a, dtype=dt).to(dev)
    media = tr['csi'].mean((0, 2), keepdims=True)          # por canal (150), como no notebook
    desvio = tr['csi'].std((0, 2), keepdims=True) + 1e-6
    Xtr, Xa = para((tr['csi'] - media) / desvio), para((av['csi'] - media) / desvio)
    m_d = para(media / desvio)
    Etr_n = para(tr['esq']).clone()
    Etr_n[:, :2] /= ESCALA
    Ytr = para(tr['rot'], torch.long)
    idx_tr = para(tabela_janela(tr['seq'], tr['frame'], cfg.janela, cfg.passo_janela), torch.long)
    idx_a = para(tabela_janela(av['seq'], av['frame'], cfg.janela, cfg.passo_janela), torch.long)

    model = CSIFormerV4(cfg.entrada, cfg.janela, cfg.camadas, 6, cfg.dim_ff, cfg.dropout).to(dev)
    print(f'parâmetros: {sum(p.numel() for p in model.parameters())/1e6:.1f} M', flush=True)
    modelo_ema = copy.deepcopy(model).requires_grad_(False) if cfg.ema > 0 else None
    CE = nn.CrossEntropyLoss()
    B = cfg.batch
    passos_ep = len(Ytr) // B
    total = passos_ep * cfg.epocas

    def fator(passo):
        aq = min(1.0, (passo + 1) / cfg.warmup)
        if cfg.agenda == 'artigo':             # degraus nas épocas 10, 20 e 35 de 50, na mesma proporção
            ep = passo // passos_ep
            return aq * 0.5 ** sum(ep >= m * cfg.epocas / 50 for m in (10, 20, 35))
        return aq * (0.01 + 0.99 * 0.5 * (1 + math.cos(math.pi * passo / total)))

    lr_t = torch.tensor(0.0, device=dev)
    # weight decay só nas matrizes (não em bias, normalizações e embedding posicional)
    com = [p for n, p in model.named_parameters() if p.ndim >= 2 and n != 'pos']
    sem = [p for n, p in model.named_parameters() if p.ndim < 2 or n == 'pos']
    opt = torch.optim.AdamW([dict(params=com, weight_decay=cfg.wd, lr=lr_t),
                             dict(params=sem, weight_decay=0.0, lr=lr_t)], lr=lr_t, capturable=usar_grafo)
    assert all(g['lr'] is lr_t for g in opt.param_groups)     # o fill_ abaixo precisa valer para os dois grupos
    sx = torch.zeros(B, 150, 9 * cfg.janela, device=dev)
    se = torch.zeros(B, 3, 18, device=dev)
    sy = torch.zeros(B, dtype=torch.long, device=dev)

    def passo_treino():
        opt.zero_grad(set_to_none=False)
        x = sx
        if cfg.escala_amp > 0:
            x = escalar_amplitude(x, torch.exp(cfg.escala_amp * torch.randn(B, 1, 1, device=dev)), m_d)
        if cfg.ruido > 0:
            x = x + cfg.ruido * torch.randn_like(x)
        with torch.autocast(dev.type, dtype=torch.bfloat16, cache_enabled=False, enabled=usar_grafo):
            S, lg = model(x)
            lc = CE(lg.float(), sy)
        lp = perda_pose(S, se, cfg.perda, cfg.peso_diag, cfg.huber_beta)
        (lp + cfg.lambda_cls * lc).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()
        return lp.detach(), lc.detach()

    def carregar_batch(b):
        sx.copy_(Xtr[idx_tr[b]].permute(0, 2, 1, 3).reshape(B, 150, -1))
        se.copy_(Etr_n[b])
        sy.copy_(Ytr[b])

    if usar_grafo:
        st = torch.cuda.Stream()
        st.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(st):                     # aquecimento com LR = 0, exigido pela captura
            for k in range(3):
                carregar_batch(torch.arange(k * B, (k + 1) * B, device=dev))
                passo_treino()
        torch.cuda.current_stream().wait_stream(st)
        grafo = torch.cuda.CUDAGraph()
        with torch.cuda.graph(grafo):
            lp_g, lc_g = passo_treino()
        for estado in opt.state.values():
            for v in estado.values():
                v.zero_()
    if modelo_ema is not None:
        modelo_ema.load_state_dict(model.state_dict())
        p_ema, p_mod = list(modelo_ema.parameters()), [p.detach() for p in model.parameters()]

    hist = {'cfg': vars(cfg), 'loss_pose': [], 'loss_cls': [], 'pck5': [], 'pck5_vis': [], 'acc': [], 'seg': []}
    pasta = os.path.join(RAIZ, 'Modelos_CSIFormer', 'exp')
    os.makedirs(pasta, exist_ok=True)

    def salvar():
        with open(os.path.join(pasta, f'{cfg.nome}.json'), 'w') as f:
            json.dump(hist, f)

    passo = 0
    m_av = modelo_ema if modelo_ema is not None else model
    for ep in range(cfg.epocas):
        t0 = time.time()
        model.train()
        perm = torch.randperm(len(Ytr), device=dev)
        sp = torch.zeros((), device=dev)
        sc = torch.zeros((), device=dev)
        for k in range(passos_ep):
            lr_t.fill_(cfg.lr * fator(passo))
            carregar_batch(perm[k * B:(k + 1) * B])
            if usar_grafo:
                grafo.replay()
            else:
                lp_g, lc_g = passo_treino()
            sp += lp_g
            sc += lc_g
            if modelo_ema is not None:
                d = min(cfg.ema, (1 + passo) / (10 + passo))
                torch._foreach_lerp_(p_ema, p_mod, 1 - d)
            passo += 1
        if modelo_ema is not None:
            for be, bm in zip(modelo_ema.buffers(), model.buffers()):
                be.copy_(bm)
        hist['loss_pose'].append(sp.item() / passos_ep)
        hist['loss_cls'].append(sc.item() / passos_ep)
        txt = f'ep {ep+1:2d}/{cfg.epocas} L_pose {hist["loss_pose"][-1]:.2f} L_cls {hist["loss_cls"][-1]:.3f}'
        if cfg.avaliacao == 'val':                      # o teste só é avaliado uma vez, no fim
            m = metricas(*prever(m_av, Xa, idx_a), av['esq'], av['rot'], (5,))
            hist['pck5'].append(m['pck_media'][0])
            hist['pck5_vis'].append(m['pck_vis'][0])
            hist['acc'].append(m['acc'])
            txt += f' | PCK@5 {m["pck_media"][0]:.4f} (visíveis {m["pck_vis"][0]:.4f}) acc {m["acc"]:.3f}'
        hist['seg'].append(time.time() - t0)
        print(f'{txt} | {hist["seg"][-1]:.0f}s', flush=True)
        salvar()

    # final: pesos da última época, sem e com suavização temporal (a largura se escolhe na validação)
    pose, logp = prever(m_av, Xa, idx_a)
    hist['final'] = {}
    for nome, antes, depois in (('sem', 0, 0), ('causal3', 2, 0), ('causal5', 4, 0), ('causal9', 8, 0),
                                ('centrada3', 1, 1), ('centrada5', 2, 2), ('centrada9', 4, 4)):
        m = metricas(suavizar(pose, av['seq'], av['frame'], antes, depois),
                     suavizar(logp, av['seq'], av['frame'], antes, depois), av['esq'], av['rot'])
        hist['final'][nome] = m
        print(f'FINAL {nome:<10}' + ' '.join(f'PCK@{a}={v:.4f}' for a, v in zip(LIMIARES, m['pck_media']))
              + f' | visíveis@5={m["pck_vis"][0]:.4f} acc={m["acc"]:.4f}', flush=True)
    salvar()
    np.savez(os.path.join(pasta, f'{cfg.nome}_pred.npz'), pose=pose, logp=logp)      # para ensemble
    torch.save({'modelo': m_av.state_dict(), 'cfg': vars(cfg), 'media': media, 'desvio': desvio},
               os.path.join(pasta, f'{cfg.nome}.pt'))


if __name__ == '__main__':
    main()

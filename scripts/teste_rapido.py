"""Teste rápido do CSI-Former na CPU, com um subconjunto dos dados.

Mesma lógica da Célula 5 do notebook (SAM, perda eq. 9, PCK eq. 11-12), mas configurável
por variáveis de ambiente para rodar em poucos minutos. Precisa dos caches Wi-Pose/*_cache.npz,
que a Célula 5 do notebook cria na primeira execução.

Exemplo (a partir da raiz do repositório):
    CAMADAS=2 EPOCAS=1 NTREINO=4000 NTESTE=1000 python scripts/teste_rapido.py
Variáveis: CAMADAS, EPOCAS, BATCH, LR, NTREINO, NTESTE, LCLS (peso da classificação), WARMUP.
"""
import os, time, math, json, sys
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ACOES = ['bend', 'circle', 'crouch', 'jump', 'pull', 'push',
         'run', 'sitdown', 'standup', 'throw', 'walk', 'wave']
ESCALA = 100.0          # coordenadas em pixels / 100 -> valores na faixa 0..6
R_OMBRO, L_QUADRIL = 2, 11

# ---------------- SAM (eq. 2-3) ----------------
def montar_sam(esq):
    """esq: (B,3,18) em unidades normalizadas -> G (B,2,18,18) e pesos C (B,18,18)."""
    p = esq[:, :2]                                  # (B,2,18)
    c = esq[:, 2]                                   # (B,18)
    pi = p.unsqueeze(-1).expand(-1, -1, -1, 18)     # p_i em [i,j]
    pj = p.unsqueeze(-2).expand(-1, -1, 18, -1)     # p_j em [i,j]
    olho = torch.eye(18, dtype=torch.bool, device=esq.device)
    G = torch.where(olho, pi, pi - pj)              # diag: p_i ; fora: p_i - p_j
    C = c.unsqueeze(-1) * c.unsqueeze(-2)           # c_i * c_j
    C = torch.where(olho, c.unsqueeze(-1).expand(-1, -1, 18), C)  # diag: c_i
    return G, C

class PerdaCSIFormer(nn.Module):
    """Eq. 9 aplicada ao SAM inteiro (eq. 8): soma_ij c'_ij * (|Sx-Gx|^2 + |Sy-Gy|^2). Confiança só pondera."""
    def forward(self, S, esq):
        G, C = montar_sam(esq)
        erro = ((S - G) ** 2).sum(1)                 # (B,18,18)
        return (C * erro).sum((1, 2)).mean()

# ---------------- Modelo (seção 3.4) ----------------
class CSIFormer(nn.Module):
    def __init__(self, n_camadas=12, n_cabecas=6, dim_ff=1024, dropout=0.1, n_classes=12):
        super().__init__()
        self.pos = nn.Parameter(torch.zeros(1, 150, 324))
        camada = nn.TransformerEncoderLayer(324, n_cabecas, dim_ff, dropout, batch_first=True,
                                            norm_first=True, activation='gelu')
        self.extrator = nn.TransformerEncoder(camada, n_camadas, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(324)
        self.dec1 = nn.Conv2d(150, 32, 3, padding=1)
        self.bn = nn.BatchNorm2d(32)
        self.dec2 = nn.Conv2d(32, 2, 1)
        self.cls = nn.Sequential(nn.LayerNorm(324), nn.Linear(324, 128), nn.GELU(), nn.Dropout(dropout),
                                 nn.Linear(128, n_classes))

    def forward(self, x):                            # x: (B,150,3,3) já normalizado
        B = x.size(0)
        x = F.interpolate(x, size=(18, 18), mode='bilinear', align_corners=True)   # eq. 6
        t = self.extrator(x.reshape(B, 150, 324) + self.pos)                        # eq. 7
        t = self.norm(t)
        f = t.reshape(B, 150, 18, 18)
        S = self.dec2(F.relu(self.bn(self.dec1(f))))                                # eq. 8
        logits = self.cls(t.mean(1))
        return S, logits

def pose_do_sam(S):
    return torch.diagonal(S, dim1=-2, dim2=-1)       # (B,2,18)

def pck(S, esq_px, limiares=(5,), modo='artigo'):
    """Retorna acertos (len(limiares),B,18). esq_px em pixels."""
    pred = pose_do_sam(S) * ESCALA
    gt = esq_px[:, :2]
    td = (gt[:, :, R_OMBRO] - gt[:, :, L_QUADRIL]).norm(dim=1).clamp_min(1.0)    # eq. 11
    d = (pred - gt).norm(dim=1)                                                   # (B,18)
    out = []
    for a in limiares:
        if modo == 'artigo':
            out.append((d ** 2 / td[:, None]) <= a)                               # eq. 12 literal
        else:
            out.append((d / td[:, None]) <= a / 100)                              # convenção usual
    return torch.stack(out)

# ---------------- Treino ----------------
def main():
    cfg = dict(camadas=int(os.environ.get('CAMADAS', 2)), epocas=int(os.environ.get('EPOCAS', 3)),
               batch=int(os.environ.get('BATCH', 8)), lr=float(os.environ.get('LR', 5e-4)),
               n_treino=int(os.environ.get('NTREINO', 20000)), n_teste=int(os.environ.get('NTESTE', 5000)),
               lambda_cls=float(os.environ.get('LCLS', 1.0)), warmup=int(os.environ.get('WARMUP', 500)))
    print(cfg, flush=True)
    torch.manual_seed(0); np.random.seed(0)
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Wi-Pose')
    tr = np.load(f'{base}/Train_cache.npz'); te = np.load(f'{base}/Test_cache.npz')
    rng = np.random.default_rng(0)
    itr = rng.choice(len(tr['rot']), min(cfg['n_treino'], len(tr['rot'])), replace=False)
    ite = rng.choice(len(te['rot']), min(cfg['n_teste'], len(te['rot'])), replace=False)
    Xtr, Etr, Ytr = tr['csi'][itr], tr['esq'][itr], tr['rot'][itr]
    Xte, Ete, Yte = te['csi'][ite], te['esq'][ite], te['rot'][ite]
    media = Xtr.mean((0, 2, 3), keepdims=True); desvio = Xtr.std((0, 2, 3), keepdims=True) + 1e-6
    norm = lambda X: torch.from_numpy((X - media) / desvio)
    Xtr, Xte = norm(Xtr), norm(Xte)
    Etr_n = torch.from_numpy(Etr.copy()); Etr_n[:, :2] /= ESCALA
    Ete_px = torch.from_numpy(Ete); Ytr = torch.from_numpy(Ytr); Yte = torch.from_numpy(Yte)

    model = CSIFormer(n_camadas=cfg['camadas'])
    print('parâmetros:', sum(p.numel() for p in model.parameters()))
    perda_pose, perda_cls = PerdaCSIFormer(), nn.CrossEntropyLoss()
    opt = torch.optim.Adam(model.parameters(), lr=cfg['lr'])
    passos_ep = math.ceil(len(Ytr) / cfg['batch'])
    def fator(passo):
        ep = passo // passos_ep
        f = 0.5 ** sum(ep >= m for m in (10, 20, 35))
        return f * min(1.0, (passo + 1) / cfg['warmup'])
    sched = torch.optim.lr_scheduler.LambdaLR(opt, fator)
    for ep in range(cfg['epocas']):
        model.train(); t0 = time.time(); perm = torch.randperm(len(Ytr)); sp = sc = 0.0; n = 0
        for k in range(passos_ep):
            b = perm[k*cfg['batch']:(k+1)*cfg['batch']]
            S, lg = model(Xtr[b])
            lp = perda_pose(S, Etr_n[b]); lc = perda_cls(lg, Ytr[b])
            loss = lp + cfg['lambda_cls'] * lc
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step(); sched.step()
            sp += lp.item(); sc += lc.item(); n += 1
            if k % 500 == 0: print(f'  ep{ep+1} passo {k}/{passos_ep} Lpose={sp/n:.2f} Lcls={sc/n:.3f}', flush=True)
        model.eval(); ac5 = ac5c = acc = 0; tot = 0
        with torch.no_grad():
            for k in range(0, len(Yte), 256):
                S, lg = model(Xte[k:k+256])
                ac5 += pck(S, Ete_px[k:k+256], (5,), 'artigo').float().sum().item()
                ac5c += pck(S, Ete_px[k:k+256], (5,), 'conv').float().sum().item()
                acc += (lg.argmax(1) == Yte[k:k+256]).sum().item(); tot += len(lg)
        print(f'>>> ep{ep+1} Lpose={sp/n:.2f} Lcls={sc/n:.3f} | teste PCK@5(eq12)={ac5/tot/18:.3f} '
              f'PCK@5(conv)={ac5c/tot/18:.3f} acc={acc/tot:.3f} | {time.time()-t0:.0f}s', flush=True)

if __name__ == '__main__':
    main()

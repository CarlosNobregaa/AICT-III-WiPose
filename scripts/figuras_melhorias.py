"""Gera as figuras de docs/melhorias.md (versões clara e escura, para os dois temas do GitHub).

Precisa dos caches Wi-Pose/*_cache.npz e de Modelos_CSIFormer/exp/final_s0_pred.npz (treino final). Roda na CPU.
  python scripts/figuras_melhorias.py
"""
import json, os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import experimento as e

DOCS = os.path.join(e.RAIZ, 'docs')
SAIDA = os.path.join(DOCS, 'figuras', 'melhorias')
PONTOS = ('Nose Neck RShoulder RElbow RWrist LShoulder LElbow LWrist RHip RKnee RAnkle LHip LKnee LAnkle '
          'REye LEye REar LEar').split()
ARTIGO = (0.5505, 0.6445, 0.7329, 0.7831, 0.8172, 0.8417)      # Tabela 2
V3 = (0.5553, 0.6588, 0.7469, 0.7924, 0.8229, 0.8467)          # docs/resultados.md
ARTIGO_PONTOS = (0.5615, 0.5910, 0.5787, 0.4387, 0.3534, 0.5432, 0.4484, 0.4041, 0.6171, 0.7093, 0.7422,
                 0.6050, 0.6674, 0.6904, 0.5918, 0.5240, 0.6027, 0.2391)
OSSOS = [(0, 1), (1, 8), (1, 11), (0, 14), (14, 16), (0, 15), (15, 17), (1, 2), (2, 3), (3, 4),
         (1, 5), (5, 6), (6, 7), (8, 9), (9, 10), (11, 12), (12, 13)]
TEMAS = {'claro': dict(fundo='#ffffff', tinta='#191919', tinta2='#666666', grade='#e4e4e4',
                       novo='#257de0', rep='#f47230', artigo='#00b894', neutro='#b9b9b9', seq=['#ffffff', '#cce3fd', '#338ced', '#0e3d7e']),
         'escuro': dict(fundo='#191919', tinta='#efefef', tinta2='#9c9c9c', grade='#333333',
                        novo='#338ced', rep='#e76624', artigo='#00a888', neutro='#6b6b6b', seq=['#191919', '#0e3d7e', '#338ced', '#cce3fd'])}


def v(x, n=3):
    return f'{x:.{n}f}'.replace('.', ',')


def limpar(ax, t):
    ax.set_facecolor(t['fundo'])
    for lado in ('top', 'right', 'left'):
        ax.spines[lado].set_visible(False)
    ax.spines['bottom'].set_color(t['grade'])
    ax.tick_params(colors=t['tinta2'], length=0)
    ax.set_axisbelow(True)


def titulo(fig, t, texto, sub):
    h = fig.get_figheight()
    fig.text(0.02, 1 - 0.12 / h, texto, color=t['tinta'], fontsize=14, weight='bold', va='top')
    fig.text(0.02, 1 - 0.42 / h, sub, color=t['tinta2'], fontsize=10, va='top')


def salvar(fig, nome, tema):
    fig.savefig(os.path.join(SAIDA, f'{nome}_{tema}.png'), dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)


def fig_limiares(t, tema, final):
    fig = plt.figure(figsize=(8.5, 4.8), facecolor=t['fundo'])
    ax = fig.add_axes([0.08, 0.14, 0.74, 0.64])
    limpar(ax, t)
    ax.grid(axis='y', color=t['grade'], lw=0.8)
    x = np.arange(6)
    for nome, y, cor in (('Artigo', ARTIGO, t['artigo']), ('Nossa reprodução', V3, t['rep']), ('Com melhorias', final, t['novo'])):
        ax.plot(x, y, color=cor, lw=2, marker='o', ms=8, mec=t['fundo'], mew=2, label=nome, solid_capstyle='round')
    ax.annotate(v(final[0], 4), (0, final[0]), (0, 10), textcoords='offset points', ha='center', color=t['tinta'], weight='bold')
    ax.annotate(v(ARTIGO[0], 4), (0, ARTIGO[0]), (0, -18), textcoords='offset points', ha='center', color=t['tinta'])
    ax.annotate(v(final[-1], 4) + '  Com melhorias', (5, final[-1]), (10, 0), textcoords='offset points', va='center', color=t['tinta'], weight='bold', annotation_clip=False)
    ax.annotate(v(V3[-1], 4) + '  Reprodução', (5, V3[-1]), (10, 5), textcoords='offset points', va='center', color=t['tinta'], annotation_clip=False)
    ax.annotate(v(ARTIGO[-1], 4) + '  Artigo', (5, ARTIGO[-1]), (10, -9), textcoords='offset points', va='center', color=t['tinta'], annotation_clip=False)
    ax.set_xticks(x, [f'PCK@{a}' for a in e.LIMIARES])
    ax.set_ylim(0.5, 0.96)
    ax.set_yticks([0.5, 0.6, 0.7, 0.8, 0.9], ['0,5', '0,6', '0,7', '0,8', '0,9'])
    fig.legend(*ax.get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(0.06, 0.88), ncol=3, frameon=False, labelcolor=t['tinta2'])
    titulo(fig, t, 'Acertos em todos os limiares do PCK', 'Média dos 18 pontos no teste. O eixo começa em 0,5.')
    salvar(fig, 'pck_limiares', tema)


def fig_pontos(t, tema, pontos):
    ordem = np.argsort(pontos)
    fig = plt.figure(figsize=(8.5, 7.2), facecolor=t['fundo'])
    ax = fig.add_axes([0.13, 0.07, 0.82, 0.79])
    limpar(ax, t)
    ax.grid(axis='x', color=t['grade'], lw=0.8)
    art, novo = np.array(ARTIGO_PONTOS)[ordem], np.array(pontos)[ordem]
    y = np.arange(18)
    ax.hlines(y, art, novo, color=t['neutro'], lw=2)
    ax.scatter(art, y, s=75, color=t['artigo'], ec=t['fundo'], lw=1.5, zorder=3, label='Artigo')
    ax.scatter(novo, y, s=75, color=t['novo'], ec=t['fundo'], lw=1.5, zorder=3, label='Com melhorias')
    for k in y:
        ax.annotate('+' + v(novo[k] - art[k]), (novo[k], k), (9, 0), textcoords='offset points', va='center', color=t['tinta'], fontsize=9)
    ax.set_yticks(y, [PONTOS[i] for i in ordem])
    ax.tick_params(axis='y', colors=t['tinta'])
    ax.set_xlim(0.2, 0.95)
    ax.set_xticks([0.2, 0.4, 0.6, 0.8], ['0,2', '0,4', '0,6', '0,8'])
    fig.legend(*ax.get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(0.12, 0.92), ncol=2, frameon=False, labelcolor=t['tinta2'])
    titulo(fig, t, 'Os 18 pontos melhoraram', 'PCK@5 no teste por ponto. O número é o ganho sobre o artigo.')
    salvar(fig, 'pck_por_ponto', tema)


def fig_ablacao(t, tema, val):
    fig = plt.figure(figsize=(8.5, 3.7), facecolor=t['fundo'])
    ax = fig.add_axes([0.26, 0.04, 0.66, 0.75])
    limpar(ax, t)
    ax.spines['bottom'].set_visible(False)
    nomes = ['Baseline', 'Diagonal com peso 10', 'Regularização', 'Janela de 9 frames', 'Janela + regularização', '+ suavização causal de 9']
    chaves = [('v_base', 'sem'), ('v_diag10', 'sem'), ('v_reg', 'sem'), ('v_jan9', 'sem'), ('v_comb', 'sem'), ('v_comb', 'causal9')]
    y = [val[n]['final'][s]['pck_media'][0] for n, s in chaves]
    ax.barh(range(6), y, height=0.5, color=[t['neutro']] * 2 + [t['novo']] * 4)
    for k, valor in enumerate(y):
        d = valor - y[0]
        texto = v(valor) + ('' if k == 0 else f'   (+{v(d)})' if d >= 0.0005 else '   (sem ganho)')
        ax.annotate(texto, (valor, k), (6, 0), textcoords='offset points', va='center', color=t['tinta'], fontsize=9.5)
    ax.set_yticks(range(6), nomes)
    ax.tick_params(axis='y', colors=t['tinta'])
    ax.invert_yaxis()
    ax.set_xlim(0, 0.8)
    ax.set_xticks([])
    titulo(fig, t, 'O que cada mudança rendeu', 'PCK@5 na validação (repetição 8). Em azul, o que entrou no modelo final.')
    salvar(fig, 'ablacao', tema)


def fig_confusao(t, tema, C):
    R = C / C.sum(1, keepdims=True)
    fig = plt.figure(figsize=(8.5, 8.2), facecolor=t['fundo'])
    ax = fig.add_axes([0.12, 0.09, 0.85, 0.80])
    ax.imshow(R, cmap=LinearSegmentedColormap.from_list('s', t['seq']), vmin=0, vmax=1)
    for i in range(12):
        for j in range(12):
            if R[i, j] >= 0.005:
                cor = '#ffffff' if R[i, j] > 0.45 else '#191919'
                if tema == 'escuro':
                    cor = '#191919' if R[i, j] > 0.45 else '#efefef'
                ax.text(j, i, f'{100 * R[i, j]:.0f}', ha='center', va='center', color=cor, fontsize=10)
    ax.set_xticks(range(12), e.ACOES, rotation=35, ha='right')
    ax.set_yticks(range(12), e.ACOES)
    ax.tick_params(colors=t['tinta'], length=0)
    ax.set_xticks(np.arange(-.5, 12), minor=True)
    ax.set_yticks(np.arange(-.5, 12), minor=True)
    ax.grid(which='minor', color=t['fundo'], lw=2)
    ax.tick_params(which='minor', length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel('ação prevista', color=t['tinta2'])
    ax.set_ylabel('ação real', color=t['tinta2'])
    titulo(fig, t, f'Classificação das 12 ações: {v(100 * np.trace(C) / C.sum(), 1)}% de acerto',
           'Cada linha soma 100%. Teste, com suavização causal de 9 frames. Células abaixo de 0,5% ficam vazias.')
    salvar(fig, 'confusao', tema)


def fig_esqueletos(t, tema, d, pose):
    rng = np.random.default_rng(0)                         # sorteio fixo, sem escolher os melhores
    fig, eixos = plt.subplots(2, 6, figsize=(12, 6.4), facecolor=t['fundo'])
    fig.subplots_adjust(left=0.02, right=0.98, top=0.80, bottom=0.02, hspace=0.18, wspace=0.08)
    for a, ax in enumerate(eixos.ravel()):
        i = rng.choice(np.flatnonzero(d['rot'] == a))
        vis = d['esq'][i, 2] >= 0.1
        for p, cor, larg in ((d['esq'][i, :2], t['artigo'], 2.5), (pose[i], t['novo'], 2)):
            for m, n in OSSOS:
                if vis[m] and vis[n]:
                    ax.plot(p[1, [m, n]], p[0, [m, n]], color=cor, lw=larg, solid_capstyle='round')
            ax.scatter(p[1, vis], p[0, vis], s=14, color=cor, zorder=3)
        ax.set_title(e.ACOES[a], color=t['tinta'], fontsize=11)
        ax.set_aspect('equal', adjustable='datalim')
        ax.invert_yaxis()
        ax.axis('off')
    h = [plt.Line2D([], [], color=t['artigo'], lw=2.5), plt.Line2D([], [], color=t['novo'], lw=2)]
    fig.legend(h, ['Anotação (câmera)', 'Previsto só pelo Wi-Fi'], loc='upper left', bbox_to_anchor=(0.01, 0.91), ncol=2, frameon=False, labelcolor=t['tinta2'])
    titulo(fig, t, 'Pose estimada apenas pelo sinal de Wi-Fi', 'Uma amostra do teste por ação, sorteada. Só pontos com confiança de pelo menos 0,1.')
    salvar(fig, 'esqueletos', tema)


def main():
    os.makedirs(SAIDA, exist_ok=True)
    plt.rcParams['font.family'] = ['Segoe UI', 'DejaVu Sans']
    val = {}
    for n in ('v_base', 'v_jan9', 'v_reg', 'v_diag10', 'v_comb', 'final_s0'):
        with open(os.path.join(DOCS, 'experimentos', n + '.json')) as f:
            val[n] = json.load(f)
    final = val['final_s0']['final']['causal9']
    d = e.carregar('Test')
    z = np.load(os.path.join(e.RAIZ, 'Modelos_CSIFormer', 'exp', 'final_s0_pred.npz'))
    pose = e.suavizar(z['pose'], d['seq'], d['frame'], 8, 0)
    logp = e.suavizar(z['logp'], d['seq'], d['frame'], 8, 0)
    assert np.isclose(e.metricas(pose, logp, d['esq'], d['rot'])['acc'], final['acc'])
    C = np.zeros((12, 12), int)
    np.add.at(C, (d['rot'], logp.argmax(1)), 1)
    for tema, t in TEMAS.items():
        fig_limiares(t, tema, final['pck_media'])
        fig_pontos(t, tema, final['pck'][0])
        fig_ablacao(t, tema, val)
        fig_confusao(t, tema, C)
        fig_esqueletos(t, tema, d, pose)


if __name__ == '__main__':
    main()

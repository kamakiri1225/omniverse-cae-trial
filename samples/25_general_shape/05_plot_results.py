# -*- coding: utf-8 -*-
"""
【試験4-⑤】図とアニメにする
  図40_まったく違う形_条件.png        … 4つの形（ヒーターは赤）と条件の一覧、学習に使った円筒
  図41_まったく違う形_答え合わせ_<形>.png … 時刻歴：正解（計算）と Transolver の予測。参考に円筒（学習した形・15 W）を点線
  図42_まったく違う形_誤差と時間.png    … 形ごとの誤差、AI の予測時間と計算の時間
  図43_アニメ_まったく違う形_<形>.gif   … 温度・変形の分布を 正解／Transolver／差 で並べて時間を追う

使い方: ../../.venv/bin/python 05_plot_results.py [figs] [anim]   （省略すると両方）
"""
import os, sys, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fmg
from matplotlib.animation import FuncAnimation, PillowWriter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fmg.fontManager.addfont(fp)
plt.rcParams['font.family'] = fmg.FontProperties(fname=fp).get_name(); plt.rcParams['font.size'] = 14
HERE = Path(__file__).resolve().parent; WORK = HERE.parent.parent / '_work'; IMG = HERE.parent.parent / 'docs' / 'img'
ROOT = Path(__file__).resolve().parents[2] / 'cae_data'
SHAPES = ['square_pipe', 'hex_pipe', 'L_block', 'plate_2holes']
TAG = {'square_pipe': '角パイプ', 'hex_pipe': '六角パイプ', 'L_block': 'L字ブロック', 'plate_2holes': '穴2つの厚板'}
TIMES = np.arange(0, 601, 5)
S = json.load(open(WORK / '25_general_summary.json', encoding='utf-8')) if (WORK / '25_general_summary.json').exists() else {}


def surface(E):
    """四面体の集まりから、表面の三角形（1つの要素にしか属さない面）を取り出す"""
    f = np.concatenate([E[:, [0, 1, 2]], E[:, [0, 1, 3]], E[:, [0, 2, 3]], E[:, [1, 2, 3]]])
    key = np.sort(f, 1); _, idx, cnt = np.unique(key, axis=0, return_index=True, return_counts=True)
    return f[idx[cnt == 1]]


def shaded(rgba, P):
    """面の向きで明るさを変える（立体に見せるため）。rgba: (n,4)、P: 三角形の頂点 (n,3,3)"""
    nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-30
    k = 0.6 + 0.4 * np.abs(nrm @ np.array([0.5, 0.35, 0.8]) / np.linalg.norm([0.5, 0.35, 0.8]))
    out = np.array(rgba, float).copy(); out[:, :3] *= k[:, None]; return out


def cylinder_ref():
    """参考：学習した円筒（直径 ×1.0・15 W・ON 300 秒）の時刻歴（23 のデータ）"""
    Z = np.load(WORK / '23_dataset.npz'); F = Z['F'][Z['cond'][:, 0] == 300]; X = Z['xyz']
    r = np.hypot(X[:, 0], X[:, 1]); th = np.arctan2(X[:, 1], X[:, 0])
    pr = int(np.argmin(np.abs(r - r.max()) * 100 + np.abs(th) + np.abs(X[:, 2] - 0.05025) * 100))
    return dict(probeT=F[:, pr, 0], probeUx=F[:, pr, 1], maxT=F[..., 0].max(1), maxD=np.linalg.norm(F[..., 1:4], axis=2).max(1), maxM=F[..., 4].max(1))


def cylinder_panel(a):
    """学習に使った円筒3種類（直径 ×1.0・×1.25・×1.5）を横（y 方向）に並べて描く。ヒーター（+X 側の外周 100×50 mm）は赤。
    テストの形と同じ描き方（小さな面に分けて、向きで明るさを変える）にして、ヒーターが正面に見える向きにする"""
    th = np.linspace(-np.pi, np.pi, 73); zz = np.linspace(0, 100.5, 9); polys, cols = [], []
    grey, red = matplotlib.colors.to_rgba('#b8c4ce'), matplotlib.colors.to_rgba('#d9480f')
    for s, cy in [(1.0, -120), (1.25, 0), (1.5, 140)]:
        Ro, Ri = 37.5 * s, 20 * s; half = 50 / Ro
        for i in range(len(th) - 1):
            t0, t1 = th[i], th[i + 1]; tm = 0.5 * (t0 + t1)
            for j in range(len(zz) - 1):
                z0, z1 = zz[j], zz[j + 1]; zm = 0.5 * (z0 + z1)
                polys.append([[Ro * np.cos(t0), cy + Ro * np.sin(t0), z0], [Ro * np.cos(t1), cy + Ro * np.sin(t1), z0],
                              [Ro * np.cos(t1), cy + Ro * np.sin(t1), z1], [Ro * np.cos(t0), cy + Ro * np.sin(t0), z1]])
                cols.append(red if (abs(tm) < half and 25.25 < zm < 75.25) else grey)
            polys.append([[Ri * np.cos(t0), cy + Ri * np.sin(t0), 100.5], [Ro * np.cos(t0), cy + Ro * np.sin(t0), 100.5],
                          [Ro * np.cos(t1), cy + Ro * np.sin(t1), 100.5], [Ri * np.cos(t1), cy + Ri * np.sin(t1), 100.5]]); cols.append(grey)
        a.text(Ro + 10, cy, -18, f'×{s:g}', fontsize=14, ha='center')
    P = np.array(polys); a.add_collection3d(Poly3DCollection(P, facecolors=shaded(np.array(cols), P[:, :3]), edgecolors='none', linewidths=0))
    a.set_xlim(-60, 60); a.set_ylim(-180, 240); a.set_zlim(-20, 100.5); a.set_box_aspect((120, 420, 120.5), zoom=1.15); a.view_init(20, 12); a.set_axis_off()
    a.set_title('【学習】中空円筒 3種類の直径 × 熱量 10・20 W\n＝ 6ケース（各 121時刻、合計 726組）', fontsize=14)


def fig_conditions():
    fig = plt.figure(figsize=(20, 10))
    gs = fig.add_gridspec(2, 6, height_ratios=[1, 0.95])
    cylinder_panel(fig.add_subplot(gs[0, :2], projection='3d'))
    for k, n in enumerate(SHAPES):
        R = np.load(ROOT / 'shapes' / n / 'fe_mesh.npz'); X, E, h = R['X'] * 1000, R['E'], R['heater']
        tri = surface(E); a = fig.add_subplot(gs[0, 2 + k], projection='3d', computed_zorder=False)
        col = np.where(h[tri].all(1)[:, None], matplotlib.colors.to_rgba('#d9480f'), matplotlib.colors.to_rgba('#b8c4ce'))
        a.add_collection3d(Poly3DCollection(X[tri], facecolors=shaded(col, X[tri]), edgecolors='none', linewidths=0))
        a.set_xlim(-65, 65); a.set_ylim(-65, 65); a.set_zlim(0, 100.5); a.set_box_aspect((1, 1, 0.78)); a.view_init(22, 25); a.set_axis_off()
        info = json.load(open(ROOT / 'shapes' / n / 'info.json', encoding='utf-8'))
        a.set_title(f"【テスト】{TAG[n]}\n{info['label'].split('（')[1].rstrip('）')}", fontsize=14)
    ax = fig.add_subplot(gs[1, :]); ax.axis('off')
    rows = [['', '形', 'ヒーター（赤）', '熱量', '節点（FrontISTR）', 'AI の学習に']]
    for s_, od, idm in [(1.0, 75, 40), (1.25, 93.75, 50), (1.5, 112.5, 60)]:
        rows.append(['学習', f'中空円筒 直径 ×{s_:g}（外径 {od:g}・内径 {idm:g}、高さ 100.5）', '外周の曲面 100×50 mm', '10 W と 20 W', '5,040', '使った（2ケース）'])
    for n in SHAPES:
        info = json.load(open(ROOT / 'shapes' / n / 'info.json', encoding='utf-8'))
        rows.append(['テスト', info['label'], f"+X の平らな面 {info['heater_w_mm']:.0f}×50 mm", '15 W', f"{info['n_nodes']:,}", '使っていない'])
    t = ax.table(cellText=rows[1:], colLabels=rows[0], loc='center', cellLoc='left', colWidths=[.06, .36, .19, .09, .12, .14])
    t.auto_set_font_size(False); t.set_fontsize(13); t.scale(1, 1.9)
    for (i, j), c in t.get_celld().items():
        if i == 0: c.set_facecolor('#e4eef6')
        if 1 <= i <= 3: c.set_facecolor('#f4f6f7')
    fig.suptitle('試験4：円筒の6ケースだけで学習した Transolver を、学習していない「まったく違う形」に使う（高さ・材料・ヒーター ON 0〜300 秒は共通）', fontsize=16)
    fig.tight_layout(); fig.savefig(IMG / '40_まったく違う形_条件.png', dpi=110); plt.close()


def fig_histories(ref):
    panels = [('probeT', 'ヒーター中央の点：温度 [℃]'), ('probeUx', '同じ点：面に垂直な変形（+X）[µm]'), ('maxD', '最大変形量 [µm]'), ('maxM', '最大応力（ミーゼス）[MPa]')]
    for n in SHAPES:
        if n not in S: continue
        c = S[n]['curves']; fig, ax = plt.subplots(2, 2, figsize=(14, 10.5)); ax = ax.ravel()
        for a, (q, yl) in zip(ax, panels):
            a.axvspan(0, 300, color='#fff3e0')
            a.plot(TIMES, c[q + '_true'], '-', color='#4a525a', lw=4, label='正解（実際に計算）')
            a.plot(TIMES[::3], np.array(c[q + '_pred'])[::3], 'o', color='#2c7a4c', ms=8, mfc='none', mew=2, label='Transolver の予測')
            a.plot(TIMES, ref[q], ':', color='#8a96a3', lw=2.5, label='参考：学習した円筒（15 W）')
            a.set_title(yl, fontsize=16, loc='left'); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
        ax[0].legend(fontsize=12, loc='lower right')
        fig.suptitle(f"まったく違う形：{S[n]['label']}（ヒーター 15 W、0〜300 秒 ON）\n"
                     f"平均誤差：温度 {S[n]['T_err_mean_K']:.2f} ℃、変形 {S[n]['disp_rel_pct']:.1f}%、応力 {S[n]['mises_err_mean_MPa']:.3f} MPa", fontsize=17)
        fig.tight_layout(); fig.savefig(IMG / f'41_まったく違う形_答え合わせ_{TAG[n]}.png', dpi=110); plt.close()


def fig_summary():
    ns = [n for n in SHAPES if n in S]
    fig, ax = plt.subplots(1, 2, figsize=(16, 6.5))
    x = np.arange(len(ns)); v = [S[n]['disp_rel_pct'] for n in ns]
    ax[0].bar(x, v, color='#2c7a4c'); ax[0].set_xticks(x, [TAG[n] for n in ns])
    for i, t in enumerate(v): ax[0].text(i, t, f'{t:.1f}%', ha='center', va='bottom', fontsize=14)
    ax[0].set_title('変形の誤差（全節点の平均）[%]', loc='left'); ax[0].grid(axis='y', alpha=.3)
    cae = [(S[n]['of_sec'] or 0) + S[n]['fistr_sec'] for n in ns]; ai = [S[n]['infer_ms_121'] / 1000 for n in ns]
    ax[1].bar(x - .2, cae, .4, color='#8a96a3', label='計算（OpenFOAM 6コア＋FrontISTR）'); ax[1].bar(x + .2, ai, .4, color='#2c7a4c', label='AI の予測（GPU）')
    ax[1].set_yscale('log'); ax[1].set_xticks(x, [TAG[n] for n in ns]); ax[1].legend(fontsize=12, loc='center right')
    for i in range(len(ns)):
        ax[1].text(i - .2, cae[i], f'{cae[i]/60:.0f} 分', ha='center', va='bottom', fontsize=12)
        ax[1].text(i + .2, ai[i], f'{ai[i]:.2f} 秒', ha='center', va='bottom', fontsize=12)
    ax[1].set_title('0〜600 秒（121時刻）を出すのにかかった時間 [秒]（対数）', loc='left'); ax[1].grid(axis='y', alpha=.3)
    fig.tight_layout(); fig.savefig(IMG / '42_まったく違う形_誤差と時間.png', dpi=110); plt.close()


def anim(n, STEP=2, AMP_TARGET=0.3):
    R = np.load(ROOT / f'F_{n}' / 'result.npz'); X, E = R['X'], R['E']
    T = np.concatenate([R['T'][..., None], R['U']], 2); P = np.load(WORK / f'25_pred_transolver_{n}.npz')['P'][..., :4]
    tri = surface(E); ext = np.abs(X[:, :2]).max()
    D = {'正解': np.linalg.norm(T[..., 1:4], axis=2), 'Transolver': np.linalg.norm(P[..., 1:4], axis=2)}
    dmax = D['正解'].max(); AMP = AMP_TARGET * ext / (dmax * 1e-6); AMP = float(np.round(AMP, -int(np.floor(np.log10(AMP)))))
    tmin, tmax = T[..., 0].min(), T[..., 0].max(); emax = max(np.abs(P[..., 0] - T[..., 0]).max(), 1e-3)
    fig = plt.figure(figsize=(16, 11.5)); fig.subplots_adjust(top=0.86, bottom=0.06, left=0.03, right=0.9, hspace=0.25)
    ax3 = [[fig.add_subplot(3, 3, 1 + c + 3 * r, projection='3d', computed_zorder=False) for c in range(3)] for r in range(2)]
    axT = fig.add_subplot(3, 2, 5); axU = fig.add_subplot(3, 2, 6); c = S[n]['curves']
    for a, q, yl in [(axT, 'probeT', 'ヒーター中央の点：温度 [℃]'), (axU, 'maxD', '最大変形量 [µm]')]:
        a.axvspan(0, 300, color='#fff3e0'); a.plot(TIMES, c[q + '_true'], '-', color='#4a525a', lw=4, label='正解')
        a.plot(TIMES, c[q + '_pred'], '--', color='#2c7a4c', lw=2.5, label='Transolver'); a.set_title(yl, loc='left'); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
    axT.legend(fontsize=12, loc='lower right'); cur = [a.axvline(0, color='k', lw=1.5) for a in (axT, axU)]
    sm = [plt.cm.ScalarMappable(cmap='turbo', norm=plt.Normalize(tmin, tmax)), plt.cm.ScalarMappable(cmap='viridis', norm=plt.Normalize(0, dmax)),
          plt.cm.ScalarMappable(cmap='RdBu_r', norm=plt.Normalize(-emax, emax)), plt.cm.ScalarMappable(cmap='RdBu_r', norm=plt.Normalize(-dmax / 2, dmax / 2))]
    fig.colorbar(sm[0], cax=fig.add_axes([0.915, 0.60, 0.010, 0.20]), label='温度 [℃]'); fig.colorbar(sm[1], cax=fig.add_axes([0.915, 0.36, 0.010, 0.20]), label='変形 [µm]')
    sup = fig.suptitle('', fontsize=16, y=0.995)

    def draw(f):
        t = f * STEP
        for r in range(2):
            for k in range(3):
                a = ax3[r][k]; a.cla(); a.set_axis_off()
                if k < 2:
                    V = T if k == 0 else P; val = V[t, :, 0] if r == 0 else D['正解' if k == 0 else 'Transolver'][t]; s_ = sm[r]
                else:
                    val = (P[t, :, 0] - T[t, :, 0]) if r == 0 else (D['Transolver'][t] - D['正解'][t]); s_ = sm[2 + r]; V = T
                Xd = (X + V[t, :, 1:4] * 1e-6 * AMP) * 1000
                a.add_collection3d(Poly3DCollection(Xd[tri], facecolors=shaded(s_.to_rgba(val[tri].mean(1)), Xd[tri]), edgecolors='none', linewidths=0))
                lim = ext * 1000 * 1.35; a.set_xlim(-lim, lim); a.set_ylim(-lim, lim); a.set_zlim(-15, 115)
                a.set_box_aspect((1, 1, 130 / (2 * lim)), zoom=1.3); a.view_init(22, 25)
                if r == 0: a.set_title(['正解（実際に計算）', 'Transolver の予測', '差（予測 − 正解）'][k], fontsize=14)
                if k == 2: a.text2D(0.02, 0.02, f"差の色：±{emax:.2f} ℃" if r == 0 else f"差の色：±{dmax/2:.1f} µm", transform=a.transAxes, fontsize=11)
        for ln in cur: ln.set_xdata([TIMES[t]] * 2)
        st = '（ヒーター ON）' if TIMES[t] <= 300 else '（ヒーター OFF・冷えていく）'
        sup.set_text(f'まったく違う形：{S[n]["label"]}　学習は円筒だけ\n時刻 {TIMES[t]:3d} 秒{st}　上：温度　中：変形の大きさ（形の変形は {AMP:,.0f} 倍に拡大）')
        return []

    FuncAnimation(fig, draw, frames=len(TIMES[::STEP])).save(IMG / f'43_アニメ_まったく違う形_{TAG[n]}.gif', writer=PillowWriter(fps=6), dpi=80)
    plt.close(fig); print('anim', n, flush=True)


if __name__ == '__main__':
    what = sys.argv[1:] or ['figs', 'anim']
    if 'figs' in what:
        fig_conditions(); fig_histories(cylinder_ref()); fig_summary() if S else None; print('figs ok', flush=True)
    if 'anim' in what:
        for n in SHAPES:
            if n in S: anim(n)

# -*- coding: utf-8 -*-
"""
【試験5の図】いろいろな形で学習した 全結合NN・pix2pix・Transolver を、学習していない4つの形で比べる
  45_試験5_誤差の比較.png            … 形ごとの誤差（温度・変形・応力）。試験4（円筒だけで学習）と並べる。学習時間・予測時間
  46_試験5_答え合わせ_<形>.png        … 時刻歴（ヒーター中央の温度・最高温度・最大変形・最大応力）：正解と3手法
  47_試験5_測定点で比較_<形>.png      … 表面の6か所の温度・変形の時刻歴（06_compare_points.py と同じ点）
  変位はどれも「全体のずれ・傾きを除いた形の変わり方」（止めた点の違いの影響を消した値）

使い方: ../../.venv/bin/python 21_plot_compare.py
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fmg

fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fmg.fontManager.addfont(fp)
plt.rcParams['font.family'] = fmg.FontProperties(fname=fp).get_name(); plt.rcParams['font.size'] = 13
HERE = Path(__file__).resolve().parent; OMNI = HERE.parent.parent; WORK = OMNI / '_work'; IMG = OMNI / 'docs' / 'img'; CAE = OMNI / 'cae_data'
TAG = {'square_pipe': '角パイプ', 'hex_pipe': '六角パイプ', 'L_block': 'L字ブロック', 'plate_2holes': '穴2つの厚板'}
METH = [('mlp', '全結合NN', '#c4471d', 'x'), ('pix2pix', 'pix2pix', '#6a3fa0', '^'), ('transolver', 'Transolver', '#2c7a4c', 'o')]
TIMES = np.arange(0, 601, 5)
S = json.load(open(WORK / '26_general_summary.json', encoding='utf-8')); S4 = json.load(open(WORK / '25_general_summary.json', encoding='utf-8'))
# 測定点の選び方と図の作り方は 06_compare_points.py と同じものを使う（06 の関数の部分だけを読み込む）
src = open(HERE / '06_compare_points.py', encoding='utf-8').read(); ns = {'__file__': str(HERE / '06_compare_points.py')}
exec(src[:src.index('summary = json.load')], ns)


def rigid_removed(X, U):
    """全体のずれ・傾き（平行移動3・回転3）を最小二乗で除いた変位。U: (時刻, 節点, 3)"""
    Xc = X - X.mean(0); A = np.zeros((len(X) * 3, 6))
    for i in range(3): A[i::3, i] = 1
    A[0::3, 4] = Xc[:, 2]; A[0::3, 5] = -Xc[:, 1]; A[1::3, 3] = -Xc[:, 2]; A[1::3, 5] = Xc[:, 0]; A[2::3, 3] = Xc[:, 1]; A[2::3, 4] = -Xc[:, 0]
    u = U.reshape(len(U), -1).T.astype(np.float64); return (u - A @ (np.linalg.pinv(A) @ u)).T.reshape(U.shape).astype(np.float32)


data = {}
for n in TAG:
    R = np.load(CAE / f'F_{n}' / 'result.npz'); X = R['X']
    truth = np.concatenate([R['T'][..., None], rigid_removed(X, R['U']), R['M'][..., None]], 2)
    P4 = np.load(WORK / f'25_pred_transolver_{n}.npz')['P']; P4 = np.concatenate([P4[..., :1], rigid_removed(X, P4[..., 1:4]), P4[..., 4:]], 2)
    preds = {lab: np.load(WORK / f'26_pred_{m}_{n}.npz')['P'] for m, lab, _, _ in METH}
    data[n] = dict(R=R, X=X, truth=truth, P4=P4, preds=preds)


def err(truth, P):
    D = np.linalg.norm(truth[..., 1:4], axis=2); dE = np.linalg.norm(P[..., 1:4] - truth[..., 1:4], axis=2)
    return np.abs(P[..., 0] - truth[..., 0]).mean(), 100 * dE.mean() / D[D > 0].mean(), np.abs(P[..., 4] - truth[..., 4]).mean()


# ---- 図45：誤差の比較 ----
fig, ax = plt.subplots(2, 2, figsize=(17, 11)); ax = ax.ravel(); ns_ = list(TAG); x = np.arange(len(ns_)); w = 0.2
labels = [('試験4：円筒だけで学習した Transolver', '#aab4be')] + [(f'試験5：{lab}', c) for _, lab, c, _ in METH]
E = {n: [err(data[n]['truth'], data[n]['P4'])] + [err(data[n]['truth'], data[n]['preds'][lab]) for _, lab, _, _ in METH] for n in ns_}
for j, (tt, unit) in enumerate([('温度の誤差（平均）', '℃'), ('変形の誤差（全体のずれ・傾きを除く）', '%'), ('応力の誤差（平均）', 'MPa')]):
    a = ax[j]
    for i, (lab, c) in enumerate(labels):
        v = [E[n][i][j] for n in ns_]; a.bar(x + (i - 1.5) * w, v, w, color=c, label=lab)
        for xx, vv in zip(x + (i - 1.5) * w, v): a.text(xx, vv, f'{vv:.2f}' if unit != '%' else f'{vv:.0f}', ha='center', va='bottom', fontsize=10)
    if j < 2:
        fl = [S['grid_floor'][n]['T_err_mean_K' if j == 0 else 'disp_rel_pct'] for n in ns_]
        a.scatter(x - 0.5 * w, fl, marker='_', s=500, color='k', zorder=5, label='マス目を経由するだけの誤差（全結合NN・pix2pix の下限）')
    a.set_xticks(x, [TAG[n] for n in ns_]); a.set_title(f'{tt} [{unit}]', loc='left'); a.grid(axis='y', alpha=.3)
a = ax[3]; a.axis('off'); h_, l_ = ax[0].get_legend_handles_labels(); a.legend(h_, l_, fontsize=12, loc='upper left', frameon=False)
rows = [[lab, f"{S[m]['train_sec']/60:.0f} 分", f"{np.mean([S[m][n]['infer_ms_121'] for n in ns_]):.0f} ms", f"{S[m]['peak_mem_GB']:.1f} GB", f"{S[m]['n_param']/1e6:.1f} 百万"] for m, lab, _, _ in METH]
t = a.table(cellText=rows, colLabels=['手法', '学習時間', '予測時間', 'GPU メモリ', '重みの数'], loc='lower center', cellLoc='center')
t.auto_set_font_size(False); t.set_fontsize(13); t.scale(1, 2.4)
a.text(0, 0.62, '学習：18ケース（円筒6＋いろいろな形12）× 121時刻、GPU 8GB\n予測時間：0〜600 秒の121時刻ぶん（4形の平均）\n計算（OpenFOAM＋FrontISTR）は1形あたり約 1〜2 時間', fontsize=13, va='top', transform=a.transAxes)
fig.suptitle('試験5：いろいろな形で学習し、学習していない4つの形で答え合わせ（熱量 15 W）', fontsize=17)
fig.tight_layout(); fig.savefig(IMG / '45_試験5_誤差の比較.png', dpi=100); plt.close()

# ---- 図46：時刻歴 ----
for n in ns_:
    d = data[n]; T_ = d['truth']; info = json.load(open(CAE / 'shapes' / n / 'info.json', encoding='utf-8'))
    pr = int(np.argmin(np.linalg.norm(d['X'] - np.array([info['heater_face_x_mm'], info['heater_yc_mm'], 50.25]) / 1000, axis=1)))
    q = [('ヒーター中央の点：温度 [℃]', lambda F: F[:, pr, 0]), ('最高温度 [℃]', lambda F: F[..., 0].max(1)),
         ('最大変形量（全体のずれ・傾きを除く）[µm]', lambda F: np.linalg.norm(F[..., 1:4], axis=2).max(1)), ('最大応力（ミーゼス）[MPa]', lambda F: F[..., 4].max(1))]
    fig, ax = plt.subplots(2, 2, figsize=(14, 10.5)); ax = ax.ravel()
    for a, (yl, f) in zip(ax, q):
        a.axvspan(0, 300, color='#fff3e0'); a.plot(TIMES, f(T_), '-', color='#4a525a', lw=4, label='正解（実際に計算）')
        a.plot(TIMES, f(d['P4']), ':', color='#8a96a3', lw=2.5, label='試験4：円筒だけで学習')
        for m, lab, c, mk in METH:
            a.plot(TIMES[::4], f(d['preds'][lab])[::4], mk, color=c, ms=7, mfc='none' if mk != 'x' else c, mew=1.8, label=f'試験5：{lab}')
        a.set_title(yl, loc='left'); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
    ax[0].legend(fontsize=11, loc='lower right')
    e = E[n]; fig.suptitle(f'試験5 の答え合わせ：{info["label"]}（学習していない形、15 W）\n'
                           f'温度の誤差：全結合NN {e[1][0]:.2f}・pix2pix {e[2][0]:.2f}・Transolver {e[3][0]:.2f} ℃（試験4 {e[0][0]:.2f} ℃）', fontsize=16)
    fig.tight_layout(); fig.savefig(IMG / f'46_試験5_答え合わせ_{TAG[n]}.png', dpi=100); plt.close()

# ---- 図47：測定点6か所 ----
pts_sum = {}
for n in ns_:
    d = data[n]; info = json.load(open(CAE / 'shapes' / n / 'info.json', encoding='utf-8'))
    pts = ns['pick_points'](d['X'], ns['boundary_nodes'](d['R']['E']), np.array([info['heater_face_x_mm'], info['heater_yc_mm'], 50.25]) / 1000, info['heater_w_mm'] / 1000)
    pts_sum[n] = ns['figure'](f'試験5：いろいろな測定点で比較：{info["label"]}（いろいろな形で学習、変形は全体のずれ・傾きを除く）', d['X'], pts, d['truth'],
                              d['preds'], IMG / f'47_試験5_測定点で比較_{TAG[n]}.png')
json.dump(pts_sum, open(WORK / '47_points_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('ok')

# ---- 図48：学習に使った形（円筒6＋いろいろな形12）----
import importlib.util
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
sp = importlib.util.spec_from_file_location('p5', HERE / '05_plot_results.py'); P5 = importlib.util.module_from_spec(sp); sp.loader.exec_module(P5)
s1 = open(HERE / '01_make_shapes.py', encoding='utf-8').read(); m1 = {'np': np}   # 形の表の部分だけ読む（gmsh のない環境でも動くように）
exec(s1[s1.index('H = 100.5'):s1.index('def build')], m1)
class M1: SHAPES, TRAIN_SHAPES = m1['SHAPES'], m1['TRAIN_SHAPES']
fig = plt.figure(figsize=(24, 15))
P5.cylinder_panel(fig.add_subplot(4, 5, 1, projection='3d'))
for k, (n, spc) in enumerate(M1.TRAIN_SHAPES.items()):
    R = np.load(CAE / 'shapes' / n / 'fe_mesh.npz'); X, E, h = R['X'] * 1000, R['E'], R['heater']; tri = P5.surface(E)
    a = fig.add_subplot(4, 5, k + 2, projection='3d', computed_zorder=False)
    col = np.where(h[tri].all(1)[:, None], matplotlib.colors.to_rgba('#d9480f'), matplotlib.colors.to_rgba('#b8c4ce'))
    a.add_collection3d(Poly3DCollection(X[tri], facecolors=P5.shaded(col, X[tri]), edgecolors='none', linewidths=0))
    a.set_xlim(-65, 65); a.set_ylim(-65, 65); a.set_zlim(0, 100.5); a.set_box_aspect((1, 1, 0.78)); a.view_init(22, 25); a.set_axis_off()
    area = spc['heater_w'] * 50; a.set_title(f"{spc['label'].split('（')[0]}\n{spc['Q']} W・ヒーター {spc['heater_w']:.0f}×50 → {spc['Q'] / area * 1e3:.1f} kW/m²", fontsize=12)
for k, n in enumerate(TAG):
    R = np.load(CAE / 'shapes' / n / 'fe_mesh.npz'); X, E, h = R['X'] * 1000, R['E'], R['heater']; tri = P5.surface(E)
    a = fig.add_subplot(4, 5, 16 + k, projection='3d', computed_zorder=False)
    col = np.where(h[tri].all(1)[:, None], matplotlib.colors.to_rgba('#d9480f'), matplotlib.colors.to_rgba('#e8d9a8'))
    a.add_collection3d(Poly3DCollection(X[tri], facecolors=P5.shaded(col, X[tri]), edgecolors='none', linewidths=0))
    a.set_xlim(-65, 65); a.set_ylim(-65, 65); a.set_zlim(0, 100.5); a.set_box_aspect((1, 1, 0.78)); a.view_init(22, 25); a.set_axis_off()
    w_ = M1.SHAPES[n]['heater_w']; a.set_title(f"【テスト】{TAG[n]}\n15 W・ヒーター {w_:.0f}×50 → {15 / (w_ * 50) * 1e3:.1f} kW/m²", fontsize=12, color='#8f6400')
fig.suptitle('試験5：学習に使った形（灰色、円筒6ケース＋いろいろな形12ケース）と、答え合わせの形（黄色、学習には使わない）。赤＝ヒーター', fontsize=16)
fig.tight_layout(); fig.savefig(IMG / '48_試験5_学習とテストの形.png', dpi=90); plt.close()
print('fig48 ok')

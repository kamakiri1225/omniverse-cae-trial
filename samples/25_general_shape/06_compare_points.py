# -*- coding: utf-8 -*-
"""
【いろいろな測定点で比べる】正解（計算）と AI の予測の時間変化を、部品の表面の6か所で比べる

  測定点（どの形でも同じルールで、表面の節点から自動で選ぶ。ヒーターは +X 側）
    ① ヒーターの中央            ② ヒーターの上（高さ 85 mm、ヒーターの外）
    ③ ヒーターの横（約 40 mm 横） ④ 反対側（-X 側）の面の中央
    ⑤ 上面（ヒーター寄り）        ⑥ 底の角（ヒーター側）
  各点で「温度」と「変形の大きさ」を、正解と予測で並べる。

使い方: ../../.venv/bin/python 06_compare_points.py shape4     # 試験4（まったく違う形、Transolver）
        ../../.venv/bin/python 06_compare_points.py shape3     # 試験3（円筒 A・B・C、3手法）
出力  : docs/img/44_測定点で比較_<形またはケース>.png、_work/44_points_summary.json（点ごとの誤差）
"""
import sys, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fmg

fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fmg.fontManager.addfont(fp)
plt.rcParams['font.family'] = fmg.FontProperties(fname=fp).get_name(); plt.rcParams['font.size'] = 12
HERE = Path(__file__).resolve().parent; WORK = HERE.parent.parent / '_work'; IMG = HERE.parent.parent / 'docs' / 'img'
ROOT = Path(__file__).resolve().parents[2] / 'cae_data'; TIMES = np.arange(0, 601, 5)
NAMES = ['① ヒーター中央', '② ヒーターの上', '③ ヒーターの横', '④ 反対側の面', '⑤ 上面', '⑥ 底の角']
COL = {'正解': '#4a525a', '全結合NN': '#c4471d', 'pix2pix': '#6a3fa0', 'Transolver': '#2c7a4c'}
MK = {'全結合NN': 'x', 'pix2pix': '^', 'Transolver': 'o'}


def pick_points(X, surf, hc, hw):
    """X [m]、surf: 表面の節点の番号、hc: ヒーター中心 [m]、hw: ヒーターの幅 [m]"""
    S = X[surf]; lo, hi = X.min(0), X.max(0)
    targets = [hc, [hc[0], hc[1], 0.085], [hc[0], hc[1] + hw / 2 + 0.040, hc[2]], [lo[0], hc[1], hc[2]],
               [hc[0] - 0.012, hc[1], hi[2]], [hi[0], lo[1], lo[2]]]
    return [int(surf[np.argmin(np.linalg.norm(S - np.array(t), axis=1))]) for t in targets]


def figure(title, X, pts, truth, preds, out):
    """truth: (121, N, 5)、preds: {手法: (121, N, 5)}"""
    fig = plt.figure(figsize=(18, 13)); gs = fig.add_gridspec(4, 4, height_ratios=[1.25, 1, 1, 1])
    a = fig.add_subplot(gs[0, :2], projection='3d'); Xm = X * 1000
    sel = np.random.default_rng(0).choice(len(X), min(len(X), 4000), replace=False)
    a.scatter(Xm[sel, 0], Xm[sel, 1], Xm[sel, 2], s=3, c='#8a96a3', alpha=.55, depthshade=False)
    for k, p in enumerate(pts):
        a.scatter(*Xm[p], s=120, c='#d9480f', edgecolors='k', depthshade=False); a.text(*(Xm[p] + [4, 4, 4]), '①②③④⑤⑥'[k], fontsize=20, color='#8b1a00')
    a.set_box_aspect((np.ptp(Xm[:, 0]), np.ptp(Xm[:, 1]), np.ptp(Xm[:, 2])), zoom=1.45); a.view_init(22, 25); a.set_axis_off()
    a.set_title('測定点（ヒーターは +X 側）', loc='left')
    ta = fig.add_subplot(gs[0, 2:]); ta.axis('off')
    D = np.linalg.norm(truth[..., 1:4], axis=2); rows = []; res = {}
    for m, P in preds.items():
        Dp = np.linalg.norm(P[..., 1:4], axis=2); r = []
        for k, p in enumerate(pts):
            eT = float(np.abs(P[:, p, 0] - truth[:, p, 0]).mean()); eD = float(100 * np.abs(Dp[:, p] - D[:, p]).mean() / max(D[:, p].mean(), 1e-9))
            r.append((eT, eD)); res.setdefault(m, {})[NAMES[k]] = dict(T_err_K=eT, D_err_pct=eD)
        rows.append([m] + [f'{eT:.2f}℃ / {eD:.0f}%' for eT, eD in r])
    t = ta.table(cellText=rows, colLabels=['点ごとの誤差\n温度 / 変形'] + [n.split(' ')[0] for n in NAMES], loc='center', cellLoc='center')
    t.auto_set_font_size(False); t.set_fontsize(12); t.scale(1, 2.4)
    ta.set_title('時間平均の誤差（温度 ℃ ／ 変形は正解の平均に対する %）', loc='left')
    for k, p in enumerate(pts):
        for j, (q, yl) in enumerate([('T', '温度 [℃]'), ('D', '変形の大きさ [µm]')]):
            a = fig.add_subplot(gs[1 + k // 2, (k % 2) * 2 + j]); a.axvspan(0, 300, color='#fff3e0')
            y = truth[:, p, 0] if q == 'T' else D[:, p]; a.plot(TIMES, y, '-', color=COL['正解'], lw=3.5, label='正解')
            for m, P in preds.items():
                yp = P[:, p, 0] if q == 'T' else np.linalg.norm(P[:, p, 1:4], axis=1)
                a.plot(TIMES[::4], yp[::4], MK[m], color=COL[m], ms=6, mfc='none' if m != '全結合NN' else COL[m], mew=1.6, label=m)
            a.set_title(f'{NAMES[k]}：{yl}', loc='left', fontsize=12); a.grid(alpha=.3)
            if k >= 4: a.set_xlabel('時間 [秒]')
            if k == 0 and j == 0: a.legend(fontsize=10, loc='lower right')
    fig.suptitle(title, fontsize=17); fig.tight_layout(); fig.savefig(out, dpi=100); plt.close(); return res


def boundary_nodes(E):
    f = np.sort(np.concatenate([E[:, [0, 1, 2]], E[:, [0, 1, 3]], E[:, [0, 2, 3]], E[:, [1, 2, 3]]]), 1)
    u, c = np.unique(f, axis=0, return_counts=True); return np.unique(u[c == 1])


summary = json.load(open(WORK / '44_points_summary.json', encoding='utf-8')) if (WORK / '44_points_summary.json').exists() else {}
mode = sys.argv[1] if len(sys.argv) > 1 else 'shape4'
if mode == 'shape4':
    TAG = {'square_pipe': '角パイプ', 'hex_pipe': '六角パイプ', 'L_block': 'L字ブロック', 'plate_2holes': '穴2つの厚板'}
    for n, tag in TAG.items():
        if not (ROOT / f'F_{n}' / 'result.npz').exists() or not (WORK / f'25_pred_transolver_{n}.npz').exists():
            continue
        R = np.load(ROOT / f'F_{n}' / 'result.npz'); X = R['X']; info = json.load(open(ROOT / 'shapes' / n / 'info.json', encoding='utf-8'))
        truth = np.concatenate([R['T'][..., None], R['U'], R['M'][..., None]], 2)
        pts = pick_points(X, boundary_nodes(R['E']), np.array([info['heater_face_x_mm'], info['heater_yc_mm'], 50.25]) / 1000, info['heater_w_mm'] / 1000)
        summary[n] = figure(f'いろいろな測定点で比較：{info["label"]}（学習は円筒だけ、ヒーター 15 W）', X, pts, truth,
                            {'Transolver': np.load(WORK / f'25_pred_transolver_{n}.npz')['P']}, IMG / f'44_測定点で比較_{tag}.png')
        print('ok', n, flush=True)
else:
    Z = np.load(WORK / '24_shape_dataset.npz'); NM = Z['names']
    CASES = {'S125_Q15': ('A', '直径 ×1.25・15 W'), 'S200_Q15': ('B', '直径 ×2.0・15 W'), 'S200_Q25': ('C', '直径 ×2.0・25 W')}
    for k, (tag, lab) in CASES.items():
        X = Z[f'xyz_{k}']; truth = Z['F'][NM == k]; r = np.hypot(X[:, 0], X[:, 1])
        surf = np.where(np.isclose(r, r.max(), rtol=1e-3) | np.isclose(r, r.min(), rtol=1e-3) | np.isclose(X[:, 2], 0) | np.isclose(X[:, 2], X[:, 2].max()))[0]
        pts = pick_points(X, surf, np.array([r.max(), 0, 0.05025]), 0.100)
        preds = {lab_: np.load(WORK / f'24_pred_{m}_{k}.npz')['P'] for m, lab_ in [('mlp', '全結合NN'), ('pix2pix', 'pix2pix'), ('transolver', 'Transolver')]}
        summary[k] = figure(f'いろいろな測定点で比較：試験3 {tag}（{lab}、円筒）', X, pts, truth, preds, IMG / f'44_測定点で比較_試験3_{tag}.png')
        print('ok', k, flush=True)
json.dump(summary, open(WORK / '44_points_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

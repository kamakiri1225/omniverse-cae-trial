# -*- coding: utf-8 -*-
"""
【アニメーションで答え合わせ】正解（実際の計算）と AI の予測（3手法）を、同じ時刻で並べて動かす

  上段：温度の分布（円筒の外側の面）       … 正解・全結合NN・pix2pix・Transolver
  中段：変形の大きさの分布（形も変形を拡大）  … 同上
  下段：ヒーター中央の外側の点の時間変化（温度・外向きの変形）と、今の時刻の線

使い方:
  ../.venv/bin/python 24f_animate_compare.py shape      # 試験3（形を変えた）A・B・C の3本
  ../.venv/bin/python 24f_animate_compare.py duration   # 試験2（ON 時間を変えた）200秒・500秒 の2本
出力: docs/img/39_アニメ_<試験>_<ケース>.gif（1本 数MB）

前提: 試験3 は 24c_train_shape_compare.py、試験2 は 23b_compare_models.py を実行済みであること
      （_work/ に正解のデータ *_dataset.npz と予測 *_pred_<手法>_<ケース>.npz がある）
"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fmg
from matplotlib.animation import FuncAnimation, PillowWriter

fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fmg.fontManager.addfont(fp)
plt.rcParams['font.family'] = fmg.FontProperties(fname=fp).get_name(); plt.rcParams['font.size'] = 13
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.join(HERE, '..', '_work'); IMG = os.path.join(HERE, '..', 'docs', 'img')
METH = [('mlp', '全結合NN'), ('pix2pix', 'pix2pix'), ('transolver', 'Transolver')]
TIMES = np.arange(0, 601, 5); STEP = 2          # 5秒おき121時刻のうち、1つおき（10秒おき・61コマ）を使う
AMP_TARGET = 0.30                               # 変形の拡大率：いちばん大きい変形が「半径の30%」に見えるように自動で決める
                                                #   （µm の変形を mm の形に描くので、拡大しないと動きが見えない）

mode = sys.argv[1] if len(sys.argv) > 1 else 'shape'
if mode == 'shape':
    Z = np.load(os.path.join(W, '24_shape_dataset.npz')); NM = Z['names']
    CASES = [('S125_Q15', 'A', '直径 ×1.25・15 W（形は学習の範囲の中）'),
             ('S200_Q15', 'B', '直径 ×2.0・15 W（学習していない大きさ）'),
             ('S200_Q25', 'C', '直径 ×2.0・25 W（形も熱量も学習の範囲の外）')]
    truth = lambda k: Z['F'][NM == k]; xyz = lambda k: Z[f'xyz_{k}']; pred = lambda m, k: np.load(os.path.join(W, f'24_pred_{m}_{k}.npz'))['P']
    heat_on = 300
else:
    Z = np.load(os.path.join(W, '23_dataset.npz')); C = Z['cond']
    CASES = [('D200', '200秒', 'ヒーター ON 200秒（学習の範囲の中）'), ('D500', '500秒', 'ヒーター ON 500秒（学習の範囲の外）')]
    truth = lambda k: Z['F'][C[:, 0] == int(k[1:])]; xyz = lambda k: Z['xyz']; pred = lambda m, k: np.load(os.path.join(W, f'23_pred_{m}_{k}.npz'))['P']
    heat_on = None                              # ケースごとに ON 時間を入れる（下で設定）

for key, tag, title in CASES:
    if mode != 'shape': heat_on = int(key[1:])
    X = xyz(key); T = truth(key); P = {m: pred(m, key) for m, _ in METH}
    r = np.hypot(X[:, 0], X[:, 1]); th = np.arctan2(X[:, 1], X[:, 0]); z = X[:, 2]
    outer = np.isclose(r, r.max(), rtol=1e-3)                                    # 外側の面の節点（円周48 × 高さ21）
    ths = np.unique(np.round(th[outer], 4)); zs = np.unique(np.round(z[outer], 5))
    grid = -np.ones((len(zs), len(ths)), int)
    for i in np.where(outer)[0]:
        grid[np.searchsorted(zs, round(z[i], 5)), np.searchsorted(ths, round(th[i], 4))] = i
    assert (grid >= 0).all(); grid = np.concatenate([grid, grid[:, :1]], 1)      # 円周を閉じる
    probe = grid[np.argmin(np.abs(zs - 0.5 * (zs.min() + zs.max()))), np.argmin(np.abs(ths))]   # 高さの真ん中・θ=0（ヒーター中央）
    cp, sp = np.cos(th[probe]), np.sin(th[probe])
    series = {'正解': T, **{lab: P[m] for m, lab in METH}}
    Dmag = {k: np.linalg.norm(v[..., 1:4], axis=2) for k, v in series.items()}
    tmin, tmax = T[..., 0].min(), T[..., 0].max(); dmax = Dmag['正解'].max()
    col = {'正解': '#4a525a', '全結合NN': '#c4471d', 'pix2pix': '#6a3fa0', 'Transolver': '#2c7a4c'}
    AMP = AMP_TARGET * r.max() / (dmax * 1e-6); AMP = float(np.round(AMP, -int(np.floor(np.log10(AMP)))))   # 切りのよい数に
    zr = z.max() - z.min(); pad = 1 + 2 * AMP_TARGET
    # 変形前の形（灰色の線）：上下の円と縦線4本
    tt = np.linspace(-np.pi, np.pi, 97); R0 = r.max() * 1000
    ref = [(R0 * np.cos(tt), R0 * np.sin(tt), np.full_like(tt, zz * 1000)) for zz in (z.min(), z.max())]
    ref += [(np.full(2, R0 * np.cos(a)), np.full(2, R0 * np.sin(a)), np.array([z.min(), z.max()]) * 1000) for a in np.radians([0, 90, 180, 270])]
    errs = {lab: 100 * np.linalg.norm(P[m][..., 1:4] - T[..., 1:4], axis=2).mean() / Dmag['正解'][Dmag['正解'] > 0].mean() for m, lab in METH}

    fig = plt.figure(figsize=(16, 11.5))
    ax3 = [[fig.add_subplot(3, 4, 1 + c + 4 * rr, projection='3d', computed_zorder=False) for c in range(4)] for rr in range(2)]
    axT = fig.add_subplot(3, 2, 5); axU = fig.add_subplot(3, 2, 6)
    for a, q, yl in [(axT, 0, 'ヒーター中央の外側の点：温度 [℃]'), (axU, 1, '同じ点：外向きの変形 [µm]')]:
        if heat_on: a.axvspan(0, heat_on, color='#fff3e0')
        for k, v in series.items():
            y = v[:, probe, 0] if q == 0 else v[:, probe, 1] * cp + v[:, probe, 2] * sp
            a.plot(TIMES, y, '-' if k == '正解' else '--', color=col[k], lw=4 if k == '正解' else 2, label=k)
        a.set_title(yl, loc='left', fontsize=14); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
    axT.legend(fontsize=11, loc='lower right', ncol=2)
    cur = [a.axvline(0, color='k', lw=1.5) for a in (axT, axU)]
    sm = [plt.cm.ScalarMappable(cmap='turbo', norm=plt.Normalize(tmin, tmax)), plt.cm.ScalarMappable(cmap='viridis', norm=plt.Normalize(0, dmax))]
    fig.colorbar(sm[0], cax=fig.add_axes([0.925, 0.60, 0.012, 0.20]), label='温度 [℃]'); fig.colorbar(sm[1], cax=fig.add_axes([0.925, 0.36, 0.012, 0.20]), label='変形の大きさ [µm]')
    sup = fig.suptitle('', fontsize=17, y=0.995); fig.subplots_adjust(top=0.84, bottom=0.06, left=0.05, right=0.9, hspace=0.25)

    def draw(f):
        t = f * STEP
        for rr in range(2):
            for c, (k, v) in enumerate(series.items()):
                a = ax3[rr][c]; a.cla(); a.set_axis_off()
                U = v[t, :, 1:4] * 1e-6 * AMP; Xd = (X + U)[grid] * 1000                           # [mm]
                val = v[t, :, 0] if rr == 0 else Dmag[k][t]
                cvals = sm[rr].to_rgba(val[grid])
                a.plot_surface(Xd[..., 0], Xd[..., 1], Xd[..., 2], facecolors=cvals, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False)
                for rx, ry, rz in ref: a.plot(rx, ry, rz, color='k', lw=1.6, ls='--', alpha=.7, zorder=10)
                lim = R0 * pad; zc = (z.min() + z.max()) * 500; zh = (zr * 500 + R0 * 2 * AMP_TARGET)
                a.set_xlim(-lim, lim); a.set_ylim(-lim, lim); a.set_zlim(zc - zh, zc + zh)
                a.set_box_aspect((1, 1, zh / lim), zoom=1.35); a.view_init(elev=20, azim=-30)
                if rr == 0: a.set_title(k if k == '正解' else f'{k}\n変形の誤差 {errs[k]:.1f}%', fontsize=14, color=col[k])
        for ln in cur: ln.set_xdata([TIMES[t]] * 2)
        state = '' if not heat_on else ('（ヒーター ON）' if TIMES[t] <= heat_on else '（ヒーター OFF・冷えていく）')
        sup.set_text(f'答え合わせ {tag}：{title}\n時刻 {TIMES[t]:3d} 秒{state}　上：温度　中：変形の大きさ\n形の変形は {AMP:,.0f} 倍に拡大（黒の点線＝変形前の形）')
        return []

    if os.environ.get('PREVIEW'):                  # 試し：指定した時刻の1コマだけ PNG に（例 PREVIEW=250）
        draw(int(os.environ['PREVIEW']) // 5 // STEP); fig.savefig(os.path.join(W, f'39_preview_{mode}_{tag}.png'), dpi=80); plt.close(fig); continue
    ani = FuncAnimation(fig, draw, frames=len(TIMES[::STEP]), blit=False)
    out = os.path.join(IMG, f'39_アニメ_{mode}_{tag}.gif')
    ani.save(out, writer=PillowWriter(fps=6), dpi=80)
    plt.close(fig); print(out, f'{os.path.getsize(out) / 1e6:.1f} MB', flush=True)

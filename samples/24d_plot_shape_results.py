# -*- coding: utf-8 -*-
"""【試験3の図】形を変えた答え合わせ：テスト3ケースそれぞれで、時間変化を正解（実際の計算）と3手法で比べる
  図 38_形を変えた答え合わせ_A/B/C.png：①ヒーター中央の外側の点の温度 ②同じ点の外向きの変形 ③最大変形量 ④最大応力
実行: ../.venv/bin/python 24d_plot_shape_results.py"""
import os, json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fm.fontManager.addfont(fp)
plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name(); plt.rcParams['font.size'] = 15
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.join(HERE, '..', '_work'); IMG = os.path.join(HERE, '..', 'docs', 'img')
S = json.load(open(os.path.join(W, '24_shape_summary.json'), encoding='utf-8')); T = list(range(0, 601, 5))
col = {'mlp': '#c4471d', 'pix2pix': '#6a3fa0', 'transolver': '#2c7a4c'}; lab = {'mlp': '全結合NN', 'pix2pix': 'pix2pix', 'transolver': 'Transolver'}
cases = {'S125_Q15': ('A', '直径 ×1.25・ヒーター 15 W（形は学習した範囲の中）'),
         'S200_Q15': ('B', '直径 ×2.0・ヒーター 15 W（全然違う大きさ）'),
         'S200_Q25': ('C', '直径 ×2.0・ヒーター 25 W（形も熱量も学習した範囲の外）')}
panels = [('probeT', 'ヒーター中央の外側の点：温度 [℃]'), ('probeUr', '同じ点：外向きの変形 [µm]'),
          ('maxD', '最大変形量 [µm]'), ('maxM', '最大応力（ミーゼス）[MPa]')]
for k, (tag, title) in cases.items():
    fig, ax = plt.subplots(2, 2, figsize=(14, 10.5)); ax = ax.ravel()
    for a, (q, yl) in zip(ax, panels):
        a.axvspan(0, 300, color='#fff3e0')
        a.plot(T, S['mlp'][k + '_curves'][q + '_true'], '-', color='#4a525a', lw=4, label='正解（実際に計算）')
        for m, mk in [('mlp', 'x'), ('pix2pix', '^'), ('transolver', 'o')]:
            a.plot(T[::3], np.array(S[m][k + '_curves'][q + '_pred'])[::3], mk, color=col[m], ms=8, mfc='none' if mk != 'x' else col[m], mew=2, label=lab[m])
        a.set_title(yl, fontsize=16, loc='left'); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
    ax[0].legend(fontsize=13, loc='lower right')
    err = '、'.join(f"{lab[m]} {S[m][k]['disp_rel_pct']:.1f}%" for m in ('mlp', 'pix2pix', 'transolver'))
    fig.suptitle(f'答え合わせ {tag}：{title}\n変形の誤差（全節点の平均）：{err}', fontsize=17)
    fig.tight_layout(); fig.savefig(os.path.join(IMG, f'38_形を変えた答え合わせ_{tag}.png'), dpi=110); plt.close()
print('ok')

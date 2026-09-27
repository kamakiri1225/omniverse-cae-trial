# -*- coding: utf-8 -*-
"""
【解説図】PhysicsNeMo の AI 代理モデルを、専門外の人にもわかるように説明する図を2枚作る
  29_AI代理モデルのしくみ.png   … 今の計算と AI 代理モデルの違い、試験の分け方
  28_PhysicsNeMo代理モデルの精度.png … 変形だけに絞り、図の中に読み方を書き込んだグラフ（置き換え）
前提: 19_physicsnemo_surrogate.py を実行済み（_work/19_surrogate_pred.npz）
実行: ../.venv/bin/python 19c_explain_figs.py
"""
import os
import json
import importlib.util
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
IMG = os.path.abspath(os.path.join(HERE, '..', 'docs', 'img'))
CASE = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
NAME = 'hollow_cylinder_thermal_expansion'
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fm.fontManager.addfont(fp)
plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
BLUE, RED, GRAY, ORANGE, GREEN = '#245b85', '#c4471d', '#8a949e', '#e07a1f', '#2c7a4c'

# ================= 図29：しくみ =================
fig, ax = plt.subplots(figsize=(16, 9.2)); ax.set_xlim(0, 16); ax.set_ylim(0, 9.2); ax.axis('off')


def box(x, y, w, h, t, fc, fs=13, tc='white'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.04', fc=fc, ec='none'))
    ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', color=tc, fontsize=fs)


def arrow(x0, y0, x1, y1, c='#777', lw=2.5):
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='-|>', lw=lw, color=c))


ax.text(0.2, 8.8, 'AI 代理モデルとは：過去の計算結果から「答えの出し方」を覚えさせ、計算の代わりに一瞬で答えさせる', fontsize=17)
# 今
ax.text(0.3, 8.05, '今：条件が変わるたびに計算する', fontsize=14, color=GRAY)
box(0.3, 6.75, 2.6, 1.0, '温度の分布\n（入力）', '#9aa3ad')
arrow(3.0, 7.25, 4.1, 7.25)
box(4.2, 6.75, 3.0, 1.0, 'FrontISTR で計算\n1回 1.42 秒', GRAY)
arrow(7.3, 7.25, 8.4, 7.25)
box(8.5, 6.75, 2.8, 1.0, '変形・応力\n（答え）', '#9aa3ad')
ax.text(11.6, 7.25, 'この部品は小さいので1.4秒。\n実務の大きな解析は1回に数時間かかる', fontsize=11.5, va='center', color='#51606d')
# AI
ax.text(0.3, 5.9, 'AI 代理モデル：①過去の結果で学習 → ②あとは一瞬で答える', fontsize=14, color=BLUE)
box(0.3, 4.5, 2.6, 1.05, '過去の計算結果\n（温度と答えの組）', '#7da3c4')
arrow(3.0, 5.02, 4.1, 5.02)
box(4.2, 4.5, 3.0, 1.05, '① 学習\nPhysicsNeMo（約9秒）', BLUE)
arrow(5.7, 4.45, 5.7, 3.85, BLUE)
box(0.3, 2.75, 2.6, 1.0, '新しい温度の分布', '#9aa3ad')
arrow(3.0, 3.25, 4.1, 3.25)
box(4.2, 2.75, 3.0, 1.0, '② AI が予測\n1組 約 0.01 ms', BLUE)
arrow(7.3, 3.25, 8.4, 3.25)
box(8.5, 2.75, 2.8, 1.0, '変形・応力\n（予測した答え）', '#7da3c4')
ax.text(11.6, 3.25, '計算ソフトを動かさずに答えが出る。\nただし、覚えた範囲の外は苦手', fontsize=11.5, va='center', color='#51606d')
# 試験の分け方
ax.text(0.3, 2.05, 'どう確かめたか：121回分（0〜600秒、5秒おき）の計算結果の一部だけで学習させ、残りを予測させて答え合わせ', fontsize=13)
tl = [(0.3, 1.2, 'A：間の時刻', [(t, t % 10 == 0) for t in range(0, 601, 5)]),
      (0.3, 0.35, 'B：未知の状況', [(t, t <= 300) for t in range(0, 601, 5)])]
for x0, y0, lab, pts in tl:
    ax.text(x0, y0 + 0.25, lab, fontsize=12.5, va='center')
    for t, learn in pts:
        xx = 2.3 + t / 600 * 9.0
        ax.plot(xx, y0 + 0.25, 'o' if learn else 'x', color=BLUE if learn else RED, ms=5 if learn else 5, mew=1.5)
ax.add_patch(plt.Rectangle((2.3, 0.2), 4.5, 1.35, fc='#fff3e0', ec='none', zorder=0))
ax.text(4.55, 1.62, 'ヒーター ON（温まる）', ha='center', fontsize=10.5, color=ORANGE)
ax.text(9.05, 1.62, 'ヒーター OFF（冷める）', ha='center', fontsize=10.5, color='#51606d')
ax.plot(11.8, 1.45, 'o', color=BLUE, ms=6); ax.text(12.0, 1.45, '学習に使った時刻', va='center', fontsize=11)
ax.plot(11.8, 1.0, 'x', color=RED, ms=7, mew=2); ax.text(12.0, 1.0, 'AI に予測させた時刻（答えは見せていない）', va='center', fontsize=11)
ax.text(11.8, 0.45, 'A＝覚えた時刻の「間」を当てる\nB＝温まる所だけ覚えて「冷める所」を当てる', va='center', fontsize=11, color='#51606d')
fig.savefig(os.path.join(IMG, '29_AI代理モデルのしくみ.png'), dpi=130, bbox_inches='tight'); plt.close()

# ================= 図28：読み方つきのグラフ =================
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)
Z = np.load(os.path.join(WORK, '19_surrogate_pred.npz')); TIMES = [int(t) for t in Z['times']]
S = json.load(open(os.path.join(WORK, '19_surrogate_summary.json'), encoding='utf-8'))
true = []
for t in TIMES:
    _, res = fr.parse_res(os.path.join(CASE, f't_{t}', f'{NAME}.res.0.1'))
    true.append(np.linalg.norm(res['DISPLACEMENT'][:, :3], axis=1).max() * 1e6)
true = np.array(true); N = len(res['DISPLACEMENT'])
fig, axs = plt.subplots(1, 2, figsize=(16, 6.2))
for a, key, ttl in [(axs[0], 'A_内挿', 'A：覚えた時刻の「間」を当てる'), (axs[1], 'B_未知の状況', 'B：温まる所だけ覚えて「冷める所」を当てる')]:
    te = list(Z[f'{key}_idx']); tr = [i for i in range(len(TIMES)) if i not in te]
    P = Z[f'{key}_pred'][:, :3 * N].reshape(len(te), N, 3); pm = np.linalg.norm(P, axis=2).max(1)
    a.axvspan(0, 300, color='#fff3e0', zorder=0)
    a.plot(TIMES, true, '-', color=GRAY, lw=2.5, label='正解（FrontISTR の計算）', zorder=1)
    a.plot([TIMES[i] for i in tr], true[tr], 'o', ms=4, color=BLUE, label='学習に使った時刻', zorder=2)
    a.plot([TIMES[i] for i in te], pm, 'x', ms=7, mew=2, color=RED, label='AI の予測（答えは見せていない）', zorder=3)
    a.set_title(ttl, fontsize=14); a.set_xlabel('時間 [秒]（0〜300秒ヒーターON、300秒以降OFF）'); a.set_ylabel('一番大きく動いた所の変形量 [µm]')
    a.grid(alpha=.3); a.set_ylim(-0.3, 10)
e = S['A_内挿']['disp_rel_err_pct']
axs[0].annotate(f'赤い × が灰色の線にぴったり重なる\n＝ AI が正しく当てている（誤差 {e:.1f}%）', xy=(420, 5.05), xytext=(250, 8.2), fontsize=12.5, color=GREEN,
                arrowprops=dict(arrowstyle='->', color=GREEN, lw=2), bbox=dict(fc='white', ec=GREEN, boxstyle='round,pad=0.4'))
axs[0].legend(loc='lower right', fontsize=10.5)
e = S['B_未知の状況']['disp_rel_err_pct']
axs[1].annotate(f'正解は下がって落ち着くのに、AI は上がり続ける\n＝ 覚えていない状況は当てられない（誤差 {e:.0f}%）', xy=(470, 8.9), xytext=(40, 8.6), fontsize=12.5, color=RED,
                arrowprops=dict(arrowstyle='->', color=RED, lw=2), bbox=dict(fc='white', ec=RED, boxstyle='round,pad=0.4'))
axs[1].text(310, 3.6, 'AI は「冷めると縮む」という\n物理を知らず、温まる時の\n傾向をそのまま伸ばした', fontsize=11.5, color='#51606d')
fig.suptitle('PhysicsNeMo で作った AI の答え合わせ：覚えた範囲の中は正確、範囲の外は外れる', fontsize=15)
fig.tight_layout(); fig.savefig(os.path.join(IMG, '28_PhysicsNeMo代理モデルの精度.png'), dpi=130); plt.close()
print('ok')

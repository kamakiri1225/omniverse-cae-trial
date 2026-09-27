# -*- coding: utf-8 -*-
"""
【経営層向けデモ】設計判定レポートの自動生成

上司に見せるべきは「技術」ではなく「人がやっていた判断が自動で出てくる」こと。

従来:
  ParaViewで流体結果を開く → 最高温度を目で読む → メモ
  ParaViewで構造結果を開く → 最大応力を目で読む → メモ
  位置を見比べる → 判定を考える → Excelに転記 → 報告書に貼る
  （所要 30分〜1時間。データが更新されるたび全部やり直し）

これ:
  コマンド1つ。数秒。判定つきレポート画像が出る。
  データが更新されたら、もう一度実行するだけ。
  → この作業をAIエージェントに任せられる

実行: ../.venv/bin/python 13_auto_report.py
"""
import os
import time
import datetime
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager, gridspec
from pxr import Usd, UsdGeom

T_START = time.perf_counter()

fp = '/home/kamakiri/.fonts/NotoSansCJKjp-Regular.otf'
font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = 'Noto Sans CJK JP'

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
SCENE = os.path.join(WORK, '12_hollow_cylinder_coupled.usda')

# ===== 設計基準（本来は社内規格から） =====
T_LIMIT_K = 323.15          # 許容温度 50℃
STRESS_LIMIT_MPA = 100.0    # 許容応力 100 MPa

stage = Usd.Stage.Open(SCENE)
xf = UsdGeom.XformCache(Usd.TimeCode(1))


def gather(root, pv, per_face, tc):
    C, V = [], []
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh) or not prim.GetPath().pathString.startswith(root):
            continue
        m = UsdGeom.Mesh(prim)
        pts = np.asarray(m.GetPointsAttr().Get(tc), dtype=float)
        cnt = np.asarray(m.GetFaceVertexCountsAttr().Get())
        idx = np.asarray(m.GetFaceVertexIndicesAttr().Get())
        A = np.array(xf.GetLocalToWorldTransform(prim)).T
        pts = (A[:3, :3] @ pts.T).T + A[:3, 3]
        st = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        ctr = np.add.reduceat(pts[idx], st, axis=0) / cnt[:, None]
        q = UsdGeom.PrimvarsAPI(prim).GetPrimvar(pv)
        if not q or not q.HasValue():
            continue
        v = np.asarray(q.Get(tc))
        if not per_face:
            v = np.add.reduceat(v[idx], st) / cnt
        C.append(ctr); V.append(v)
    return np.vstack(C), np.concatenate(V)


Cf, T = gather('/World/Thermal_OpenFOAM', 'T', True, Usd.TimeCode(2))
Cs, S = gather('/World/Structure_FrontISTR', 'mises', False, Usd.TimeCode(1))
S_MPa = S / 1e6

t_max, t_pos = T.max(), Cf[int(np.argmax(T))] * 1000
s_max, s_pos = S_MPa.max(), Cs[int(np.argmax(S_MPa))] * 1000
t_ok, s_ok = t_max <= T_LIMIT_K, s_max <= STRESS_LIMIT_MPA
overall = t_ok and s_ok

# ===================== レポート作図 =====================
fig = plt.figure(figsize=(12.5, 8.6), dpi=140)
gs = gridspec.GridSpec(3, 2, height_ratios=[0.5, 3.0, 1.5], hspace=0.35, wspace=0.18)

# --- ヘッダ ---
ax = fig.add_subplot(gs[0, :]); ax.axis('off')
ax.text(0.0, 0.72, '熱・構造 連成解析 自動判定レポート', fontsize=19, fontweight='bold')
ax.text(0.0, 0.18, '対象: 中空円筒（内径20 / 外径37.5 / 高さ100.5 mm）　'
                   '解析: OpenFOAM（熱）＋ FrontISTR（構造）', fontsize=10.5, color='#444')
ax.text(1.0, 0.72, datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
        fontsize=10, ha='right', color='#666')

# --- 温度 ---
ax1 = fig.add_subplot(gs[1, 0])
sc1 = ax1.scatter(Cf[:, 0] * 1000, Cf[:, 2] * 1000, c=T, s=2.5, cmap='coolwarm', linewidths=0)
ax1.scatter(t_pos[0], t_pos[2], s=220, facecolors='none', edgecolors='k', lw=2)
ax1.annotate(f'最高 {t_max:.2f} K', xy=(t_pos[0], t_pos[2]),
             xytext=(-30, t_pos[2] + 30), fontsize=10.5, fontweight='bold',
             bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='k', alpha=0.9),
             arrowprops=dict(arrowstyle='->', lw=1.4))
plt.colorbar(sc1, ax=ax1, label='温度 [K]', shrink=0.85, pad=0.03)
ax1.set_title('① 温度分布（OpenFOAM）', fontsize=12, fontweight='bold')
ax1.set_xlabel('x [mm]'); ax1.set_ylabel('z [mm]'); ax1.set_aspect('equal'); ax1.set_xlim(-52, 52)

# --- 応力 ---
ax2 = fig.add_subplot(gs[1, 1])
sc2 = ax2.scatter(Cs[:, 0] * 1000, Cs[:, 2] * 1000, c=S_MPa, s=4, cmap='viridis', linewidths=0)
ax2.scatter(s_pos[0], s_pos[2], s=220, facecolors='none', edgecolors='r', lw=2)
ax2.annotate(f'最大 {s_max:.2f} MPa', xy=(s_pos[0], s_pos[2]),
             xytext=(-32, s_pos[2] + 30), fontsize=10.5, fontweight='bold', color='darkred',
             bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='darkred', alpha=0.9),
             arrowprops=dict(arrowstyle='->', lw=1.4, color='darkred'))
plt.colorbar(sc2, ax=ax2, label='ミーゼス応力 [MPa]', shrink=0.85, pad=0.03)
ax2.set_title('② 応力分布（FrontISTR）', fontsize=12, fontweight='bold')
ax2.set_xlabel('x [mm]'); ax2.set_ylabel('z [mm]'); ax2.set_aspect('equal'); ax2.set_xlim(-52, 52)

# --- 判定表 ---
ax3 = fig.add_subplot(gs[2, :]); ax3.axis('off')
rows = [
    ['項目', '結果', '発生位置 (x, y, z) mm', '許容値', '余裕', '判定'],
    ['最高温度', f'{t_max:.2f} K ({t_max-273.15:.1f} ℃)',
     f'({t_pos[0]:.1f}, {t_pos[1]:.1f}, {t_pos[2]:.1f})',
     f'{T_LIMIT_K:.2f} K', f'{T_LIMIT_K - t_max:.2f} K', '合格' if t_ok else '不合格'],
    ['最大応力', f'{s_max:.3f} MPa',
     f'({s_pos[0]:.1f}, {s_pos[1]:.1f}, {s_pos[2]:.1f})',
     f'{STRESS_LIMIT_MPA:.0f} MPa', f'{STRESS_LIMIT_MPA - s_max:.1f} MPa',
     '合格' if s_ok else '不合格'],
]
tbl = ax3.table(cellText=rows[1:], colLabels=rows[0], loc='upper center',
                cellLoc='center', colWidths=[0.13, 0.19, 0.24, 0.13, 0.14, 0.11])
tbl.auto_set_font_size(False); tbl.set_fontsize(10.5); tbl.scale(1, 1.9)
for j in range(6):
    tbl[0, j].set_facecolor('#3B6FB6'); tbl[0, j].set_text_props(color='white', weight='bold')
for i, ok in enumerate([t_ok, s_ok], start=1):
    tbl[i, 5].set_facecolor('#D9EAD3' if ok else '#F4CCCC')
    tbl[i, 5].set_text_props(weight='bold', color='#1E6B34' if ok else '#A61B1B')

ax3.text(0.5, 0.20, f'総合判定：{"合格（設計基準を満たす）" if overall else "不合格（要対策）"}',
         fontsize=15, fontweight='bold', ha='center',
         color='#1E6B34' if overall else '#A61B1B', transform=ax3.transAxes)

elapsed = time.perf_counter() - T_START
ax3.text(0.5, 0.02,
         f'このレポートは統合シーン（{os.path.basename(SCENE)} / '
         f'{os.path.getsize(SCENE)}バイト）から {elapsed:.1f} 秒で自動生成されました。'
         f'　従来の手作業：約30〜60分',
         fontsize=9.5, ha='center', color='#555', transform=ax3.transAxes)

out = os.path.join(WORK, '13_auto_report.png')
plt.savefig(out, facecolor='white', bbox_inches='tight')
print(f'✅ レポート生成: {out}')
print(f'   所要時間 {elapsed:.2f} 秒')
print(f'   最高温度 {t_max:.2f} K  最大応力 {s_max:.3f} MPa  総合判定 {"合格" if overall else "不合格"}')

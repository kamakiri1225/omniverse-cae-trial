# -*- coding: utf-8 -*-
"""図19：Omniverse に入っている道具（使った／使えなかった の印つき）
実行: cd docs/img && ../../.venv/bin/python _make_fig19.py"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fm.fontManager.addfont(fp)
plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
U, P, X, N = 'used', 'part', 'no', 'none'      # 使った／一部（小型再現）／このPCでは不可／未着手
cols = [('集める', '#245b85', [('OpenUSD', '共通の3D形式', U), ('CAD変換', 'CATIA・NX・STEP等→USD', N), ('kit-cae', 'CAE結果の読込・表示', U), ('Kit SDK', 'アプリの土台', U)]),
        ('見せる', '#4a7fb0', [('RTX描画', 'リアルタイムで高品質', U), ('Streaming', 'ブラウザへ配信', N), ('XR', 'Apple Vision Pro 等', N)]),
        ('動かす', '#6a3fa0', [('PhysX', '物理（剛体・柔体）', N), ('Warp', 'GPUで自作計算', U), ('Isaac Sim', 'ロボットの検証・学習', N), ('Sensor RTX', 'カメラ・LiDARを再現', N)]),
        ('予測する・学ぶ', '#c4471d', [('PhysicsNeMo', 'AI代理モデル：誤差0.2%', U), ('CAE Blueprint', '16GB必要→小型に再現', P), ('Replicator', '検査AI用画像を自動生成', U), ('Cosmos', '約32.5GB必要→不可', X)]),
        ('現実を取り込む', '#2c7a4c', [('NuRec', '写真・スキャン→3D', N), ('センサ・実験値', '熱電対を同じ世界へ', U)]),
        ('大きくする', '#8f6400', [('Mega', '工場・ロボット群の検証', N), ('DSX', 'AIデータセンター設計', N)])]
MARK = {U: ('●', '#e2f1e7'), P: ('◐', '#faf0d5'), X: ('×', '#f3e3e0'), N: ('○', '#f4f6f7')}
fig, ax = plt.subplots(figsize=(17, 7.9)); ax.set_xlim(0, 18); ax.set_ylim(-0.3, 7.6); ax.axis('off')
ax.text(0.2, 7.2, 'Omniverse に入っている道具と、今回の試行結果', fontsize=20)
ax.text(0.2, 6.75, '● 使った　◐ 小型に再現　× このPC（GPU 8GB）では動かない　○ まだ使っていない　／　全部 OpenUSD の上でつながる', fontsize=12, color='#51606d')
for i, (t, c, items) in enumerate(cols):
    x = 0.2 + i * 2.95
    ax.add_patch(FancyBboxPatch((x, 5.6), 2.75, 0.75, boxstyle='round,pad=0.03', fc=c, ec='none'))
    ax.text(x + 1.37, 5.97, t, ha='center', va='center', color='white', fontsize=15)
    for j, (nm, ds, st) in enumerate(items):
        y = 4.6 - j * 1.05; mk, fc = MARK[st]
        ax.add_patch(FancyBboxPatch((x, y), 2.75, 0.85, boxstyle='round,pad=0.03', fc=fc, ec=c, lw=1.2))
        ax.text(x + 0.15, y + 0.57, f'{mk} {nm}', va='center', fontsize=11.5, color='#17222c')
        ax.text(x + 0.42, y + 0.22, ds, va='center', fontsize=9.3, color='#51606d')
ax.add_patch(FancyBboxPatch((0.2, -0.2), 17.45, 0.55, boxstyle='round,pad=0.03', fc='#245b85', ec='none'))
ax.text(8.9, 0.07, 'OpenUSD：CAD・解析結果・設備・ロボット・センサ値を、同じ座標・同じ時間で1つの世界に置く共通の言葉', ha='center', va='center', color='white', fontsize=13)
fig.savefig('19_Omniverseに入っている道具.png', dpi=130, bbox_inches='tight')
print('ok')

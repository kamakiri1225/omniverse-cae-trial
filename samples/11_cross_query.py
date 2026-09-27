# -*- coding: utf-8 -*-
"""
【デモ】「1つの空間に乗る」とは何か ― 別ソルバをまたぐ質問に答える

統合前（別々のファイル）では、次の質問はどれも答えられない。
座標の基準が別々で、お互いの存在を知らないため。

  Q1. 構造部品は流体タンクからどれだけ離れているか
  Q2. 部品の直下の流体温度は何度か
  Q3. 応力が最大の場所の、直近の流体温度は何度か
  Q4. 部品は流体の高温域の真上にあるか

統合後（共通座標系）なら、すべて計算で答えられる。
これが「1つの空間に乗る」ということ。

前提: 10_openfoam_plus_frontistr.py を先に実行して統合シーンを作っておく
実行: ../.venv/bin/python 11_cross_query.py [高温とみなす閾値K]
"""
import os
import sys
import numpy as np
from pxr import Usd, UsdGeom

HERE = os.path.dirname(os.path.abspath(__file__))
SCENE = os.path.abspath(os.path.join(HERE, '..', '_work', '10_multiphysics_scene.usda'))
HOT_K = float(sys.argv[1]) if len(sys.argv) > 1 else 303.0
TC = Usd.TimeCode(1)

if not os.path.exists(SCENE):
    raise SystemExit('先に 10_openfoam_plus_frontistr.py を実行してください')

stage = Usd.Stage.Open(SCENE)
xform_cache = UsdGeom.XformCache(TC)


def gather(root, pvname, per_face):
    """指定サブツリーの全メッシュから「面の重心（ワールド座標）」と「面の値」を集める。

    ワールド座標に直すのが肝。各データは自分のローカル座標を持っているので、
    シーンに配置された変換行列を掛けて初めて共通の土俵に乗る。
    """
    centers, values = [], []
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        if not prim.GetPath().pathString.startswith(root):
            continue
        mesh = UsdGeom.Mesh(prim)
        pts = np.asarray(mesh.GetPointsAttr().Get(TC), dtype=float)
        cnt = np.asarray(mesh.GetFaceVertexCountsAttr().Get())
        idx = np.asarray(mesh.GetFaceVertexIndicesAttr().Get())

        M = np.array(xform_cache.GetLocalToWorldTransform(prim)).T   # ← ワールドへ
        pts = (M[:3, :3] @ pts.T).T + M[:3, 3]

        starts = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        ctr = np.add.reduceat(pts[idx], starts, axis=0) / cnt[:, None]

        pv = UsdGeom.PrimvarsAPI(prim).GetPrimvar(pvname)
        if not pv or not pv.HasValue():
            continue
        v = np.asarray(pv.Get(TC))
        if not per_face:                       # 節点値 → 面の平均値に変換
            v = np.add.reduceat(v[idx], starts) / cnt
        centers.append(ctr)
        values.append(v)
    return np.vstack(centers), np.concatenate(values)


def nearest(A, B, block=400):
    """A の各点に最も近い B の点（総当たり・ブロック分割でメモリを節約）"""
    idx = np.empty(len(A), dtype=int)
    dist = np.empty(len(A))
    for s in range(0, len(A), block):
        d = np.linalg.norm(B[None, :, :] - A[s:s + block, None, :], axis=2)
        idx[s:s + block] = d.argmin(1)
        dist[s:s + block] = d.min(1)
    return dist, idx


# --- データを共通座標で取得 --------------------------------------------------
Cf, T = gather('/World/Fluid_OpenFOAM', 'T', per_face=True)         # 流体: 温度[K]
Cs, S = gather('/World/Structure_FrontISTR', 'mises', per_face=False)  # 構造: 応力[Pa]

print(f'統合シーン : {os.path.basename(SCENE)}')
print(f'  流体(OpenFOAM) : 面 {len(T):,} / T {T.min():.2f}〜{T.max():.2f} K')
print(f'  構造(FrontISTR): 面 {len(S):,} / MISES {S.min()/1e6:.2f}〜{S.max()/1e6:.2f} MPa')

print('\n' + '=' * 58)
print(' 統合前は答えられなかった質問（＝2つのデータの関係を聞く質問）')
print('=' * 58)

d, i = nearest(Cs, Cf)

print(f'\nQ1. 構造は流体タンクからどれだけ離れているか')
print(f'    → 最短 {d.min()*1000:.1f} mm / 平均 {d.mean()*1000:.1f} mm')
print(f'    ＝ 実務では「干渉チェック」に相当')

print(f'\nQ2. 構造の直下あたりの流体温度は')
print(f'    → {T[i].min():.2f} 〜 {T[i].max():.2f} K （平均 {T[i].mean():.2f} K）')
print(f'    ＝ 実務では「熱影響の評価」に相当')

k = int(np.argmax(S))
print(f'\nQ3. 応力が最大の場所の、直近の流体温度は')
print(f'    → 応力 {S[k]/1e6:.1f} MPa @ {Cs[k].round(3)}')
print(f'       直近の流体温度 {T[i[k]]:.2f} K @ {Cf[i[k]].round(3)}')
print(f'    ＝ 実務では「弱点が熱源の近くにないかの確認」に相当')

hot = Cf[T > HOT_K]
inside = ((hot[:, 0] >= Cs[:, 0].min()) & (hot[:, 0] <= Cs[:, 0].max()) &
          (hot[:, 1] >= Cs[:, 1].min()) & (hot[:, 1] <= Cs[:, 1].max())).sum()
print(f'\nQ4. 構造は流体の高温域(>{HOT_K:g}K)の真上にあるか')
print(f'    → 構造のXY範囲内にある高温面 {inside} 個 / 高温面 全{len(hot)} 個')
print(f'    → {"YES（熱い領域の上）" if inside > 0 else "NO（高温域の外）"}')
print(f'    ＝ 実務では「配置の妥当性判断」に相当')

print(f'''
{"=" * 58}
 まとめ
{"=" * 58}
  これらは全て「2つのデータの関係」を問う質問であり、
  片方のデータだけを見ていても絶対に答えが出ない。

  「同じものさしに乗る」とは、こうした“またぐ質問”が
  計算可能になるということ。

  そして AI エージェントに
    「この部品、もっと下に置いても大丈夫？」
  と聞けるようになるための前提条件でもある。
  （AIは 配置を変更 → 距離を再計算 → 高温域判定 → 回答 ができる）''')

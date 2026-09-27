# -*- coding: utf-8 -*-
"""
【触り②】CAEの解析結果を OpenUSD に載せる

やること:
  1. 平板の2次元定常熱伝導を有限差分(ヤコビ法)で解く   ← CAE側
  2. 結果の温度場を USD のメッシュ + primvar として書く ← Omniverse側
  3. 時刻つき(過渡)でも書けることを確認

ポイント:
  Omniverse に CAE 結果を持ち込む = 「メッシュ + 場の値(primvar)」を USD にする、ということ。
  primvar は頂点ごと/面ごとに値を持てるので、温度・応力・速度などをそのまま載せられる。

実行: ../.venv/bin/python 02_cae_heat_to_usd.py
"""
import os
import numpy as np
from pxr import Usd, UsdGeom, Gf, Vt, Sdf

OUT = os.path.join(os.path.dirname(__file__), '..', '_work')
os.makedirs(OUT, exist_ok=True)

# ============================================================
# 1. CAE: 平板の定常熱伝導を解く（ラプラス方程式 ∇²T = 0）
# ============================================================
NX, NY = 41, 41          # 格子点数
LX, LY = 200.0, 200.0    # 板のサイズ [mm]

T = np.zeros((NY, NX))
# 境界条件: 左端 100℃、右端 0℃、上下は断熱(ノイマン)扱いを簡易に
T[:, 0] = 100.0
T[:, -1] = 0.0

def jacobi(T, n_iter=4000):
    """ヤコビ法で定常解へ。履歴も返す（過渡っぽい可視化用）"""
    hist = []
    for it in range(n_iter):
        T_new = T.copy()
        T_new[1:-1, 1:-1] = 0.25 * (T[1:-1, 2:] + T[1:-1, :-2] + T[2:, 1:-1] + T[:-2, 1:-1])
        T_new[0, :] = T_new[1, :]       # 上端 断熱
        T_new[-1, :] = T_new[-2, :]     # 下端 断熱
        T_new[:, 0] = 100.0             # 左端 固定
        T_new[:, -1] = 0.0              # 右端 固定
        if it % 200 == 0:
            hist.append(T_new.copy())
        resid = np.max(np.abs(T_new - T))
        T = T_new
        if resid < 1e-6:
            break
    hist.append(T.copy())
    return T, hist, it

T, hist, iters = jacobi(T)
print(f'[CAE] ヤコビ法 収束: {iters} 反復')
print(f'[CAE] 温度 min={T.min():.2f}℃  max={T.max():.2f}℃  中央={T[NY//2, NX//2]:.2f}℃')

# ============================================================
# 2. USD: メッシュを作る
# ============================================================
xs = np.linspace(0, LX, NX)
ys = np.linspace(0, LY, NY)
XX, YY = np.meshgrid(xs, ys)

# 頂点座標（Z=0の平板）
points = [Gf.Vec3f(float(XX[j, i]), float(YY[j, i]), 0.0)
          for j in range(NY) for i in range(NX)]

# 四角形フェース
face_counts, face_indices = [], []
for j in range(NY - 1):
    for i in range(NX - 1):
        v0 = j * NX + i
        face_counts.append(4)
        face_indices += [v0, v0 + 1, v0 + NX + 1, v0 + NX]

def temp_to_color(Tarr):
    """温度[0,100]→色（青→赤のカラーマップ）。可視化用"""
    t = np.clip(Tarr.ravel() / 100.0, 0.0, 1.0)
    return [Gf.Vec3f(float(v), float(0.25 * (1 - abs(2 * v - 1))), float(1 - v)) for v in t]

stage = Usd.Stage.CreateNew(os.path.join(OUT, '02_heat_plate.usda'))
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 0.001)      # mm
stage.SetStartTimeCode(0)
stage.SetEndTimeCode(len(hist) - 1)

world = UsdGeom.Xform.Define(stage, '/World')
stage.SetDefaultPrim(world.GetPrim())

mesh = UsdGeom.Mesh.Define(stage, '/World/Plate')
mesh.CreatePointsAttr(Vt.Vec3fArray(points))
mesh.CreateFaceVertexCountsAttr(Vt.IntArray(face_counts))
mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(face_indices))
mesh.CreateSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)

# --- 温度を primvar として持たせる（ここがCAE→Omniverseの肝）---
pv_api = UsdGeom.PrimvarsAPI(mesh.GetPrim())

# (a) 生データとしての温度（float配列）。解析値そのものを保持する
temp_pv = pv_api.CreatePrimvar('temperature', Sdf.ValueTypeNames.FloatArray,
                               UsdGeom.Tokens.vertex)
# (b) 表示用の色。ビューアはこれを描く
color_pv = pv_api.CreatePrimvar('displayColor', Sdf.ValueTypeNames.Color3fArray,
                                UsdGeom.Tokens.vertex)

# 時刻ごとに書き込む（＝過渡解析のアニメーション）
for t_idx, Tstep in enumerate(hist):
    temp_pv.Set(Vt.FloatArray([float(v) for v in Tstep.ravel()]), Usd.TimeCode(t_idx))
    color_pv.Set(Vt.Vec3fArray(temp_to_color(Tstep)), Usd.TimeCode(t_idx))

stage.GetRootLayer().Save()
print(f'[USD] 保存: {stage.GetRootLayer().identifier}')
print(f'[USD] 頂点 {len(points)}点 / 四角形 {len(face_counts)}面 / 時刻 {len(hist)}ステップ')

# ============================================================
# 3. 読み返して検証（別プロセスでも同じことができる）
# ============================================================
stage2 = Usd.Stage.Open(os.path.join(OUT, '02_heat_plate.usda'))
m2 = UsdGeom.Mesh(stage2.GetPrimAtPath('/World/Plate'))
pv2 = UsdGeom.PrimvarsAPI(m2.GetPrim()).GetPrimvar('temperature')

print('\n[検証] USDから読み戻した温度')
for t_idx in [0, len(hist) // 2, len(hist) - 1]:
    vals = np.array(pv2.Get(Usd.TimeCode(t_idx)))
    print(f'  t={t_idx:2d} : min={vals.min():6.2f}  max={vals.max():6.2f}  '
          f'中央={vals.reshape(NY, NX)[NY//2, NX//2]:6.2f}')

# 解析解との比較（左100℃・右0℃・上下断熱 → 厳密解は x に関して線形）
x_norm = np.linspace(0, 1, NX)
exact = 100.0 * (1.0 - x_norm)
num = T[NY // 2, :]
err = np.max(np.abs(num - exact))
print(f'\n[検証] 解析解(線形分布)との最大誤差: {err:.4f} ℃  → {"OK" if err < 0.5 else "要反復追加"}')

size_mb = os.path.getsize(os.path.join(OUT, '02_heat_plate.usda')) / 1e6
print(f'\n[参考] ファイルサイズ: {size_mb:.1f} MB（テキスト形式。usdcにすると小さくなる）')

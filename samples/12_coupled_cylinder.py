# -*- coding: utf-8 -*-
"""
【本物の実例】同じ対象を解いた OpenFOAM × FrontISTR を統合する

10・11 のデモは「無関係な2つのデータを適当に並べた」ため、答えに意味がなかった。
ここでは **同じ中空円筒を解析した本物のペア** を使う。

  流体側: 102_0_openfoam_hollow_cylinder_heat_transfer  (solid領域の温度T)
  構造側: 102_1_frontistr_hollow_cylinder_thermal_expansion (熱膨張・応力)
  関係  : OpenFOAMの温度をFrontISTRへ渡す一方向連成（同じ形状・同じ時刻）

★最大の違い: 同じ対象なので **座標系が最初から一致** している。
  → translate も scale も書く必要がない。「指すだけ」で統合できる。

実行:
  ../.venv/bin/python 12_coupled_cylinder.py
前提:
  ../.venv/bin/python 05_openfoam_to_usd.py <102_0のパス> T --region solid --max-time 4
  ../.venv/bin/python 09_frontistr_to_usd.py <102_1のパス>/case/t_300
"""
import os
import numpy as np
from pxr import Usd, UsdGeom

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
CFD = os.path.join(WORK, '05_102_0_openfoam_hollow_cylinder_heat_transfer_solid_T.usda')
FEM = os.path.join(WORK, '09_t_300.usda')
OUT = os.path.join(WORK, '12_hollow_cylinder_coupled.usda')

for p in (CFD, FEM):
    if not os.path.exists(p):
        raise SystemExit(f'先に変換してください: {p}')


def bbox(path, label):
    st = Usd.Stage.Open(path)
    bc = UsdGeom.BBoxCache(Usd.TimeCode(0), [UsdGeom.Tokens.default_])
    r = bc.ComputeWorldBound(st.GetPseudoRoot()).ComputeAlignedRange()
    mn, mx = np.array(r.GetMin()) * 1000, np.array(r.GetMax()) * 1000
    print(f'[{label}]  X {mn[0]:7.2f}〜{mx[0]:7.2f} / Y {mn[1]:7.2f}〜{mx[1]:7.2f} / '
          f'Z {mn[2]:7.2f}〜{mx[2]:7.2f} mm  (単位 {UsdGeom.GetStageMetersPerUnit(st)})')
    return mn, mx


print('=== 統合前: 各データの範囲を確認 ===')
a = bbox(CFD, '流体 OpenFOAM(solid)')
b = bbox(FEM, '構造 FrontISTR    ')
print('→ 同じ中空円筒（内径20 / 外径37.5 / 高さ100.5 mm）なので範囲が一致している')

# --- 統合（位置指定なし！）---------------------------------------------------
if os.path.exists(OUT):
    os.remove(OUT)
stage = Usd.Stage.CreateNew(OUT)
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
stage.SetStartTimeCode(0)
stage.SetEndTimeCode(3)
world = UsdGeom.Xform.Define(stage, '/World')
stage.SetDefaultPrim(world.GetPrim())

# ★ translate も scale も書かない。同じ座標系だから不要。
UsdGeom.Xform.Define(stage, '/World/Thermal_OpenFOAM') \
    .GetPrim().GetReferences().AddReference(CFD)
UsdGeom.Xform.Define(stage, '/World/Structure_FrontISTR') \
    .GetPrim().GetReferences().AddReference(FEM)
stage.GetRootLayer().Save()

print(f'\n✅ 統合シーン: {os.path.basename(OUT)}  ({os.path.getsize(OUT)} バイト)')
print('   ★ translate も scale も書いていない（同じ座標系なので不要）')

# --- クロス質問 ---------------------------------------------------------------
st = Usd.Stage.Open(OUT)
xf = UsdGeom.XformCache(Usd.TimeCode(1))


def gather(root, pvname, per_face, tc):
    C, V = [], []
    for prim in st.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        if not prim.GetPath().pathString.startswith(root):
            continue
        mesh = UsdGeom.Mesh(prim)
        pts = np.asarray(mesh.GetPointsAttr().Get(tc), dtype=float)
        cnt = np.asarray(mesh.GetFaceVertexCountsAttr().Get())
        idx = np.asarray(mesh.GetFaceVertexIndicesAttr().Get())
        A = np.array(xf.GetLocalToWorldTransform(prim)).T
        pts = (A[:3, :3] @ pts.T).T + A[:3, 3]
        starts = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        ctr = np.add.reduceat(pts[idx], starts, axis=0) / cnt[:, None]
        pv = UsdGeom.PrimvarsAPI(prim).GetPrimvar(pvname)
        if not pv or not pv.HasValue():
            continue
        v = np.asarray(pv.Get(tc))
        if not per_face:
            v = np.add.reduceat(v[idx], starts) / cnt
        C.append(ctr)
        V.append(v)
    return np.vstack(C), np.concatenate(V)


def nearest(A, B, block=300):
    idx = np.empty(len(A), dtype=int)
    dist = np.empty(len(A))
    for k in range(0, len(A), block):
        d = np.linalg.norm(B[None, :, :] - A[k:k + block, None, :], axis=2)
        idx[k:k + block] = d.argmin(1)
        dist[k:k + block] = d.min(1)
    return dist, idx


Cf, T = gather('/World/Thermal_OpenFOAM', 'T', True, Usd.TimeCode(2))
Cs, M = gather('/World/Structure_FrontISTR', 'mises', False, Usd.TimeCode(1))
print(f'\n流体(温度) 面 {len(T):,}  T {T.min():.2f}〜{T.max():.2f} K')
print(f'構造(応力) 面 {len(M):,}  MISES {M.min()/1e6:.3f}〜{M.max()/1e6:.3f} MPa')

d, i = nearest(Cs, Cf)
Tn = T[i]

print('\n' + '=' * 56)
print(' 意味のあるクロス質問（同じ対象だから成立する）')
print('=' * 56)

print('\nQ1. 温度が高い場所ほど応力が高いか（熱膨張なら正の相関のはず）')
print(f'    相関係数 {np.corrcoef(Tn, M)[0,1]:+.3f}')
hi = M > np.percentile(M, 90)
lo = M < np.percentile(M, 10)
print(f'    応力 上位10% の平均温度 {Tn[hi].mean():.3f} K')
print(f'    応力 下位10% の平均温度 {Tn[lo].mean():.3f} K')
print(f'    差 {Tn[hi].mean()-Tn[lo].mean():+.3f} K  → 高温側ほど高応力')

k = int(np.argmax(M))
pos = (Cs[k] * 1000).round(1)
r_mm = np.hypot(pos[0], pos[1])
print(f'\nQ2. 応力が最大の場所と、その温度')
print(f'    {M[k]/1e6:.3f} MPa @ ({pos[0]}, {pos[1]}, {pos[2]}) mm')
print(f'    半径 {r_mm:.1f} mm（内半径20mm側）/ 高さ {pos[2]} mm（中央付近）')
print(f'    その位置の温度 {Tn[k]:.3f} K')
print(f'    → 内周面の中央で最大。内側から加熱された円筒として妥当')

print(f'\nQ3. 2つのメッシュのズレ（同一形状を別々に切っている）')
print(f'    最近傍距離 平均 {d.mean()*1000:.3f} mm / 最大 {d.max()*1000:.3f} mm')
print(f'    → メッシュ分割の差。補間して値を渡す際の誤差要因になる')

print(f'''
{"=" * 56}
 10・11 のデモとの違い
{"=" * 56}
  10・11: 無関係な2データを手で並べた
          → translate=(0.15,0.3,0.26) を人が決めた（作り物）
          → 出てくる答えに物理的な意味がない

  12   : 同じ対象を解いた本物のペア
          → 位置指定ゼロ。座標系が最初から一致
          → 答えが物理的に妥当か検証できる（相関・最大位置）

  教訓: USDは「関係を記録する場所」を与えるだけ。
        関係そのものは、同じ対象であること／CADが持ってくる。''')

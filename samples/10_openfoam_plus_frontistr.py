# -*- coding: utf-8 -*-
"""
【本命デモ】OpenFOAM（流体）＋ FrontISTR（構造）を1つのシーンに並べる

これが Omniverse / OpenUSD のいちばんの売り。
別々のソルバの結果を、変換もコピーもせずに「指して、置く」だけで1つの空間に統合する。

  - 流体: 05_ana001_buoyantPimple_temp_001_T.usda （OpenFOAM 昇温解析・温度）
  - 構造: 09_20260707_biMetal.usda                （FrontISTR バイメタル・ミーゼス応力）

実行: ../.venv/bin/python 10_openfoam_plus_frontistr.py
"""
import os
import numpy as np
from pxr import Usd, UsdGeom, Gf, Sdf, Vt

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
CFD = os.path.join(WORK, '05_ana001_buoyantPimple_temp_001_T.usda')
FEM = os.path.join(WORK, '09_20260707_biMetal.usda')

for p, name in [(CFD, '05_openfoam_to_usd.py'), (FEM, '09_frontistr_to_usd.py')]:
    if not os.path.exists(p):
        raise SystemExit(f'先に {name} を実行してください: {p}')

# --- 各データの素性を確認（単位と大きさ）------------------------------------
def survey(path, label):
    st = Usd.Stage.Open(path)
    mpu = UsdGeom.GetStageMetersPerUnit(st)
    bc = UsdGeom.BBoxCache(Usd.TimeCode(0), [UsdGeom.Tokens.default_])
    r = bc.ComputeWorldBound(st.GetPseudoRoot()).ComputeAlignedRange()
    size = np.array(r.GetSize())
    print(f'[{label}] 単位={mpu} m/unit  寸法={size.round(4)}  '
          f'→ 実寸 {(size*mpu*1000).round(1)} mm')
    return mpu, size

print('=== 並べる前に、各データの素性を確認 ===')
mpu_cfd, size_cfd = survey(CFD, '流体 OpenFOAM')
mpu_fem, size_fem = survey(FEM, '構造 FrontISTR')

# --- シーンを組む ------------------------------------------------------------
out = os.path.join(WORK, '10_multiphysics_scene.usda')
scene = Usd.Stage.CreateNew(out)
UsdGeom.SetStageUpAxis(scene, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(scene, 1.0)        # ★シーンはメートルに統一
scene.SetStartTimeCode(0)
scene.SetEndTimeCode(4)

world = UsdGeom.Xform.Define(scene, '/World')
scene.SetDefaultPrim(world.GetPrim())

# 単位合わせ係数（自動変換されないので明示的に計算する ← 07の教訓）
k_cfd = mpu_cfd / 1.0
k_fem = mpu_fem / 1.0
print(f'\n=== 単位合わせ係数（シーンはm） ===')
print(f'   流体: ×{k_cfd}   構造: ×{k_fem}')

# 流体：そのままの位置に
flow = UsdGeom.Xform.Define(scene, '/World/Fluid_OpenFOAM')
flow.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 0.0))
flow.AddScaleOp().Set(Gf.Vec3f(k_cfd, k_cfd, k_cfd))
flow.GetPrim().GetReferences().AddReference(CFD)

# 構造：流体タンクの上に載せる（実機なら「この配管はここに付く」に相当）
fem = UsdGeom.Xform.Define(scene, '/World/Structure_FrontISTR')
fem.AddTranslateOp().Set(Gf.Vec3d(0.15, 0.30, 0.26))   # 位置合わせ
fem.AddScaleOp().Set(Gf.Vec3f(k_fem, k_fem, k_fem))
fem.GetPrim().GetReferences().AddReference(FEM)

scene.GetRootLayer().Save()
print(f'\n✅ シーン: {os.path.basename(out)}  ({os.path.getsize(out)} バイト)')

# --- 検証 --------------------------------------------------------------------
chk = Usd.Stage.Open(out)
bc = UsdGeom.BBoxCache(Usd.TimeCode(0), [UsdGeom.Tokens.default_])
print('\n=== 統合後の配置（実寸・メートル）===')
for p in ['/World/Fluid_OpenFOAM', '/World/Structure_FrontISTR']:
    r = bc.ComputeWorldBound(chk.GetPrimAtPath(p)).ComputeAlignedRange()
    mn, mx = np.array(r.GetMin()).round(3), np.array(r.GetMax()).round(3)
    print(f'  {p:<28} X:{mn[0]:6.3f}〜{mx[0]:6.3f}  '
          f'Y:{mn[1]:6.3f}〜{mx[1]:6.3f}  Z:{mn[2]:6.3f}〜{mx[2]:6.3f}')

print('\n=== 両方の物理量が同じシーンから読める ===')
for root, pvname, unit, scale in [('/World/Fluid_OpenFOAM', 'T', 'K', 1.0),
                                  ('/World/Structure_FrontISTR', 'mises', 'MPa', 1e-6)]:
    found = False
    for prim in chk.Traverse():
        if not prim.GetPath().pathString.startswith(root):
            continue
        pv = UsdGeom.PrimvarsAPI(prim).GetPrimvar(pvname)
        if pv and pv.HasValue():
            v = np.array(pv.Get(Usd.TimeCode(1)))
            print(f'  {root:<28} {pvname:<6}: {v.min()*scale:8.2f} 〜 {v.max()*scale:8.2f} {unit}')
            found = True
            break
    if not found:
        print(f'  {root:<28} {pvname}: 見つからず')

print(f'''
--- まとめ ---
  流体(OpenFOAM) {os.path.getsize(CFD)/1e6:.1f} MB + 構造(FrontISTR) {os.path.getsize(FEM)/1e6:.1f} MB
  → どちらもコピー・変換せず、{os.path.getsize(out)} バイトの「並べ方」だけで統合した。
  別ソルバ・別単位・別時間軸のデータが、1つの座標系の上で同時に扱える。
  これが「複数物理を1つの空間で見る」ということ。''')

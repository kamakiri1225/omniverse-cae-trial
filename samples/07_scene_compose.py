# -*- coding: utf-8 -*-
"""
【デモ】複数のデータを1つのシーンに並べる（USDのコンポジション）

USDの肝は「変換して混ぜる」のではなく「指して、置く」こと。
元データには一切触らず、参照(reference)と配置(transform)だけを書いた
小さなファイルを1枚作る。それだけで1つのシーンになる。

ここでは:
  - 実データ: 今日変換したOpenFOAMの昇温解析（05_..._T.usda）
  - 疑似CAD : 機械の筐体に見立てた箱（CADが無いので代用）
  - 疑似設備: 隣に置く機械B
を1つのシーンに並べ、単位と位置合わせを行う。

実行: ../.venv/bin/python 07_scene_compose.py
"""
import os
import numpy as np
from pxr import Usd, UsdGeom, Gf, Sdf, Vt

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
CFD = os.path.join(WORK, '05_ana001_buoyantPimple_temp_001_T.usda')

if not os.path.exists(CFD):
    raise SystemExit(f'先に 05_openfoam_to_usd.py を実行してください: {CFD}')

# --------------------------------------------------------------
# 1. 「疑似CAD」を作る（本来はSolidWorks等から出てくるもの）
# --------------------------------------------------------------
cad_path = os.path.join(WORK, '07_machine_housing.usda')
cad = Usd.Stage.CreateNew(cad_path)
UsdGeom.SetStageUpAxis(cad, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(cad, 0.001)     # ★CADはミリ単位（よくある）
housing = UsdGeom.Xform.Define(cad, '/Housing')
cad.SetDefaultPrim(housing.GetPrim())

# 筐体（外枠）と、その上の制御盤
for name, (sx, sy, sz), (tx, ty, tz), color in [
    ('Frame',   (520, 320, 180), (250, 150,  85), (0.62, 0.64, 0.67)),
    ('Panel',   (160, 120, 120), (130, 150, 235), (0.25, 0.30, 0.38)),
]:
    x = UsdGeom.Xform.Define(cad, f'/Housing/{name}')
    x.AddTranslateOp().Set(Gf.Vec3d(tx, ty, tz))
    x.AddScaleOp().Set(Gf.Vec3f(sx / 2.0, sy / 2.0, sz / 2.0))
    c = UsdGeom.Cube.Define(cad, f'/Housing/{name}/Geom')
    c.GetSizeAttr().Set(2.0)                    # scaleで実寸にする
    c.GetDisplayColorAttr().Set([Gf.Vec3f(*color)])
cad.GetRootLayer().Save()
print(f'[1] 疑似CAD作成: {os.path.basename(cad_path)} （単位: mm）')

# --------------------------------------------------------------
# 2. CFD結果の素性を確認（単位と大きさ）
# --------------------------------------------------------------
cfd = Usd.Stage.Open(CFD)
mpu_cfd = UsdGeom.GetStageMetersPerUnit(cfd)
bbox = UsdGeom.BBoxCache(Usd.TimeCode(0), [UsdGeom.Tokens.default_])
rng = bbox.ComputeWorldBound(cfd.GetPseudoRoot()).ComputeAlignedRange()
size_cfd = np.array(rng.GetSize())
print(f'[2] CFD結果: 単位={mpu_cfd} m/unit, 寸法={size_cfd.round(3)} (その単位で)')
print(f'    → 実寸 {(size_cfd*mpu_cfd*1000).round(1)} mm')

# --------------------------------------------------------------
# 3. 「並べ方」ファイルを書く ← ここが本体。数十行で済む
# --------------------------------------------------------------
scene_path = os.path.join(WORK, '07_factory_scene.usda')
scene = Usd.Stage.CreateNew(scene_path)
UsdGeom.SetStageUpAxis(scene, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(scene, 1.0)      # ★シーンはメートルで統一
scene.SetStartTimeCode(0)
scene.SetEndTimeCode(4)

world = UsdGeom.Xform.Define(scene, '/World')
scene.SetDefaultPrim(world.GetPrim())

# ★重要★ USDは metersPerUnit を見て自動スケールは「しない」。
#   metersPerUnit はあくまで「この数値は何メートルか」の宣言であって、変換は行われない。
#   mm(0.001)で作ったCADをm(1.0)のシーンに置くには、明示的に 0.001 倍する必要がある。
#   ここを忘れると 1000倍 ずれる（実際にこのデモで一度やらかした）。
MM_TO_M = 0.001

# --- 機械A: 筐体（mm→m のスケールを明示的にかける） ---
mA = UsdGeom.Xform.Define(scene, '/World/MachineA')
mA.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 0.0))
mA.AddScaleOp().Set(Gf.Vec3f(MM_TO_M, MM_TO_M, MM_TO_M))   # ← 単位合わせ
mA.GetPrim().GetReferences().AddReference(cad_path)     # ← 指すだけ

# --- 機械Aの中身: CFD結果（元ファイルには触らない） ---
flow = UsdGeom.Xform.Define(scene, '/World/MachineA_Flow')
flow.AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 0.02))     # ← 位置合わせ(2cm持ち上げ)
flow.GetPrim().GetReferences().AddReference(CFD)        # ← 指すだけ

# --- 機械B: 同じCADを再利用して、隣に置く ---
mB = UsdGeom.Xform.Define(scene, '/World/MachineB')
mB.AddTranslateOp().Set(Gf.Vec3d(0.75, 0.30, 0.0))      # 750mm隣・向かい合わせ用にYずらし
mB.AddRotateZOp().Set(180.0)                            # 向かい合わせ
mB.AddScaleOp().Set(Gf.Vec3f(MM_TO_M, MM_TO_M, MM_TO_M))   # ← 単位合わせ
mB.GetPrim().GetReferences().AddReference(cad_path)     # ← 同じファイルを指すだけ

# --- 床 ---
floor = UsdGeom.Mesh.Define(scene, '/World/Floor')
floor.CreatePointsAttr(Vt.Vec3fArray([
    Gf.Vec3f(-0.4, -0.4, 0), Gf.Vec3f(1.6, -0.4, 0),
    Gf.Vec3f(1.6, 0.7, 0),   Gf.Vec3f(-0.4, 0.7, 0)]))
floor.CreateFaceVertexCountsAttr(Vt.IntArray([4]))
floor.CreateFaceVertexIndicesAttr(Vt.IntArray([0, 1, 2, 3]))
floor.CreateDisplayColorAttr(Vt.Vec3fArray([Gf.Vec3f(0.88, 0.88, 0.86)]))

scene.GetRootLayer().Save()
print(f'[3] シーン作成: {os.path.basename(scene_path)} '
      f'（{os.path.getsize(scene_path)} バイト ← これだけ）')

# --------------------------------------------------------------
# 4. 検証: 参照が解決され、実寸で正しく並んでいるか
# --------------------------------------------------------------
chk = Usd.Stage.Open(scene_path)
bc = UsdGeom.BBoxCache(Usd.TimeCode(0), [UsdGeom.Tokens.default_])
print('\n[4] シーンの中身（実寸・メートル）')
for path in ['/World/MachineA', '/World/MachineA_Flow', '/World/MachineB', '/World/Floor']:
    prim = chk.GetPrimAtPath(path)
    r = bc.ComputeWorldBound(prim).ComputeAlignedRange()
    mn, mx = np.array(r.GetMin()).round(3), np.array(r.GetMax()).round(3)
    print(f'   {path:<24} X:{mn[0]:6.3f}〜{mx[0]:6.3f}  '
          f'Y:{mn[1]:6.3f}〜{mx[1]:6.3f}  Z:{mn[2]:6.3f}〜{mx[2]:6.3f}')

# CFDの温度が生きているか（参照先の時系列がそのまま使える）
meshes = [p for p in chk.Traverse()
          if p.IsA(UsdGeom.Mesh) and p.GetPath().pathString.startswith('/World/MachineA_Flow')]
if meshes:
    pv = UsdGeom.PrimvarsAPI(meshes[0]).GetPrimvar('T')
    if pv:
        v0 = np.array(pv.Get(Usd.TimeCode(0)))
        v4 = np.array(pv.Get(Usd.TimeCode(4)))
        print(f'\n[5] 参照先のCFD温度も生きている（{meshes[0].GetName()}）')
        print(f'    t=0: {v0.min():.2f}〜{v0.max():.2f} K   '
              f't=4: {v4.min():.2f}〜{v4.max():.2f} K')

total = sum(os.path.getsize(p) for p in [cad_path, CFD])
print(f'\n--- まとめ ---')
print(f'  元データ合計       : {total/1e6:.1f} MB（コピーしていない）')
print(f'  書いた「並べ方」   : {os.path.getsize(scene_path)/1024:.1f} KB')
print(f'  → 指して・置くだけでシーンができる、というのがUSDのやり方')
print('''
--- ハマりどころ（実際にやらかした）---
  USDは metersPerUnit を見ても「自動で単位変換しない」。
  宣言があるだけで、変換は自分でスケールを掛ける必要がある。
  最初これを忘れて、機械が 510 メートル（本来 0.51 m）になった。
  異なるCADツール／ソルバのデータを混ぜるとき、ここが最頻出の事故ポイント。''')

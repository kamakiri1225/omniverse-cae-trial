# -*- coding: utf-8 -*-
"""
【触り①】OpenUSD の最小サンプル

Omniverse の「共通言語」が OpenUSD。まずこれ単体で何ができるかを確認する。
GPU も Omniverse 本体も不要（pip install usd-core だけで動く）。

実行: ../.venv/bin/python 01_usd_basics.py
"""
from pxr import Usd, UsdGeom, Gf, Sdf
import os

OUT = os.path.join(os.path.dirname(__file__), '..', '_work')
os.makedirs(OUT, exist_ok=True)

# ---- 1. ステージ（シーン）を作る -------------------------------------------
# .usda = 人が読めるテキスト形式 / .usdc = バイナリ（速い）/ .usd = どちらでも
stage = Usd.Stage.CreateNew(os.path.join(OUT, '01_basics.usda'))

# 単位とZ軸上向きを宣言（CAEでは mm/m の取り違えが致命的なので必ず入れる）
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 0.001)   # 1単位 = 1mm

# ---- 2. 階層を作る（USDは「シーングラフ」＝ツリー構造） ---------------------
world = UsdGeom.Xform.Define(stage, '/World')
stage.SetDefaultPrim(world.GetPrim())

# 立方体を2つ、違う位置に置く
for i, (name, x) in enumerate([('BoxA', 0.0), ('BoxB', 150.0)]):
    xform = UsdGeom.Xform.Define(stage, f'/World/{name}')
    xform.AddTranslateOp().Set(Gf.Vec3d(x, 0.0, 0.0))
    cube = UsdGeom.Cube.Define(stage, f'/World/{name}/Geom')
    cube.GetSizeAttr().Set(100.0)
    # 表示色（USDでは色も「primvar」という属性）
    cube.GetDisplayColorAttr().Set([Gf.Vec3f(0.2, 0.5, 0.9) if i == 0 else Gf.Vec3f(0.9, 0.6, 0.1)])

# ---- 3. 時間サンプル（アニメーション）を入れてみる --------------------------
# CAEでは「時刻ごとの変形・温度」がこれに対応する
stage.SetStartTimeCode(0)
stage.SetEndTimeCode(10)
boxb_xform = UsdGeom.Xform.Get(stage, '/World/BoxB')
op = boxb_xform.GetOrderedXformOps()[0]
for t in range(0, 11):
    op.Set(Gf.Vec3d(150.0, 0.0, t * 20.0), Usd.TimeCode(t))   # Z方向に上がっていく

stage.GetRootLayer().Save()
print('✅ 保存:', stage.GetRootLayer().identifier)

# ---- 4. 読み返して構造を確認 ------------------------------------------------
print('\n--- シーングラフ ---')
for prim in stage.Traverse():
    print(f'  {prim.GetPath()}  ({prim.GetTypeName()})')

print('\n--- BoxB の位置（時刻ごと）---')
for t in [0, 5, 10]:
    print(f'  t={t:2d} : {op.Get(Usd.TimeCode(t))}')

print('\n--- .usda はテキストなので中身が読める（先頭20行）---')
with open(os.path.join(OUT, '01_basics.usda'), encoding='utf-8') as f:
    for line in f.readlines()[:20]:
        print('   ', line.rstrip())

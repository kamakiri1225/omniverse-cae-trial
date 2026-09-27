# -*- coding: utf-8 -*-
"""
【CADと一緒に置く】CAD（STEP）を USD にする

CATIA・SOLIDWORKS などの CAD は、たいてい STEP で書き出せる。
ここでは 102_0 の形状を作った FreeCAD の STEP を使い、
  ① FreeCAD（freecadcmd）で STEP を読み、部品ごとに三角形へ分割（テッセレーション）
  ② その三角形を USD の Mesh にする（部品名はそのまま住所になる）
という2段で変換する。

★ CATIA の場合は、NVIDIA 公式の CAD 変換（.CATPart → USD）を使うのが本来の道。
  やっていることは同じ「形を三角形にして USD に置く」。

実行:
  ../.venv/bin/python 16_cad_step_to_usd.py
出力: _work/16_cad_hollow_cylinder_heater.usda（単位 mm → シーンは cm）
"""
import os
import sys
import json
import subprocess

STEP = ('/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/'
        '102_0_openfoam_hollow_cylinder_heat_transfer/cad/generated/hollow_cylinder_heater.step')
FREECADCMD = os.path.expanduser('~/apps/FreeCAD-1.1.1/usr/bin/freecadcmd')

try:                                     # ---- ① FreeCAD の中で動いているとき ----
    import FreeCAD                       # noqa: F401
    import Part
    out_json = os.environ['CAD_JSON']
    shape = Part.Shape(); shape.read(os.environ['CAD_STEP'])
    parts = []
    for i, so in enumerate(shape.Solids):
        v, f = so.tessellate(0.1)        # 許容誤差 0.1 mm で三角形に分割
        bb = so.BoundBox
        parts.append(dict(index=i, volume_mm3=so.Volume,
                          bbox=[bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
                          points=[[p.x, p.y, p.z] for p in v], faces=[list(t) for t in f]))
    json.dump(parts, open(out_json, 'w'))
    sys.exit(0)
except ImportError:
    pass

# ---- ② 普通の Python（pxr）で USD を作る ----
import numpy as np
from pxr import Usd, UsdGeom, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
OUT = os.path.join(WORK, '16_cad_hollow_cylinder_heater.usda')
tmp = os.path.join(WORK, '16_cad_tessellation.json')

print('=== ① FreeCAD で STEP を読み、三角形に分割 ===')
env = dict(os.environ, CAD_JSON=tmp, CAD_STEP=STEP)
r = subprocess.run([FREECADCMD, os.path.abspath(__file__)], env=env, capture_output=True, text=True)
if not os.path.exists(tmp):
    print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit('❌ FreeCAD での分割に失敗')
parts = json.load(open(tmp))

# STEP の中の部品を大きさで見分ける（102_0 の create_model.py の定義に合わせる）
#   Specimen: 外径75/内径40/高さ100.5 の中空円筒、HeaterMat: 50×100 の曲面ヒーター
def name_of(p):
    x0, y0, z0, x1, y1, z1 = p['bbox']
    if x1 - x0 > 70 and y1 - y0 > 70:
        return 'Specimen'
    return 'HeaterMat' if 'HeaterMat' not in used else 'HeaterSelection'

COLORS = {'Specimen': (0.62, 0.64, 0.68), 'HeaterMat': (0.85, 0.45, 0.12), 'HeaterSelection': (0.9, 0.2, 0.2)}
used = []
print('=== ② USD に書く（部品名 = 住所） ===')
if os.path.exists(OUT):
    os.remove(OUT)
st = Usd.Stage.CreateNew(OUT)
UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(st, 0.01)            # シーンは cm
w = UsdGeom.Xform.Define(st, '/World'); st.SetDefaultPrim(w.GetPrim())
cad = UsdGeom.Xform.Define(st, '/World/CAD')
cad.AddScaleOp().Set(Gf.Vec3f(0.1, 0.1, 0.1))      # ★ STEP は mm → cm へ（0.1倍）を明示
for p in sorted(parts, key=lambda q: -q['volume_mm3']):
    nm = name_of(p); used.append(nm)
    m = UsdGeom.Mesh.Define(st, f'/World/CAD/{nm}')
    pts = np.array(p['points'], dtype=np.float32); fc = np.array(p['faces'], dtype=np.int32)
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts))
    m.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(fc)))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray(fc.ravel().tolist()))
    m.CreateSubdivisionSchemeAttr('none'); m.CreateDoubleSidedAttr(True)
    m.CreateDisplayColorAttr([Gf.Vec3f(*COLORS[nm])])
    m.GetPrim().SetCustomDataByKey('volume_mm3', float(p['volume_mm3']))
    bb = p['bbox']
    print(f'   /World/CAD/{nm:<16} 三角形 {len(fc):5,}  体積 {p["volume_mm3"]:10.1f} mm³  '
          f'範囲 X {bb[0]:.1f}〜{bb[3]:.1f} / Z {bb[2]:.1f}〜{bb[5]:.1f} mm')
# 面選択用の補助形状は表示しない（解析用で、実物ではない）
if st.GetPrimAtPath('/World/CAD/HeaterSelection'):
    UsdGeom.Imageable(st.GetPrimAtPath('/World/CAD/HeaterSelection')).MakeInvisible()
st.GetRootLayer().Save(); os.remove(tmp)
print(f'   ✅ {os.path.basename(OUT)}  ({os.path.getsize(OUT)/1e3:.0f} KB)')

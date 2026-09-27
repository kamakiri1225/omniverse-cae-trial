# -*- coding: utf-8 -*-
"""
【3DA を試す】寸法・幾何公差を「3Dモデルの面」に結びつけて持たせ、機械（AI）が読める形にする

  ① FreeCAD で説明用の部品（ベース板＋立ち壁＋位置決めピン2本）を作る（mm）
  ② 面ごとに分けて USD にする。公差を付ける面には、公差の種類・値・データムを「属性」として書き込む
       例）/World/Part/Face_BaseTop … pmi:type="平面度" pmi:tol_mm=0.02 pmi:datum="D"
     → これが 3DA の「Semantic PMI（機械が読める注記）」の考え方。
       ※ USD に公差の正式な書き方（規格）はまだ無いので、ここでは独自の名前（pmi:〜）で持たせる。
         実務では STEP AP242 の PMI を読み、部品・面の名前でつなぐ想定。
  ③ 公差ごとに「測る点」と「測る順番（経路）」を自動で作る（測定機の自動プログラムのイメージ）
  ④ AI／プログラムが USD を読むだけで「何をどの精度で測るか」の一覧を出せることを確認

実行: ../.venv/bin/python 20_3da_part_to_usd.py
出力: _work/20_3da_part.usda（部品＋公差）、_work/20_3da_measure.usda（部品＋測定点・経路）、
      _work/20_3da_anchor.json（注記の位置）、_work/20_3da_pmi_list.csv（USD から読んだ公差一覧）
"""
import os
import sys
import json
import csv
import subprocess

FREECADCMD = os.path.expanduser('~/apps/FreeCAD-1.1.1/usr/bin/freecadcmd')

try:                                            # ---- ① FreeCAD の中：形を作って面ごとに三角形化 ----
    import FreeCAD
    import Part
    V = FreeCAD.Vector
    base = Part.makeBox(80, 50, 10)
    wall = Part.makeBox(80, 12, 35, V(0, 38, 10))
    pin1 = Part.makeCylinder(6, 12, V(22, 18, 10)); pin2 = Part.makeCylinder(6, 12, V(55, 18, 10))
    hole = Part.makeCylinder(4, 10, V(70, 10, 0))
    shape = base.fuse([wall, pin1, pin2]).cut(hole).removeSplitter()
    faces = []
    for i, f in enumerate(shape.Faces):
        v, t = f.tessellate(0.05)
        bb = f.BoundBox; c = f.CenterOfMass
        n = f.normalAt(*f.Surface.parameter(c)) if hasattr(f.Surface, 'parameter') else V(0, 0, 0)
        faces.append(dict(i=i, kind=type(f.Surface).__name__, area=f.Area, center=[c.x, c.y, c.z],
                          normal=[n.x, n.y, n.z], bbox=[bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
                          points=[[p.x, p.y, p.z] for p in v], tris=[list(q) for q in t]))
    json.dump(faces, open(os.environ['OUT_JSON'], 'w'))
    shape.exportStep(os.environ['OUT_STEP'])
    sys.exit(0)
except ImportError:
    pass

import numpy as np
from pxr import Usd, UsdGeom, UsdLux, Sdf, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
tmp = os.path.join(WORK, '20_faces.json')
env = dict(os.environ, OUT_JSON=tmp, OUT_STEP=os.path.join(WORK, '20_3da_part.step'))
r = subprocess.run([FREECADCMD, os.path.abspath(__file__)], env=env, capture_output=True, text=True)
if not os.path.exists(tmp):
    print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit('FreeCAD 失敗')
faces = json.load(open(tmp)); os.remove(tmp)
print(f'① FreeCAD：面 {len(faces)} 枚、STEP も保存（20_3da_part.step）')


# ---- ② 面を見分けて名前と公差を付ける（どの面に何の公差か＝3DA の中身） ----
def pick(cond):
    return [f for f in faces if cond(f)]


C = lambda f: np.array(f['center']); N = lambda f: np.array(f['normal'])
named = {}
named['Face_BaseTop'] = pick(lambda f: f['kind'] == 'Plane' and abs(f['bbox'][2] - 10) < 1e-6 and abs(f['bbox'][5] - 10) < 1e-6 and f['area'] > 1000)
named['Face_WallFront'] = pick(lambda f: f['kind'] == 'Plane' and abs(f['bbox'][1] - 38) < 1e-6 and abs(f['bbox'][4] - 38) < 1e-6)
named['Face_RightSide'] = pick(lambda f: f['kind'] == 'Plane' and abs(f['bbox'][0] - 80) < 1e-6 and abs(f['bbox'][3] - 80) < 1e-6)
named['Face_Pin1'] = pick(lambda f: f['kind'] == 'Cylinder' and abs(f['center'][0] - 22) < 1 and f['bbox'][5] > 10)
named['Face_Pin2'] = pick(lambda f: f['kind'] == 'Cylinder' and abs(f['center'][0] - 55) < 1 and f['bbox'][5] > 10)
used = {id(f) for v in named.values() for f in v}
named['Body_Other'] = [f for f in faces if id(f) not in used]
for k, v in named.items():
    assert v, f'{k} が見つからない'

PMI = {   # 面の名前 → 公差（説明用の値）
    'Face_BaseTop':   dict(type='平面度', symbol='▱', tol_mm=0.02, datum='D', refs=''),
    'Face_WallFront': dict(type='直角度', symbol='⊥', tol_mm=0.03, datum='E', refs='D'),
    'Face_RightSide': dict(type='直角度', symbol='⊥', tol_mm=0.03, datum='F', refs='D E'),
    'Face_Pin1':      dict(type='位置度', symbol='⌖', tol_mm=0.10, datum='', refs='D E F', size='φ12 ±0.05'),
    'Face_Pin2':      dict(type='位置度', symbol='⌖', tol_mm=0.10, datum='', refs='D E F', size='φ12 ±0.05'),
}

MM2CM = 0.1


def new_stage(path):
    if os.path.exists(path):
        os.remove(path)
    st = Usd.Stage.CreateNew(path)
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(st, 0.01)
    w = UsdGeom.Xform.Define(st, '/World'); st.SetDefaultPrim(w.GetPrim())
    return st


out = os.path.join(WORK, '20_3da_part.usda')
st = new_stage(out)
UsdGeom.Xform.Define(st, '/World/Part').AddScaleOp().Set(Gf.Vec3f(MM2CM, MM2CM, MM2CM))   # ★ mm → cm を明示
STEEL = Gf.Vec3f(0.60, 0.64, 0.69)
for name, fl in named.items():
    pts, tris, off = [], [], 0
    for f in fl:
        pts += f['points']; tris += [[a + off, b + off, c + off] for a, b, c in f['tris']]; off += len(f['points'])
    m = UsdGeom.Mesh.Define(st, f'/World/Part/{name}')
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.array(pts, dtype=np.float32)))
    m.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(tris)))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray(np.array(tris).ravel().tolist()))
    m.CreateSubdivisionSchemeAttr('none'); m.CreateDisplayColorAttr([STEEL])
    if name in PMI:                                                      # ★ 面に公差を結びつける
        p = m.GetPrim(); d = PMI[name]
        p.CreateAttribute('pmi:type', Sdf.ValueTypeNames.String).Set(d['type'])
        p.CreateAttribute('pmi:tolerance_mm', Sdf.ValueTypeNames.Float).Set(d['tol_mm'])
        p.CreateAttribute('pmi:datum_label', Sdf.ValueTypeNames.String).Set(d['datum'])
        p.CreateAttribute('pmi:datum_refs', Sdf.ValueTypeNames.String).Set(d['refs'])
        if 'size' in d:
            p.CreateAttribute('pmi:size', Sdf.ValueTypeNames.String).Set(d['size'])
UsdLux.DomeLight.Define(st, '/World/Lights/Dome').CreateIntensityAttr(450)
sun = UsdLux.DistantLight.Define(st, '/World/Lights/Sun'); sun.CreateIntensityAttr(1600)
UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(-42, 0, 28))
floor = UsdGeom.Cube.Define(st, '/World/Floor'); floor.CreateSizeAttr(1.0)
floor.AddTranslateOp().Set(Gf.Vec3d(4, 2.5, -0.05)); floor.AddScaleOp().Set(Gf.Vec3f(40, 40, 0.1))
floor.CreateDisplayColorAttr([Gf.Vec3f(0.93, 0.93, 0.92)])
cam = UsdGeom.Camera.Define(st, '/World/ShowCam')
cam.CreateFocalLengthAttr(35); cam.CreateHorizontalApertureAttr(20.955); cam.CreateClippingRangeAttr(Gf.Vec2f(0.5, 10000))
EYE, TGT = Gf.Vec3d(17.5, -14.5, 14.0), Gf.Vec3d(3.9, 2.6, 1.6)
mv = Gf.Matrix4d(); mv.SetLookAt(EYE, TGT, Gf.Vec3d(0, 0, 1))
UsdGeom.Xformable(cam).AddTransformOp().Set(mv.GetInverse())
st.GetRootLayer().Save()
print(f'② 3DA 部品：{os.path.basename(out)}（公差付きの面 {len(PMI)} 枚）')

# 注記を描く位置（面の代表点、cm）
anchor = {}
for name in PMI:
    fl = named[name]
    if name.startswith('Face_Pin'):
        c = np.array(fl[0]['center']); c = [c[0] + 4.3, c[1] - 4.3, 19]                 # ピン側面の手前
    elif name == 'Face_WallFront':
        c = [40, 38, 32]
    elif name == 'Face_RightSide':
        c = [80, 30, 5]
    else:
        c = [10, 8, 10]
    anchor[name] = [v * MM2CM for v in c]
datum_pt = {'D': [30 * MM2CM, 30 * MM2CM, 10 * MM2CM], 'E': [62 * MM2CM, 38 * MM2CM, 38 * MM2CM], 'F': [80 * MM2CM, 12 * MM2CM, 3 * MM2CM]}

# ---- ③ 公差ごとに測定点と経路を自動で作る ----
mp = []
for x, y in [(6, 6), (40, 5), (74, 5), (74, 30), (40, 32), (6, 30)]:
    mp.append(('Face_BaseTop', [x, y, 10]))
for x, z in [(8, 16), (40, 16), (72, 16), (72, 38), (40, 38), (8, 38)]:
    mp.append(('Face_WallFront', [x, 38, z]))
for cx in (22, 55):
    for a in np.radians([180, 240, 300, 0]):
        mp.append((f'Face_Pin{1 if cx == 22 else 2}', [cx + 6 * np.cos(a), 18 + 6 * np.sin(a), 16]))
for y, z in [(4, 3), (4, 7), (34, 7), (34, 3)]:
    mp.append(('Face_RightSide', [80, y, z]))
mout = os.path.join(WORK, '20_3da_measure.usda')
ms = new_stage(mout)
ms.GetRootLayer().subLayerPaths.append('./20_3da_part.usda')
UsdGeom.Xform.Define(ms, '/World/Measure').AddScaleOp().Set(Gf.Vec3f(MM2CM, MM2CM, MM2CM))
for k, (fname, p) in enumerate(mp):
    s = UsdGeom.Sphere.Define(ms, f'/World/Measure/P{k:02d}'); s.CreateRadiusAttr(1.3)
    s.AddTranslateOp().Set(Gf.Vec3d(*p)); s.CreateDisplayColorAttr([Gf.Vec3f(0.98, 0.78, 0.18)])
    s.GetPrim().CreateAttribute('measure:face', Sdf.ValueTypeNames.String).Set(fname)
    s.GetPrim().CreateAttribute('measure:order', Sdf.ValueTypeNames.Int).Set(k)
# 経路：点と点の間は少し浮かせて移動（プローブの退避）
path = []
for k, (fname, p) in enumerate(mp):                  # 面の外向き（法線）方向から近づいて触り、離れる
    q = np.array(p, float)
    if fname == 'Face_WallFront':
        nrm = np.array([0, -1, 0])
    elif fname == 'Face_RightSide':
        nrm = np.array([1, 0, 0])
    elif fname.startswith('Face_Pin'):
        cx = 22 if fname.endswith('1') else 55; v = q[:2] - [cx, 18]; nrm = np.array([*(v / np.linalg.norm(v)), 0])
    else:
        nrm = np.array([0, 0, 1])
    path += [q + 6 * nrm, q, q + 6 * nrm]
bc = UsdGeom.BasisCurves.Define(ms, '/World/Measure/Path')
bc.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.array(path, dtype=np.float32)))
bc.CreateCurveVertexCountsAttr(Vt.IntArray([len(path)])); bc.CreateTypeAttr('linear')
bc.CreateWidthsAttr(Vt.FloatArray([0.45] * len(path))); bc.SetWidthsInterpolation('vertex')
bc.CreateDisplayColorAttr([Gf.Vec3f(0.17, 0.62, 0.33)])
ms.GetRootLayer().Save()
print(f'③ 測定点 {len(mp)} 点と経路：{os.path.basename(mout)}')

# ---- ④ USD を読むだけで「何をどの精度で測るか」を一覧にする（AI／プログラムの読み取り） ----
rd = Usd.Stage.Open(out)
rows = []
for p in rd.Traverse():
    if p.HasAttribute('pmi:type'):
        n = sum(1 for f, _ in mp if f == p.GetName())
        rows.append([p.GetName(), p.GetAttribute('pmi:type').Get(), round(p.GetAttribute('pmi:tolerance_mm').Get(), 3),
                     p.GetAttribute('pmi:datum_label').Get(), p.GetAttribute('pmi:datum_refs').Get(),
                     p.GetAttribute('pmi:size').Get() if p.HasAttribute('pmi:size') else '', n])
with open(os.path.join(WORK, '20_3da_pmi_list.csv'), 'w', newline='', encoding='utf-8-sig') as fc:
    w = csv.writer(fc); w.writerow(['面', '公差の種類', '公差[mm]', 'データム名', '基準データム', 'サイズ', '測定点数']); w.writerows(rows)
print('④ USD から読んだ公差一覧：')
for r_ in rows:
    print('   ', r_)
json.dump(dict(anchor=anchor, datum=datum_pt, pmi=PMI, eye=list(EYE), target=list(TGT), focal=35, haperture=20.955),
          open(os.path.join(WORK, '20_3da_anchor.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

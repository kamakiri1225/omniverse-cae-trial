# -*- coding: utf-8 -*-
"""
【CAE Blueprint の小型版】AI 代理モデルの予測と FrontISTR を Omniverse で並べて比べる

19 番で学習した AI の予測（_work/19_surrogate_pred.npz）を、FrontISTR の結果と同じ形で USD にし、
  上段：試験A（間の時刻・305秒）… FrontISTR ｜ AI 予測   → ほぼ同じになるはず
  下段：試験B（学習にない冷却中・450秒）… FrontISTR ｜ AI 予測 → ずれるはず
を1つのシーンに置く。形＝変形（500倍）、色＝応力（ミーゼス、0〜1.8 MPa）。

実行: ../.venv/bin/python 19b_surrogate_to_usd.py
出力: _work/19_surrogate_compare.usda
"""
import os
import importlib.util
import numpy as np
import matplotlib
from pxr import Usd, UsdGeom, UsdLux, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
CASE = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
NAME = 'hollow_cylinder_thermal_expansion'
SCALE, MLO, MHI = 500.0, 0.0, 1.8
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)

nodes, elems = fr.parse_msh(os.path.join(CASE, 't_0', f'{NAME}.msh'))
ids = sorted(nodes); id2 = {n: i for i, n in enumerate(ids)}
X0 = np.array([nodes[i] for i in ids]); N = len(X0)
faces = fr.extract_surface(elems, id2); cnt = [len(f) for f in faces]; idx = np.concatenate(faces).tolist()
Z = np.load(os.path.join(WORK, '19_surrogate_pred.npz')); TIMES = list(Z['times'])
cmap = matplotlib.colormaps['turbo']

out = os.path.join(WORK, '19_surrogate_compare.usda')
if os.path.exists(out):
    os.remove(out)
st = Usd.Stage.CreateNew(out)
UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(st, 0.01)
w = UsdGeom.Xform.Define(st, '/World'); st.SetDefaultPrim(w.GetPrim())


def put(path, D_um, M_mpa, y, z):
    m = UsdGeom.Mesh.Define(st, path)
    P = (X0 + D_um.reshape(N, 3) * 1e-6 * SCALE) * 100.0
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(P.astype(np.float32)))
    m.CreateFaceVertexCountsAttr(Vt.IntArray(cnt)); m.CreateFaceVertexIndicesAttr(Vt.IntArray(idx))
    m.CreateSubdivisionSchemeAttr('none'); m.CreateDoubleSidedAttr(True)
    c = cmap(np.clip((M_mpa - MLO) / (MHI - MLO), 0, 1))[:, :3].astype(np.float32)
    pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar('displayColor', m.GetDisplayColorAttr().GetTypeName(), UsdGeom.Tokens.vertex)
    pv.Set(Vt.Vec3fArray.FromNumpy(c))
    UsdGeom.Xformable(m).AddTranslateOp().Set(Gf.Vec3d(0, y, z))


for row, (key, t) in enumerate([('A_内挿', 305), ('B_未知の状況', 450)]):
    te = list(Z[f'{key}_idx']); k = te.index(TIMES.index(t)); P = Z[f'{key}_pred'][k]
    _, res = fr.parse_res(os.path.join(CASE, f't_{t}', f'{NAME}.res.0.1'))
    D_true = res['DISPLACEMENT'][:, :3].ravel() * 1e6; M_true = res['NodalMISES'][:, 0] / 1e6
    z = 0 if row == 0 else -14
    put(f'/World/{"A" if row == 0 else "B"}_FrontISTR', D_true, M_true, -5.5, z)
    put(f'/World/{"A" if row == 0 else "B"}_AI', P[:3 * N], P[3 * N:], 5.5, z)
    print(f'{key} t={t}s  FrontISTR 最大応力 {M_true.max():.3f} MPa / AI {P[3*N:].max():.3f} MPa')
UsdLux.DomeLight.Define(st, '/World/Lights/Dome').CreateIntensityAttr(350)
sun = UsdLux.DistantLight.Define(st, '/World/Lights/Sun'); sun.CreateIntensityAttr(900)
UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(-40, 0, 70))
cam = UsdGeom.Camera.Define(st, '/World/ShowCam'); cam.CreateFocalLengthAttr(30); cam.CreateClippingRangeAttr(Gf.Vec2f(0.5, 10000))
mv = Gf.Matrix4d(); mv.SetLookAt(Gf.Vec3d(88, 0, 10), Gf.Vec3d(0, 0, -2.5), Gf.Vec3d(0, 0, 1))
UsdGeom.Xformable(cam).AddTransformOp().Set(mv.GetInverse())
st.GetRootLayer().Save()
print(f'✅ {os.path.basename(out)}')

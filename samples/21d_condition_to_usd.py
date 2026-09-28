# -*- coding: utf-8 -*-
"""
【条件違いの答え合わせを Omniverse で】学習していない条件（15 W・30 W）の 300秒時点を、
計算（左）と AI の予測（右）で並べる。色＝温度（℃）、形＝変形（500倍）。

前提: 21c_train_condition_surrogate.py 実行済み（_work/21_condition_pred.npz）
実行: ../.venv/bin/python 21d_condition_to_usd.py
出力: _work/21_condition_compare.usda
"""
import os
import importlib.util
import numpy as np
import matplotlib
from pxr import Usd, UsdGeom, UsdLux, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cae_data')
ORIG = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
NAME = 'hollow_cylinder_thermal_expansion'
T_SHOW = 300; SCALE = 500.0
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)

nodes, elems = fr.parse_msh(os.path.join(ORIG, 't_0', f'{NAME}.msh'))
ids = sorted(nodes); id2 = {n: i for i, n in enumerate(ids)}; X0 = np.array([nodes[i] for i in ids]); N = len(X0)
faces = fr.extract_surface(elems, id2); cnt = [len(f) for f in faces]; idx = np.concatenate(faces).tolist()
Z = np.load(os.path.join(WORK, '21_condition_pred.npz')); TIMES = list(Z['times']); k = TIMES.index(T_SHOW)
cmap = matplotlib.colormaps['turbo']


def read_true(q):
    import re
    d = os.path.join(ORIG if q == 15 else os.path.join(ROOT, f'fr_Q{q}', 'case'), f't_{T_SHOW}')
    m = re.search(r'!TEMPERATURE[^\n]*\n(.*?)(?=\n!|\Z)', open(os.path.join(d, f'{NAME}.cnt')).read(), re.S)
    dd = {}
    for line in m.group(1).strip().splitlines():
        p = line.replace(',', ' ').split()
        if len(p) >= 2:
            dd[int(p[0])] = float(p[1])
    _, res = fr.parse_res(os.path.join(d, f'{NAME}.res.0.1'))
    return np.array([dd[i] for i in sorted(dd)]) - 273.15, res['DISPLACEMENT'][:, :3].ravel() * 1e6


vals = {}
for q in (15, 30):
    Tt, Dt = read_true(q); P = Z[f'Q{q}'][k]
    vals[q] = (Tt, Dt, P[:N], P[N:4 * N])
lo = 20.0; hi = max(max(v[0].max(), v[2].max()) for v in vals.values())
out = os.path.join(WORK, '21_condition_compare.usda')
if os.path.exists(out):
    os.remove(out)
st = Usd.Stage.CreateNew(out); UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(st, 0.01)
st.SetDefaultPrim(UsdGeom.Xform.Define(st, '/World').GetPrim())
st.GetRootLayer().customLayerData = {'T_color_min_C': float(lo), 'T_color_max_C': float(hi), 'time_s': T_SHOW}


def put(path, T, D, y, z):
    m = UsdGeom.Mesh.Define(st, path)
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(((X0 + D.reshape(N, 3) * 1e-6 * SCALE) * 100).astype(np.float32)))
    m.CreateFaceVertexCountsAttr(Vt.IntArray(cnt)); m.CreateFaceVertexIndicesAttr(Vt.IntArray(idx))
    m.CreateSubdivisionSchemeAttr('none'); m.CreateDoubleSidedAttr(True)
    pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar('displayColor', m.GetDisplayColorAttr().GetTypeName(), UsdGeom.Tokens.vertex)
    pv.Set(Vt.Vec3fArray.FromNumpy(cmap(np.clip((T - lo) / (hi - lo), 0, 1))[:, :3].astype(np.float32)))
    UsdGeom.Xformable(m).AddTranslateOp().Set(Gf.Vec3d(0, y, z))


for row, q in enumerate((15, 30)):
    Tt, Dt, Tp, Dp = vals[q]; z = 0 if row == 0 else -14
    put(f'/World/Q{q}_Calc', Tt, Dt, -5.5, z); put(f'/World/Q{q}_AI', Tp, Dp, 5.5, z)
    print(f'{q} W  t={T_SHOW}s  最高温度 計算 {Tt.max():.2f}℃ / AI {Tp.max():.2f}℃')
UsdLux.DomeLight.Define(st, '/World/Lights/Dome').CreateIntensityAttr(350)
sun = UsdLux.DistantLight.Define(st, '/World/Lights/Sun'); sun.CreateIntensityAttr(900)
UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(-40, 0, 70))
cam = UsdGeom.Camera.Define(st, '/World/ShowCam'); cam.CreateFocalLengthAttr(30); cam.CreateClippingRangeAttr(Gf.Vec2f(0.5, 10000))
mv = Gf.Matrix4d(); mv.SetLookAt(Gf.Vec3d(88, 0, 10), Gf.Vec3d(0, 0, -2.5), Gf.Vec3d(0, 0, 1))
UsdGeom.Xformable(cam).AddTransformOp().Set(mv.GetInverse())
st.GetRootLayer().Save(); print(f'✅ {os.path.basename(out)}  色の範囲 {lo:.1f}〜{hi:.1f}℃')

# -*- coding: utf-8 -*-
"""
【Omniverseで内部の温度を見る】17a で切り出した断面と壁を1つの USD シーンにする

ParaView は断面を真正面から1枚ずつ見ていた。ここでは
  - 縦断面（奥行き中央）＋ 床近くの水平断面 を同時に
  - 配管（ポンプ・排水・温調など）と水槽の奥の壁も一緒に
  - 斜め上から立体的に
見られるようにする。色は ParaView と同じ「青=25℃（298K）→ 赤=31℃（304K）」。

実行: ../.venv/bin/python 17b_slices_to_usd.py
出力: _work/19_tank_internal_T.usda（cm単位・4コマ＝5/15/30/40秒）
"""
import os
import numpy as np
import matplotlib
from pxr import Usd, UsdGeom, UsdLux, Sdf, Vt, Gf
from vtp_io import read_vtp

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', '_work', '19_slices')
OUT = os.path.join(HERE, '..', '_work', '19_tank_internal_T.usda')
TIMES = [5, 15, 30, 40]
TCPS = 4                                 # 他のシーンとそろえる（1コマ = 1/4 秒で再生）
M2CM = 100.0
TLO, THI = 298.15, 304.15                # ParaView と同じ色の範囲
cmap = matplotlib.colormaps['coolwarm']

if os.path.exists(OUT):
    os.remove(OUT)
st = Usd.Stage.CreateNew(OUT)
UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(st, 0.01)
st.SetStartTimeCode(0); st.SetEndTimeCode(len(TIMES) - 1)
st.SetTimeCodesPerSecond(TCPS); st.SetFramesPerSecond(TCPS)
st.GetRootLayer().customLayerData = {'case': 'ana001_buoyantPimple_temp_001', 'times_s': ','.join(map(str, TIMES)),
                                     'T_color_K': f'{TLO}-{THI}', 'colormap': 'coolwarm'}
w = UsdGeom.Xform.Define(st, '/World'); st.SetDefaultPrim(w.GetPrim())


def mesh(path, P, cnt, conn, color=None, keep=None):
    if keep is not None:                             # 表示する三角形だけ残す
        tri = conn.reshape(-1, 3)[keep]
        used, inv = np.unique(tri, return_inverse=True)
        P, conn, cnt = P[used], inv.reshape(-1), np.full(len(tri), 3)
    m = UsdGeom.Mesh.Define(st, path)
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy((P * M2CM).astype(np.float32)))
    m.CreateFaceVertexCountsAttr(Vt.IntArray(cnt.tolist()))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray(conn.tolist()))
    m.CreateSubdivisionSchemeAttr('none'); m.CreateDoubleSidedAttr(True)
    if color is not None:
        m.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    return m


# ---- 水槽と配管 ----
STEEL, HEAT, FLOOR, WALL = (0.62, 0.65, 0.69), (0.90, 0.47, 0.18), (0.80, 0.81, 0.83), (0.86, 0.87, 0.89)
parts = {'underWall_wall_2-4_3': ('Floor', FLOOR), 'pumpWall_wall_2-4_0': ('PumpPipe', STEEL),
         'pumpinWallheat_wall_2-4_0': ('PumpPipe_Heat', HEAT), 'floodWal_wall_2-4_3': ('FloodPipe', STEEL),
         'floodinWallhate_wall_2-4_3': ('FloodPipe_Heat', HEAT), 'tempInWall_wall_3-6_0': ('TempInPipe', STEEL),
         'tempoutWal_wall_3-6_0': ('TempOutPipe', STEEL), 'mainWall_wall_2-4_0': ('MainInletPipe', STEEL)}
for key, (nm, col) in parts.items():
    P, c, conn, _ = read_vtp(os.path.join(D, f'wall_{key}.vtp'))
    mesh(f'/World/Tank/{nm}', P, c, conn, col)
# 側壁は「奥の2面」（x=0 と y=0.9）だけ残し、手前は外して中が見えるようにする
P, c, conn, _ = read_vtp(os.path.join(D, 'wall_model_other_wall.vtp'))
ctr = P[conn.reshape(-1, 3)].mean(1)
keep = (ctr[:, 0] < 0.002) | (ctr[:, 1] > 0.898)
mesh('/World/Tank/BackWalls', P, c, conn, WALL, keep)

# ---- 温度の断面（時間で色が変わる） ----
for name, tag in [('Section_Vertical', 'xz'), ('Section_Floor', 'xy')]:
    P, c, conn, _ = read_vtp(os.path.join(D, f'slice_{tag}_t{TIMES[0]}.vtp'))
    m = mesh(f'/World/Temperature/{name}', P, c, conn)
    pv = UsdGeom.PrimvarsAPI(m)
    col = pv.CreatePrimvar('displayColor', Sdf.ValueTypeNames.Color3fArray, UsdGeom.Tokens.faceVarying)
    pT = pv.CreatePrimvar('T', Sdf.ValueTypeNames.FloatArray, UsdGeom.Tokens.uniform)
    C0 = P[conn.reshape(-1, 3)].mean(1)                      # 基準（最初の時刻）の三角形の中心
    for f, t in enumerate(TIMES):
        P2, c2, conn2, T = read_vtp(os.path.join(D, f'slice_{tag}_t{t}.vtp'))
        assert len(T) == len(c), '時刻で断面の形が変わった'
        # ★ ParaView は時刻ごとに三角形の並び順が変わる → 中心位置で対応づけて並べ直す
        C2 = P2[conn2.reshape(-1, 3)].mean(1)
        idx = np.empty(len(C0), dtype=int); dmax = 0.0
        for k in range(0, len(C0), 500):
            d = np.linalg.norm(C0[k:k+500, None, :] - C2[None, :, :], axis=2)
            idx[k:k+500] = d.argmin(1); dmax = max(dmax, d.min(1).max())
        assert dmax < 1e-6 and len(np.unique(idx)) == len(idx), f'対応づけ失敗 {dmax}'
        T = T[idx]
        rgb = cmap(np.clip((T - TLO) / (THI - TLO), 0, 1))[:, :3].astype(np.float32)
        col.Set(Vt.Vec3fArray.FromNumpy(np.repeat(rgb, 3, axis=0)), f)       # 面の色 → 各頂点へ
        pT.Set(Vt.FloatArray.FromNumpy(T.astype(np.float32)), f)
        print(f'   {name} t={t:2d}s  T {T.min()-273.15:.1f}〜{T.max()-273.15:.1f}℃')
# 水平断面はほんの少し上げて、床と重ならないようにする
UsdGeom.Xformable(st.GetPrimAtPath('/World/Temperature/Section_Floor')).AddTranslateOp().Set(Gf.Vec3d(0, 0, 0.05))

# ---- 照明とカメラ（右手前の斜め上から） ----
UsdLux.DomeLight.Define(st, '/World/Lights/Dome').CreateIntensityAttr(350)
sun = UsdLux.DistantLight.Define(st, '/World/Lights/Sun'); sun.CreateIntensityAttr(700)
UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(-50, 0, 30))
cam = UsdGeom.Camera.Define(st, '/World/ShowCam')
cam.CreateClippingRangeAttr(Gf.Vec2f(1, 100000)); cam.CreateFocalLengthAttr(28)
m4 = Gf.Matrix4d(); m4.SetLookAt(Gf.Vec3d(118, -58, 92), Gf.Vec3d(22, 42, 2), Gf.Vec3d(0, 0, 1))
UsdGeom.Xformable(cam).AddTransformOp().Set(m4.GetInverse())
st.GetRootLayer().Save()
print(f'✅ {os.path.basename(OUT)}  {os.path.getsize(OUT)/1e6:.1f} MB')

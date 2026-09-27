# -*- coding: utf-8 -*-
"""
【センサ・実験値を同じ世界へ】熱電対の測定値を、解析結果と同じ3Dシーンに置いて比べる

102 中空円筒には「仮想の熱電対」（OpenFOAM のプローブ4点）がある。
実験値そのものは無いので、データ同化の「双子実験」と同じ考え方で
  測定値 ＝ 解析値（プローブ）＋ 測定ノイズ（標準偏差 0.1℃）
を実測の代わりにする。これを
  - 解析結果（15番：温度＋変形）と同じ座標・同じ時間軸の USD に置き（球＝センサ、色＝測った温度）
  - 解析との差（残差）を時刻ごとに計算してグラフにする
実データの熱電対がある場合は、下の MEAS を CSV の値に差し替えるだけでよい。

実行: ../.venv/bin/python 18_sensors_to_usd.py
出力: _work/18_sensors.usda（センサだけ）、_work/18_cad_result_sensors.usda（18番＋センサ）、
      _work/18_sensor_residual.png / .csv
"""
import os
import csv
import numpy as np
import matplotlib
from pxr import Usd, UsdGeom, Sdf, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
PROBE = ('/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer/'
         'postProcessing/solidTemperatureProbes/solid/0/T')
OVERLAY = os.path.join(WORK, '15_heat_deform_overlay.usda')     # 解析（温度＋変形）。1コマ=30秒、4コマ/秒
TIMES = list(range(0, 601, 30))
NOISE = 0.10                                                    # 測定ノイズ [K]（熱電対の典型的なばらつき程度）
rng = np.random.default_rng(0)

# ---- 1. 熱電対（プローブ）の位置と値を読む ----
pos, rows = [], {}
for line in open(PROBE):
    if line.startswith('# Probe'):
        xyz = line.split('(')[1].split(')')[0].split()
        pos.append([float(v) for v in xyz])
    elif line.strip() and not line.startswith('#'):
        v = line.split(); rows[round(float(v[0]))] = [float(x) for x in v[1:]]
pos = np.array(pos)                                             # m
rows[0] = [293.15] * len(pos)                                   # 0秒は初期温度
TRUE = np.array([rows[t] for t in TIMES])                       # 解析値（時刻×センサ）
MEAS = TRUE + rng.normal(0, NOISE, TRUE.shape)                  # ★ 実測の代わり（実データならここを置換）
print(f'熱電対 {len(pos)} 点、時刻 {len(TIMES)}（0〜600秒）')

# ---- 2. 解析結果（15番）の温度を、センサ位置で取り出す（近い節点8つの距離重み） ----
st = Usd.Stage.Open(OVERLAY)
prim = st.GetPrimAtPath('/World/HeatDeform')
P0 = np.array(UsdGeom.Mesh(prim).GetPointsAttr().Get(0)) / 100.0      # cm → m（0コマ目＝変形前）
d = np.linalg.norm(P0[None, :, :] - pos[:, None, :], axis=2)
nn = np.argsort(d, axis=1)[:, :8]; w = 1 / np.maximum(np.take_along_axis(d, nn, 1), 1e-9); w /= w.sum(1, keepdims=True)
MODEL = np.array([(np.array(prim.GetAttribute('primvars:T').Get(f))[nn] * w).sum(1) for f in range(len(TIMES))])
RES = MEAS - MODEL
print(f'残差（測定−解析）: 平均 {RES.mean():+.3f} K / 最大 {np.abs(RES).max():.3f} K')
print('※ 解析は FrontISTR 節点の温度から補間（熱電対位置とはメッシュ分だけずれる。その分も残差に含まれる）')

# ---- 3. USD：センサを球で置く（色＝測った温度、解析と同じ色の範囲） ----
lo = st.GetRootLayer().customLayerData.get('T_color_min_K', 293.15)
hi = st.GetRootLayer().customLayerData.get('T_color_max_K', 298.92)
cmap = matplotlib.colormaps['turbo']
out = os.path.join(WORK, '18_sensors.usda')
if os.path.exists(out):
    os.remove(out)
s = Usd.Stage.CreateNew(out)
UsdGeom.SetStageUpAxis(s, UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(s, 0.01)
s.SetStartTimeCode(0); s.SetEndTimeCode(len(TIMES) - 1); s.SetTimeCodesPerSecond(4); s.SetFramesPerSecond(4)
s.GetRootLayer().customLayerData = {'note': 'measured = probe + N(0, 0.1K) (twin experiment)', 'source': 'solidTemperatureProbes'}
root = UsdGeom.Xform.Define(s, '/World'); s.SetDefaultPrim(root.GetPrim())
for i, p in enumerate(pos):
    # 熱電対は材料の中に埋まっている → 見えるように、同じ角度・高さの外側表面（半径3.95cm）に出して表示
    ang = np.arctan2(p[1], p[0]); r = 3.95
    c = Gf.Vec3d(r * np.cos(ang), r * np.sin(ang), p[2] * 100)
    sp = UsdGeom.Sphere.Define(s, f'/World/Sensors/TC{i}')
    sp.CreateRadiusAttr(0.32); sp.AddTranslateOp().Set(c)
    col = sp.CreateDisplayColorAttr()
    tv = sp.GetPrim().CreateAttribute('measured_T', Sdf.ValueTypeNames.Float)
    rv = sp.GetPrim().CreateAttribute('residual_K', Sdf.ValueTypeNames.Float)
    sp.GetPrim().CreateAttribute('true_position_m', Sdf.ValueTypeNames.Float3).Set(Gf.Vec3f(*p))
    for f in range(len(TIMES)):
        v = float(np.clip((MEAS[f, i] - lo) / (hi - lo), 0, 1))
        col.Set([Gf.Vec3f(*cmap(v)[:3])], f); tv.Set(float(MEAS[f, i]), f); rv.Set(float(RES[f, i]), f)
    # 白い台座（センサだとわかるように）
    ring = UsdGeom.Cylinder.Define(s, f'/World/Sensors/TC{i}_mark')
    ring.CreateRadiusAttr(0.42); ring.CreateHeightAttr(0.08); ring.CreateAxisAttr('X')
    ring.AddTranslateOp().Set(Gf.Vec3d(c[0] - 0.05 * np.cos(ang), c[1] - 0.05 * np.sin(ang), c[2]))
    ring.AddRotateZOp().Set(float(np.degrees(ang))); ring.CreateDisplayColorAttr([Gf.Vec3f(1, 1, 1)])
s.GetRootLayer().Save()

# 18番（CAD＋結果）にセンサを足したシーン（結果と同じ位置＝右へ6cm）
out2 = os.path.join(WORK, '18_cad_result_sensors.usda')
if os.path.exists(out2):
    os.remove(out2)
lay = Sdf.Layer.FindOrOpen(os.path.join(WORK, '18_cad_and_result.usda'))
new = Sdf.Layer.CreateNew(out2); new.TransferContent(lay); new.Save()
s2 = Usd.Stage.Open(out2)
x = UsdGeom.Xform.Define(s2, '/World/Right_Sensors'); x.AddTranslateOp().Set(Gf.Vec3d(0, 6, 0))
x.GetPrim().GetReferences().AddReference('./18_sensors.usda')
s2.GetRootLayer().Save()
print(f'✅ {os.path.basename(out)} / {os.path.basename(out2)}')

# ---- 4. 表とグラフ ----
with open(os.path.join(WORK, '18_sensor_residual.csv'), 'w', newline='', encoding='utf-8-sig') as fc:
    wr = csv.writer(fc); wr.writerow(['time_s'] + [f'TC{i}_meas_C' for i in range(4)] + [f'TC{i}_model_C' for i in range(4)] + [f'TC{i}_res_K' for i in range(4)])
    for k, t in enumerate(TIMES):
        wr.writerow([t] + list(np.round(MEAS[k] - 273.15, 3)) + list(np.round(MODEL[k] - 273.15, 3)) + list(np.round(RES[k], 3)))
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
matplotlib.use('Agg')
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'
fm.fontManager.addfont(fp); plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
fig, ax = plt.subplots(1, 2, figsize=(14, 4.8))
names = ['TC0 ヒーター側 中央', 'TC1 反対側 中央', 'TC2 横 中央', 'TC3 ヒーター側 上']
cols = ['#c4471d', '#245b85', '#2c7a4c', '#8f6400']
for i in range(4):
    ax[0].plot(TIMES, MODEL[:, i] - 273.15, '-', color=cols[i], label=names[i])
    ax[0].plot(TIMES, MEAS[:, i] - 273.15, 'o', ms=4, color=cols[i])
    ax[1].plot(TIMES, RES[:, i], 'o-', ms=3, color=cols[i], label=names[i])
for a in ax:
    a.axvspan(0, 300, color='#fff3e0'); a.grid(alpha=.3); a.set_xlabel('時間 [秒]')
ax[0].set_ylabel('温度 [℃]'); ax[0].set_title('線＝解析、点＝測定（疑似：解析値＋ノイズ0.1℃）'); ax[0].legend(fontsize=9)
ax[1].axhline(0, color='k', lw=.8); ax[1].set_ylabel('測定 − 解析 [K]'); ax[1].set_title('残差：解析と測定のずれ（実データならここが改善のヒント）')
fig.tight_layout(); fig.savefig(os.path.join(WORK, '18_sensor_residual.png'), dpi=130)
print('✅ 18_sensor_residual.png / .csv')

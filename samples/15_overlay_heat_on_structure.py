# -*- coding: utf-8 -*-
"""
【重ねる】OpenFOAM の温度を FrontISTR の形状に載せ、「熱 → 変形」を1つの物体で見る

12 では流体と構造を「同じ場所に並べた」だけだった。
ここでは本当に1つの物体にまとめる。

  形 : FrontISTR の節点 ＋ 変位（変形後の形。見えるように倍率をかける）
  色 : OpenFOAM の温度を、その節点の位置へ持ってきたもの
  時間: 0〜600秒を30秒おき（21コマ）。ヒーター 15W は 0〜300秒だけ ON

  温度の持ってき方: FrontISTR の各節点に近い OpenFOAM のセル8個から、
                    距離の逆数で重み付け平均（102_1 が連成で使った方法と同じ）

実行:
  ../.venv/bin/python 15_overlay_heat_on_structure.py [--scale 変形倍率(既定500)]
出力（_work/）:
  15_heat_deform_overlay.usda   … Omniverse で開く本体（cm単位・4コマ/秒）
  15_heat_deform_history.csv    … 時刻ごとの最高温度・最大変位・最大応力
  15_heat_deform_history.png    … 上の表のグラフ
"""
import os
import re
import sys
import csv
import importlib.util
import numpy as np
from pxr import Usd, UsdGeom, UsdLux, Sdf, Vt, Gf

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
BASE = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample'
CFD = os.path.join(BASE, '102_0_openfoam_hollow_cylinder_heat_transfer')
FEM = os.path.join(BASE, '102_1_frontistr_hollow_cylinder_thermal_expansion', 'case')
OUT = os.path.join(WORK, '15_heat_deform_overlay.usda')

TIMES = list(range(0, 601, 30))    # 秒
TCPS = 4                           # 再生速度：4コマ/秒（21コマ≒5秒）
SCALE = float(sys.argv[sys.argv.index('--scale') + 1]) if '--scale' in sys.argv else 500.0
M2CM = 100.0                       # シーンは cm（USDは単位を自動変換しないので明示）

# 09 の読み込み関数（msh / res / 外表面）を再利用
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fr)


def read_foam_list(path, vector=False):
    """OpenFOAM の internalField を読む（uniform / nonuniform 両対応）"""
    txt = open(path, encoding='utf-8', errors='ignore').read()
    m = re.search(r'internalField\s+uniform\s+([-\d.eE+]+)\s*;', txt)
    if m:
        return float(m.group(1))
    m = re.search(r'internalField\s+nonuniform\s+List<\w+>\s*(\d+)\s*\(', txt)
    n, body = int(m.group(1)), txt[m.end():]
    if vector:
        v = re.findall(r'\(([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\)', body)[:n]
        return np.array(v, dtype=float)
    return np.array(body.split(')')[0].split()[:n], dtype=float)


def turbo(v):
    import matplotlib
    return matplotlib.colormaps['turbo'](np.clip(v, 0, 1))[:, :3].astype(np.float32)


print('=== 1. 構造（FrontISTR）の形を読む ===')
msh = [f for f in os.listdir(os.path.join(FEM, 't_0')) if f.endswith('.msh')][0]
nodes, elems = fr.parse_msh(os.path.join(FEM, 't_0', msh))
ids = sorted(nodes)
id2idx = {nid: i for i, nid in enumerate(ids)}
X0 = np.array([nodes[i] for i in ids])                    # m
faces = fr.extract_surface(elems, id2idx)
cnt = np.array([len(f) for f in faces])
idx = np.concatenate(faces)
print(f'   節点 {len(X0):,} / 要素 {len(elems):,} / 外表面 {len(faces):,} 面')
print(f'   範囲 X {X0[:,0].min()*1e3:.1f}〜{X0[:,0].max()*1e3:.1f} / Z {X0[:,2].min()*1e3:.1f}〜{X0[:,2].max()*1e3:.1f} mm')

print('=== 2. 流体・熱（OpenFOAM）のセル中心を読み、節点との対応を作る ===')
C = read_foam_list(os.path.join(CFD, '300', 'solid', 'C'), vector=True)
print(f'   セル {len(C):,}  範囲 X {C[:,0].min()*1e3:.1f}〜{C[:,0].max()*1e3:.1f} / Z {C[:,2].min()*1e3:.1f}〜{C[:,2].max()*1e3:.1f} mm')
K = 8
nn = np.empty((len(X0), K), dtype=int)
w = np.empty((len(X0), K))
for k in range(0, len(X0), 400):                         # 近い8セル（numpyだけで計算）
    d = np.linalg.norm(X0[k:k+400, None, :] - C[None, :, :], axis=2)
    j = np.argpartition(d, K, axis=1)[:, :K]
    dj = np.take_along_axis(d, j, axis=1)
    nn[k:k+400], w[k:k+400] = j, 1.0 / np.maximum(dj, 1e-9)
w /= w.sum(1, keepdims=True)
print(f'   各節点に近いセル{K}個と重みを計算した')

print('=== 3. 時刻ごとに 温度・変位・応力 を集める ===')
rows, Tn_all, D_all, M_all = [], [], [], []
for t in TIMES:
    T = read_foam_list(os.path.join(CFD, str(t), 'solid', 'T'))
    T = np.full(len(C), T) if np.isscalar(T) else T
    Tn = (T[nn] * w).sum(1)                               # 節点の温度
    _, res = fr.parse_res(os.path.join(FEM, f't_{t}', msh.replace('.msh', '.res.0.1')))
    D = res['DISPLACEMENT'][:, :3]
    Mi = res['NodalMISES'][:, 0]
    dm = np.linalg.norm(D, axis=1)
    rows.append(dict(time_s=t, heater='ON' if t < 300 else 'OFF',
                     T_max_C=round(Tn.max()-273.15, 3), T_mean_C=round(Tn.mean()-273.15, 3),
                     T_diff_K=round(Tn.max()-Tn.min(), 3),
                     disp_max_um=round(dm.max()*1e6, 3), mises_max_MPa=round(Mi.max()/1e6, 3)))
    Tn_all.append(Tn); D_all.append(D); M_all.append(Mi)
    print(f'   t={t:3d}s  温度 {Tn.min()-273.15:5.2f}〜{Tn.max()-273.15:5.2f}℃  '
          f'最大変位 {dm.max()*1e6:6.2f} µm  最大応力 {Mi.max()/1e6:6.2f} MPa')

lo, hi = min(a.min() for a in Tn_all), max(a.max() for a in Tn_all)
print(f'   色の範囲（全時刻共通）: {lo-273.15:.2f}〜{hi-273.15:.2f} ℃')

print('=== 4. USD に書く（1つの物体：形＝変形後、色＝温度） ===')
if os.path.exists(OUT):
    os.remove(OUT)
st = Usd.Stage.CreateNew(OUT)
UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(st, 0.01)
st.SetStartTimeCode(0); st.SetEndTimeCode(len(TIMES) - 1)
st.SetTimeCodesPerSecond(TCPS); st.SetFramesPerSecond(TCPS)
st.GetRootLayer().customLayerData = {
    'source_cfd': os.path.basename(CFD), 'source_fem': os.path.basename(os.path.dirname(FEM)),
    'deformation_scale': SCALE, 'time_code_to_seconds': 30, 'T_color_min_K': float(lo), 'T_color_max_K': float(hi)}
world = UsdGeom.Xform.Define(st, '/World'); st.SetDefaultPrim(world.GetPrim())
mesh = UsdGeom.Mesh.Define(st, '/World/HeatDeform')
mesh.CreateFaceVertexCountsAttr(Vt.IntArray(cnt.tolist()))
mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(idx.tolist()))
mesh.CreateSubdivisionSchemeAttr('none'); mesh.CreateDoubleSidedAttr(True)
pv = UsdGeom.PrimvarsAPI(mesh)
col = pv.CreatePrimvar('displayColor', Sdf.ValueTypeNames.Color3fArray, UsdGeom.Tokens.vertex)
pT = pv.CreatePrimvar('T', Sdf.ValueTypeNames.FloatArray, UsdGeom.Tokens.vertex)
pD = pv.CreatePrimvar('displacement', Sdf.ValueTypeNames.Vector3fArray, UsdGeom.Tokens.vertex)
pM = pv.CreatePrimvar('mises', Sdf.ValueTypeNames.FloatArray, UsdGeom.Tokens.vertex)
for f, (t, Tn, D, Mi) in enumerate(zip(TIMES, Tn_all, D_all, M_all)):
    P = (X0 + D * SCALE) * M2CM                           # 変形後の形（倍率つき）→ cm
    mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(P.astype(np.float32)), f)
    col.Set(Vt.Vec3fArray.FromNumpy(turbo((Tn - lo) / (hi - lo))), f)
    pT.Set(Vt.FloatArray.FromNumpy(Tn.astype(np.float32)), f)
    pD.Set(Vt.Vec3fArray.FromNumpy(D.astype(np.float32)), f)
    pM.Set(Vt.FloatArray.FromNumpy(Mi.astype(np.float32)), f)
st.GetRootLayer().Save()
print(f'   ✅ {os.path.basename(OUT)}  ({os.path.getsize(OUT)/1e6:.1f} MB) / 変形倍率 ×{SCALE:g}')

print('=== 5. 表とグラフ ===')
csvp = os.path.join(WORK, '15_heat_deform_history.csv')
with open(csvp, 'w', newline='', encoding='utf-8-sig') as fcsv:
    wr = csv.DictWriter(fcsv, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'
if os.path.exists(fp):
    fm.fontManager.addfont(fp); plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
t = [r['time_s'] for r in rows]
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
for a, key, lab, c in [(ax[0], 'T_max_C', '最高温度 [℃]', '#d32f2f'), (ax[1], 'disp_max_um', '最大変位 [µm]', '#1565c0'),
                       (ax[2], 'mises_max_MPa', '最大応力（ミーゼス）[MPa]', '#6a1b9a')]:
    a.axvspan(0, 300, color='#fff3e0'); a.text(150, 0.02, 'ヒーター ON（15W）', ha='center', transform=a.get_xaxis_transform(), color='#e65100')
    a.plot(t, [r[key] for r in rows], 'o-', color=c); a.set_title(lab); a.set_xlabel('時間 [秒]'); a.grid(alpha=.3)
ax[0].plot(t, [r['T_mean_C'] for r in rows], 's--', color='#ef9a9a', label='平均温度'); ax[0].legend()
fig.suptitle('熱 → 変形：温度が上がると膨らみ、温度差が大きいほど応力が出る（OpenFOAM→FrontISTR 一方向連成）')
fig.tight_layout(); fig.savefig(os.path.join(WORK, '15_heat_deform_history.png'), dpi=130)
print('   ✅ 15_heat_deform_history.csv / .png')

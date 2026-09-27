# -*- coding: utf-8 -*-
"""
【可視化】ParaView(pvbatch)で OpenFOAM の結果を3Dレンダリングする

GUIを開かずにコマンドラインで3D画像を生成する。
Omniverseが使えるようになったら、同じデータで見比べるための「基準」になる。

出力:
  14_pv_1_surface.png   外観（温度）
  14_pv_2_slice_xz.png  xz断面（内部の温度分布）
  14_pv_3_timeseries.png 時間変化（4時刻を並べる）

実行:
  pvbatch.exe 14_paraview_render.py
"""
from paraview.simple import *
import os

CASE = r"F:\work\002_CAE\openfoam\20251017_OpenCAE2025\ana001_buoyantPimple_temp_001\post.foam"
OUT = r"D:\work\002_CAE\Omniverse\_work"
paraview.simple._DisableFirstRenderCameraReset()

foam = OpenFOAMReader(registrationName='case', FileName=CASE)
foam.MeshRegions = ['internalMesh']
foam.CellArrays = ['T', 'U', 'p']
foam.UpdatePipeline()
times = foam.TimestepValues
b = foam.GetDataInformation().GetBounds()
cx, cy, cz = (b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2
dx, dy, dz = b[1]-b[0], b[3]-b[2], b[5]-b[4]
print(f'時刻 {len(times)}個 ({times[0]}〜{times[-1]})')
print(f'寸法 X:{dx:.3f} Y:{dy:.3f} Z:{dz:.3f} m')

view = GetActiveViewOrCreate('RenderView')
view.ViewSize = [1500, 1000]
view.Background = [1, 1, 1]
view.UseColorPaletteForBackground = 0
view.OrientationAxesVisibility = 1
view.OrientationAxesLabelColor = [0, 0, 0]

lut = GetColorTransferFunction('T')
lut.ApplyPreset('Cool to Warm', True)


def setup_bar(rep):
    rep.SetScalarBarVisibility(view, True)
    bar = GetScalarBar(lut, view)
    bar.Title = 'Temperature [K]'
    bar.ComponentTitle = ''
    bar.TitleColor = [0, 0, 0]
    bar.LabelColor = [0, 0, 0]
    bar.TitleFontSize = 18
    bar.LabelFontSize = 15


def set_camera(elev=20, azim=-45, zoom=1.0):
    """斜め前方から見る標準的な視点にする"""
    view.CameraFocalPoint = [cx, cy, cz]
    r = max(dx, dy, dz) * 2.2 / zoom
    import math
    e, a = math.radians(elev), math.radians(azim)
    view.CameraPosition = [cx + r*math.cos(e)*math.sin(a),
                           cy - r*math.cos(e)*math.cos(a),
                           cz + r*math.sin(e)]
    view.CameraViewUp = [0, 0, 1]     # Z上向き
    view.ResetCamera(False)


# ===== ① 外観 =====
t_last = times[-1]
view.ViewTime = t_last
foam.UpdatePipeline(t_last)
disp = Show(foam, view, 'UnstructuredGridRepresentation')
disp.Representation = 'Surface'
ColorBy(disp, ('CELLS', 'T'))
disp.RescaleTransferFunctionToDataRange(True, False)
setup_bar(disp)
set_camera(elev=22, azim=-50)
Render()
SaveScreenshot(os.path.join(OUT, '14_pv_1_surface.png'), view, ImageResolution=[1500, 1000])
print('保存: 14_pv_1_surface.png')

# ===== ② xz断面（yで切る＝内部が見える） =====
Hide(foam, view)
sl = Slice(registrationName='slice', Input=foam)
sl.SliceType = 'Plane'
sl.SliceType.Origin = [cx, cy, cz]
sl.SliceType.Normal = [0, 1, 0]
sd = Show(sl, view, 'GeometryRepresentation')
ColorBy(sd, ('CELLS', 'T'))
sd.RescaleTransferFunctionToDataRange(True, False)
setup_bar(sd)
# 断面は真正面から見る
view.CameraFocalPoint = [cx, cy, cz]
view.CameraPosition = [cx, cy - max(dx, dz)*2.4, cz]
view.CameraViewUp = [0, 0, 1]
view.ResetCamera(False)
Render()
SaveScreenshot(os.path.join(OUT, '14_pv_2_slice_xz.png'), view, ImageResolution=[1500, 1000])
print('保存: 14_pv_2_slice_xz.png')

# ===== ③ 時間変化（4時刻） =====
picks = [times[0], times[len(times)//3], times[2*len(times)//3], times[-1]]
for i, t in enumerate(picks):
    view.ViewTime = t
    sl.UpdatePipeline(t)
    Render()
    SaveScreenshot(os.path.join(OUT, f'14_pv_3_t{i}.png'), view, ImageResolution=[900, 620])
    print(f'  t={t}: 14_pv_3_t{i}.png')
print('DONE')

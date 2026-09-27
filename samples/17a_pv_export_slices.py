# -*- coding: utf-8 -*-
"""
【Omniverse用の下準備】ParaView(pvbatch)で断面と内部構造を切り出して保存する
  - 縦断面（xz、奥行き中央）と床近くの水平断面（xy）を 4時刻（5/15/30/40秒）
  - 内部構造（壁）を1つの面データに
出力: _work/19_slices/*.vtp （テキスト形式。17b_slices_to_usd.py で USD にする）
実行: pvbatch.exe 17a_pv_export_slices.py
"""
from paraview.simple import *
import os
CASE = r"F:\work\002_CAE\openfoam\20251017_OpenCAE2025\ana001_buoyantPimple_temp_001\post.foam"
OUT = r"D:\work\002_CAE\Omniverse\_work\19_slices"
TIMES = [5, 15, 30, 40]

foam = OpenFOAMReader(FileName=CASE)
foam.MeshRegions = ['internalMesh']
foam.CellArrays = ['T']
foam.UpdatePipeline(TIMES[-1])
b = foam.GetDataInformation().GetBounds()
cx, cy, cz = (b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2
print('bounds', [round(v, 4) for v in b])
zlow = b[4] + 0.12 * (b[5] - b[4])          # 床から12%の高さ

scene = GetAnimationScene()
scene.UpdateAnimationUsingDataTimeSteps()


def save(src, name, t):
    scene.AnimationTime = t                 # この時刻の結果を書き出す
    tri = Triangulate(Input=ExtractSurface(Input=MergeBlocks(Input=src)))
    tri.UpdatePipeline(t)
    SaveData(os.path.join(OUT, name), proxy=tri, ChooseArraysToWrite=1, CellDataArrays=['T'],
             DataMode='Ascii', CompressorType='None')

for t in (TIMES if not os.environ.get('WALLS_ONLY') else []):
    s1 = Slice(Input=foam); s1.SliceType = 'Plane'; s1.SliceType.Origin = [cx, cy, cz]; s1.SliceType.Normal = [0, 1, 0]
    s2 = Slice(Input=foam); s2.SliceType = 'Plane'; s2.SliceType.Origin = [cx, cy, zlow]; s2.SliceType.Normal = [0, 0, 1]
    save(s1, f'slice_xz_t{t}.vtp', t); save(s2, f'slice_xy_t{t}.vtp', t)
    print('saved t', t)

# 内部構造・壁（温度なし）… 境界ごとに別ファイル（表示するものを後で選ぶため）
walls = OpenFOAMReader(FileName=CASE)
names = [n for n in walls.GetProperty('MeshRegions').Available if n.startswith('patch/')]
print('patches', names)
for n in names:
    w = OpenFOAMReader(FileName=CASE)
    w.MeshRegions = [n]
    w.CellArrays = []
    tri = Triangulate(Input=ExtractSurface(Input=MergeBlocks(Input=w)))
    tri.UpdatePipeline(TIMES[-1])
    SaveData(os.path.join(OUT, 'wall_' + n.split('/')[-1] + '.vtp'), proxy=tri, DataMode='Ascii', CompressorType='None')
with open(os.path.join(OUT, 'info.txt'), 'w') as f:
    f.write(f'bounds {list(b)}\nzlow {zlow}\npatches {names}\n')
print('DONE')

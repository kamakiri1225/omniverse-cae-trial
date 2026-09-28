# -*- coding: utf-8 -*-
"""
【試験4-①】まったく違う形を作る（CAD → OpenFOAM 用の表面 STL → FrontISTR 用の四面体メッシュ）

どの形でも同じ手順で作れるように、形は「箱・円柱・六角柱を足す／引く」で定義する（SHAPES）。
ヒーターは「+X 側の平らな面」の、高さ 25.25〜75.25 mm（円筒と同じ）・幅 heater_w mm の長方形。

出力（形ごとに OUT/<形の名前>/）:
  shape.step              … CAD（確認用）
  specimen_mm.stl         … 部品の表面（OpenFOAM の snappyHexMesh 用、mm）
  heaterSelection_mm.stl  … ヒーターの面を選ぶための箱（OpenFOAM の topoSet 用、mm）
  fe_mesh.npz             … FrontISTR 用の四面体メッシュ（節点座標[m]・要素・ヒーターの節点）
  info.json               … 寸法・ヒーター・節点数など

使い方: ../../.venv-ai/bin/python 01_make_shapes.py [形の名前 ...]   （省略するとテスト用4つ、train と書くと学習用12個）
"""
import os, sys, json
import numpy as np
import gmsh

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'cae_data', 'shapes')
H = 100.5                     # 高さ [mm]（円筒と同じ）
HZ0, HZ1 = 25.25, 75.25       # ヒーターの高さの範囲 [mm]（円筒と同じ）
FE_SIZE = 3.5                 # FrontISTR 用の四面体の大きさ [mm]
STL_SIZE = 2.0                # OpenFOAM 用の表面の三角形の大きさ [mm]

# 形の定義。parts の各要素：('add'|'cut', 種類, 寸法…)。heater_face_x = ヒーターを貼る面の x [mm]、heater_yc = 中心の y
SHAPES = {
    'square_pipe': dict(label='角パイプ（外 75×75・穴 40×40）', heater_face_x=37.5, heater_yc=0.0, heater_w=60.0,
                        parts=[('add', 'box', -37.5, -37.5, 75, 75), ('cut', 'box', -20, -20, 40, 40)]),
    'hex_pipe':    dict(label='六角パイプ（対辺 75・丸穴 Φ40）', heater_face_x=37.5, heater_yc=0.0, heater_w=36.0,
                        parts=[('add', 'hex', 37.5), ('cut', 'cyl', 0, 0, 20)]),
    'L_block':     dict(label='L字ブロック（75×75・厚さ 30）', heater_face_x=37.5, heater_yc=-22.5, heater_w=24.0,
                        parts=[('add', 'box', -37.5, -37.5, 75, 30), ('add', 'box', -37.5, -37.5, 30, 75)]),
    'plate_2holes': dict(label='穴2つの厚板（40×120・縦穴 Φ20×2）', heater_face_x=20.0, heater_yc=0.0, heater_w=80.0,
                        parts=[('add', 'box', -20, -60, 40, 120), ('cut', 'cyl', 0, 35, 10), ('cut', 'cyl', 0, -35, 10)]),
}
# ---- 学習用の形（試験5）。上のテスト用4つは学習に入れない。Q = 熱量 [W] ----
TRAIN_SHAPES = {
    'rect_pipe_a': dict(label='長方形パイプ（外 60×90・穴 30×60）', heater_face_x=30.0, heater_yc=0.0, heater_w=50.0, Q=10,
                        parts=[('add', 'box', -30, -45, 60, 90), ('cut', 'box', -15, -30, 30, 60)]),
    'rect_pipe_b': dict(label='長方形パイプ（外 90×60・穴 60×30）', heater_face_x=45.0, heater_yc=0.0, heater_w=40.0, Q=20,
                        parts=[('add', 'box', -45, -30, 90, 60), ('cut', 'box', -30, -15, 60, 30)]),
    'oct_pipe':    dict(label='八角パイプ（対辺 75・丸穴 Φ40）', heater_face_x=37.5, heater_yc=0.0, heater_w=25.0, Q=10,
                        parts=[('add', 'ngon', 8, 37.5), ('cut', 'cyl', 0, 0, 20)]),
    'L_thin':      dict(label='L字（75×75・厚さ 20）', heater_face_x=37.5, heater_yc=-27.5, heater_w=14.0, Q=10,
                        parts=[('add', 'box', -37.5, -37.5, 75, 20), ('add', 'box', -37.5, -37.5, 20, 75)]),
    'L_thick':     dict(label='L字（75×75・厚さ 40）', heater_face_x=37.5, heater_yc=-17.5, heater_w=34.0, Q=20,
                        parts=[('add', 'box', -37.5, -37.5, 75, 40), ('add', 'box', -37.5, -37.5, 40, 75)]),
    'plate_1hole': dict(label='穴1つの厚板（40×120・縦穴 Φ20）', heater_face_x=20.0, heater_yc=0.0, heater_w=80.0, Q=20,
                        parts=[('add', 'box', -20, -60, 40, 120), ('cut', 'cyl', 0, 0, 10)]),
    'plate_thin':  dict(label='穴なしの板（30×100）', heater_face_x=15.0, heater_yc=0.0, heater_w=60.0, Q=10,
                        parts=[('add', 'box', -15, -50, 30, 100)]),
    'T_block':     dict(label='T字（75×75・厚さ 25、ヒーターは T の足の先）', heater_face_x=37.5, heater_yc=0.0, heater_w=20.0, Q=20,
                        parts=[('add', 'box', -37.5, -37.5, 25, 75), ('add', 'box', -37.5, -12.5, 75, 25)]),
    'U_block':     dict(label='U字（75×75・厚さ 20、ヒーターは底の面）', heater_face_x=37.5, heater_yc=0.0, heater_w=60.0, Q=10,
                        parts=[('add', 'box', -37.5, -37.5, 75, 75), ('cut', 'box', -37.5, -17.5, 55, 35)]),
    'solid_block': dict(label='中実の角ブロック（60×60）', heater_face_x=30.0, heater_yc=0.0, heater_w=50.0, Q=20,
                        parts=[('add', 'box', -30, -30, 60, 60)]),
    'D_shaft':     dict(label='Dカット軸（Φ75 の +X 側を平らに削る）', heater_face_x=30.0, heater_yc=0.0, heater_w=40.0, Q=10,
                        parts=[('add', 'cyl', 0, 0, 37.5), ('cut', 'box', 30, -40, 20, 80)]),
    'cross_block': dict(label='十字（75×75・厚さ 25）', heater_face_x=37.5, heater_yc=0.0, heater_w=20.0, Q=10,
                        parts=[('add', 'box', -37.5, -12.5, 75, 25), ('add', 'box', -12.5, -37.5, 25, 75)]),
}
ALL_SHAPES = {**SHAPES, **TRAIN_SHAPES}


def build(spec):
    """gmsh の OCC で形を作り、1つの体積にして返す"""
    occ = gmsh.model.occ; add, cut = [], []
    for op, kind, *a in spec['parts']:
        if kind == 'box':
            t = occ.addBox(a[0], a[1], 0, a[2], a[3], H)
        elif kind == 'cyl':
            t = occ.addCylinder(a[0], a[1], 0, 0, 0, H, a[2])
        elif kind in ('hex', 'ngon'):                          # 正 n 角形（hex は n=6）。a = (対辺の半分) または (n, 対辺の半分)。平らな面を +X に向ける
            n, ap = (6, a[0]) if kind == 'hex' else (int(a[0]), a[1])
            R = ap / np.cos(np.pi / n); pts = [occ.addPoint(R * np.cos(np.pi / n + k * 2 * np.pi / n), R * np.sin(np.pi / n + k * 2 * np.pi / n), 0) for k in range(n)]
            lines = [occ.addLine(pts[k], pts[(k + 1) % n]) for k in range(n)]
            face = occ.addPlaneSurface([occ.addCurveLoop(lines)])
            t = occ.extrude([(2, face)], 0, 0, H)[1][1]
        (add if op == 'add' else cut).append((3, t))
    vol = occ.fuse(add[:1], add[1:])[0] if len(add) > 1 else add
    if cut:
        vol = occ.cut(vol, cut)[0]
    occ.synchronize()
    return vol


def make(name, spec):
    d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True)
    # ---- 1. CAD と OpenFOAM 用の表面 ----
    gmsh.clear(); gmsh.model.add(name); build(spec)
    gmsh.write(os.path.join(d, 'shape.step'))
    gmsh.option.setNumber('Mesh.MeshSizeMax', STL_SIZE); gmsh.option.setNumber('Mesh.MeshSizeMin', STL_SIZE / 2)
    gmsh.model.mesh.generate(2); gmsh.write(os.path.join(d, 'specimen_mm.stl'))
    # ---- 2. ヒーターを選ぶ箱（面の少し内側〜外側、±0.5 mm の余裕は円筒のときと同じ考え方） ----
    xf, yc, w = spec['heater_face_x'], spec['heater_yc'], spec['heater_w']
    gmsh.clear(); gmsh.model.add('sel')
    gmsh.model.occ.addBox(xf - 0.5, yc - w / 2 - 0.5, HZ0 - 0.5, 2.5, w + 1.0, (HZ1 - HZ0) + 1.0); gmsh.model.occ.synchronize()
    gmsh.option.setNumber('Mesh.MeshSizeMax', 5.0); gmsh.model.mesh.generate(2); gmsh.write(os.path.join(d, 'heaterSelection_mm.stl'))
    # ---- 3. FrontISTR 用の四面体メッシュ（1次の四面体） ----
    gmsh.clear(); gmsh.model.add(name + '_fe'); build(spec)
    gmsh.option.setNumber('Mesh.MeshSizeMax', FE_SIZE); gmsh.option.setNumber('Mesh.MeshSizeMin', FE_SIZE / 2)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes(); xyz = xyz.reshape(-1, 3)
    et, etags, enodes = gmsh.model.mesh.getElements(3)
    tet = np.asarray(enodes[list(et).index(4)]).reshape(-1, 4)          # 4 = 1次の四面体
    # 使われている節点だけ、1 から振り直す
    used = np.unique(tet); remap = {int(t): i for i, t in enumerate(used)}
    pos = {int(t): i for i, t in enumerate(tags)}
    X = xyz[[pos[int(t)] for t in used]] / 1000.0                          # [m]
    E = np.vectorize(remap.get)(tet)
    # 体積が負の要素は並びを入れ替える（FrontISTR は右手系の並びを前提）
    v = np.einsum('ij,ij->i', np.cross(X[E[:, 1]] - X[E[:, 0]], X[E[:, 2]] - X[E[:, 0]]), X[E[:, 3]] - X[E[:, 0]])
    E[v < 0] = E[v < 0][:, [0, 2, 1, 3]]
    heater = ((np.abs(X[:, 0] - xf / 1000) < 1e-6) & (np.abs(X[:, 1] - yc / 1000) <= w / 2000 + 1e-6)
              & (X[:, 2] >= HZ0 / 1000 - 1e-6) & (X[:, 2] <= HZ1 / 1000 + 1e-6))
    np.savez(os.path.join(d, 'fe_mesh.npz'), X=X, E=E, heater=heater)
    info = dict(name=name, label=spec['label'], heater_face_x_mm=xf, heater_yc_mm=yc, heater_w_mm=w, heater_z_mm=[HZ0, HZ1],
                height_mm=H, n_nodes=int(len(X)), n_tets=int(len(E)), n_heater_nodes=int(heater.sum()),
                volume_cm3=float(abs(v).sum() / 6 * 1e6), fe_size_mm=FE_SIZE)
    json.dump(info, open(os.path.join(d, 'info.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(name, info['n_nodes'], '節点', info['n_tets'], '要素', f"体積 {info['volume_cm3']:.0f} cm3", 'ヒーター節点', info['n_heater_nodes'], flush=True)


if __name__ == '__main__':
    gmsh.initialize(); gmsh.option.setNumber('General.Terminal', 0)
    names = sys.argv[1:] or list(SHAPES)
    if names == ['train']:
        names = list(TRAIN_SHAPES)
    for n in names:
        make(n, ALL_SHAPES[n])
    gmsh.finalize()

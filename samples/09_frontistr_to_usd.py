# -*- coding: utf-8 -*-
"""
【実データ検証②】FrontISTR の結果を USD に載せる

OpenFOAM（流体）に続き、FrontISTR（構造）も USD にできるかを確認する。
これができると「流体＋構造を1つの空間に並べる」が成立する。

対応:
  - メッシュ: FistrModel.msh の !NODE / !ELEMENT TYPE=351(6節点三角柱) ほか
  - 結果    : FistrModel.res.0.N の DISPLACEMENT / NodalMISES など節点値
  - 表面抽出: 1回しか現れない面＝外表面、として取り出す
  - 変形図  : 節点座標 + 変位×倍率 を時刻サンプルとして書く

使い方:
  ../.venv/bin/python 09_frontistr_to_usd.py <ケースフォルダ> [--scale 変形倍率]
例:
  ../.venv/bin/python 09_frontistr_to_usd.py /mnt/d/work/002_CAE/frontistr/work/20260707_biMetal
"""
import os
import re
import sys
import glob
import time
from collections import defaultdict
import numpy as np
from pxr import Usd, UsdGeom, Gf, Vt, Sdf

# FrontISTRの要素タイプ → 面の定義（節点の並び。0始まりに直した局所番号）
ELEM_FACES = {
    341: [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)],                    # 四面体4節点
    351: [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)],  # 三角柱6節点
    361: [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
          (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],                      # 六面体8節点
}
NODES_PER_ELEM = {341: 4, 351: 6, 361: 8, 342: 10, 352: 15, 362: 20}


def parse_msh(path):
    """FistrModel.msh → (節点ID→座標, 要素リスト[(type, [節点ID...])])"""
    nodes, elems = {}, []
    section, etype = None, None
    with open(path, encoding='utf-8', errors='ignore') as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith('!'):
                head = s.upper()
                if head.startswith('!NODE'):
                    section = 'NODE'
                elif head.startswith('!ELEMENT'):
                    section = 'ELEM'
                    m = re.search(r'TYPE\s*=\s*(\d+)', s, re.I)
                    etype = int(m.group(1)) if m else None
                else:
                    section = None
                continue
            if section == 'NODE':
                p = [x for x in s.replace(',', ' ').split() if x]
                if len(p) >= 4:
                    nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
            elif section == 'ELEM' and etype in NODES_PER_ELEM:
                p = [x for x in s.replace(',', ' ').split() if x]
                n = NODES_PER_ELEM[etype]
                if len(p) >= n + 1:
                    elems.append((etype, [int(x) for x in p[1:1 + n]]))
    return nodes, elems


def parse_res(path):
    """FistrModel.res.0.N → (時刻, {成分名: (nNode,dim)配列})"""
    txt = open(path, encoding='utf-8', errors='ignore').read()
    tm = re.search(r'TOTALTIME\s*\n\s*([-\d.eE+]+)', txt)
    total_time = float(tm.group(1)) if tm else 0.0

    dm = re.search(r'\*data\s*\n', txt)
    body = txt[dm.end():]
    lines = body.split('\n')
    n_node, n_elem = (int(x) for x in lines[0].split()[:2])
    n_ncomp = int(lines[1].split()[0])
    dims = [int(x) for x in lines[2].split()[:n_ncomp]]
    names = [lines[3 + i].strip() for i in range(n_ncomp)]
    total_dim = sum(dims)

    # 以降 「節点ID」→「値 total_dim個」 の繰り返し
    vals = np.full((n_node, total_dim), np.nan)
    i = 3 + n_ncomp
    count = 0
    while i < len(lines) and count < n_node:
        tok = lines[i].split()
        if len(tok) != 1:
            i += 1
            continue
        nid = int(tok[0])
        buf = []
        i += 1
        while i < len(lines) and len(buf) < total_dim:
            buf += [float(x) for x in lines[i].split()]
            i += 1
        vals[nid - 1, :] = buf[:total_dim]
        count += 1

    out, c = {}, 0
    for nm, d in zip(names, dims):
        out[nm] = vals[:, c:c + d]
        c += d
    return total_time, out


def extract_surface(elems, id2idx):
    """外表面＝1回しか現れない面。節点インデックス(0始まり)で返す"""
    face_count = defaultdict(list)
    for etype, nids in elems:
        if etype not in ELEM_FACES:
            continue
        for lf in ELEM_FACES[etype]:
            gids = tuple(id2idx[nids[k]] for k in lf)
            face_count[tuple(sorted(gids))].append(gids)
    return [v[0] for v in face_count.values() if len(v) == 1]


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    case = os.path.abspath(sys.argv[1])
    dscale = 1.0
    if '--scale' in sys.argv:
        dscale = float(sys.argv[sys.argv.index('--scale') + 1])

    # FistrModel.msh 固定ではなく、ケース内の *.msh を自動検出する
    cand = sorted(glob.glob(os.path.join(case, '*.msh')))
    if not cand:
        print(f'❌ {case} に *.msh が無い'); sys.exit(1)
    msh = cand[0]
    base = os.path.basename(msh)[:-4]          # 例: hollow_cylinder_thermal_expansion

    print(f'ケース  : {case}')
    t0 = time.perf_counter()
    nodes, elems = parse_msh(msh)
    ids = sorted(nodes)
    id2idx = {nid: i for i, nid in enumerate(ids)}
    pts0 = np.array([nodes[n] for n in ids])
    print(f'[メッシュ] 節点 {len(ids):,} / 要素 {len(elems):,}  ({time.perf_counter()-t0:.1f}s)')
    print(f'[メッシュ] 寸法 {(pts0.max(0)-pts0.min(0)).round(4)} m')

    t0 = time.perf_counter()
    faces = extract_surface(elems, id2idx)
    print(f'[表面] 外表面の面 {len(faces):,} 個  ({time.perf_counter()-t0:.1f}s)')

    res_files = sorted(
        [f for f in os.listdir(case) if re.fullmatch(re.escape(base) + r'\.res\.0\.\d+', f)],
        key=lambda f: int(f.rsplit('.', 1)[1]))
    if not res_files:
        print('❌ 結果ファイル(FistrModel.res.0.N)が無い'); sys.exit(1)

    steps = []
    for rf in res_files:
        tt, comp = parse_res(os.path.join(case, rf))
        steps.append((rf, tt, comp))
        keys = ', '.join(f'{k}({v.shape[1]})' for k, v in comp.items())
        mises = comp.get('NodalMISES')
        extra = f'  MISES max={np.nanmax(mises)/1e6:.1f} MPa' if mises is not None else ''
        print(f'[結果] {rf}  t={tt:g}  [{keys}]{extra}')

    # ---- USD 書き出し ----
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '_work'))
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'09_{os.path.basename(case)}.usda')

    stage = Usd.Stage.CreateNew(out)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)     # FrontISTRは通常メートル
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(len(steps) - 1)
    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())

    mesh = UsdGeom.Mesh.Define(stage, '/World/FrontISTR')
    counts = [len(f) for f in faces]
    indices = [i for f in faces for i in f]
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray(counts))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(indices))
    mesh.CreateSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)

    pv = UsdGeom.PrimvarsAPI(mesh.GetPrim())
    mises_pv = pv.CreatePrimvar('mises', Sdf.ValueTypeNames.FloatArray, UsdGeom.Tokens.vertex)
    disp_pv = pv.CreatePrimvar('displacement', Sdf.ValueTypeNames.Vector3fArray, UsdGeom.Tokens.vertex)
    col_pv = pv.CreatePrimvar('displayColor', Sdf.ValueTypeNames.Color3fArray, UsdGeom.Tokens.vertex)

    all_m = np.concatenate([s[2]['NodalMISES'].ravel() for s in steps if 'NodalMISES' in s[2]])
    vmin, vmax = float(np.nanmin(all_m)), float(np.nanmax(all_m))
    span = (vmax - vmin) or 1.0

    pts_attr = mesh.CreatePointsAttr()
    for ti, (rf, tt, comp) in enumerate(steps):
        d = comp.get('DISPLACEMENT', np.zeros_like(pts0))
        pts = pts0 + d[:, :3] * dscale                      # ← 変形形状
        pts_attr.Set(Vt.Vec3fArray([Gf.Vec3f(*map(float, p)) for p in pts]), Usd.TimeCode(ti))
        disp_pv.Set(Vt.Vec3fArray([Gf.Vec3f(*map(float, v)) for v in d[:, :3]]), Usd.TimeCode(ti))
        m = comp.get('NodalMISES', np.zeros((len(pts0), 1))).ravel()
        mises_pv.Set(Vt.FloatArray([float(x) for x in m]), Usd.TimeCode(ti))
        nrm = np.clip((m - vmin) / span, 0, 1)
        col_pv.Set(Vt.Vec3fArray([Gf.Vec3f(float(v), float(0.25*(1-abs(2*v-1))), float(1-v))
                                  for v in nrm]), Usd.TimeCode(ti))

    stage.GetRootLayer().Save()
    print(f'\n✅ USD出力: {out}  ({os.path.getsize(out)/1e6:.1f} MB)')
    print(f'   面 {len(faces):,} / 時刻 {len(steps)} / 変形倍率 {dscale}')
    print(f'   ミーゼス応力: {vmin/1e6:.2f} 〜 {vmax/1e6:.2f} MPa')

    # ---- 読み戻し検証 ----
    st2 = Usd.Stage.Open(out)
    m2 = UsdGeom.Mesh(st2.GetPrimAtPath('/World/FrontISTR'))
    p0 = np.array(m2.GetPointsAttr().Get(Usd.TimeCode(0)))
    pN = np.array(m2.GetPointsAttr().Get(Usd.TimeCode(len(steps)-1)))
    mv = np.array(UsdGeom.PrimvarsAPI(m2.GetPrim()).GetPrimvar('mises').Get(Usd.TimeCode(len(steps)-1)))
    print(f'\n[検証] 読み戻し')
    print(f'   変形量の最大: {np.abs(pN-p0).max()*1000:.3f} mm')
    print(f'   最終ステップのMISES: {mv.min()/1e6:.2f}〜{mv.max()/1e6:.2f} MPa')
    print('   → FrontISTRの実データがUSDに載った')


if __name__ == '__main__':
    main()

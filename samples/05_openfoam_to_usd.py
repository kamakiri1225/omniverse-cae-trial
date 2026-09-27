# -*- coding: utf-8 -*-
"""
【実データ検証】手持ちのOpenFOAMケースを USD に持ち込む

NVIDIA公式プラグイン(omniSciOpenFoamFileFormat)は ABI の都合でこの環境では動かないため、
「そもそも自分のOpenFOAMデータをOmniverseに持ち込めるのか」を、自前のリーダーで確認する。

やること:
  1. constant/polyMesh から 点・面・境界 を読む
  2. 指定時刻のスカラー場(例: 温度T)を読む
  3. 境界パッチの面を USD の Mesh にし、セル値を面の primvar として載せる
  4. 時刻を進めてアニメーションにする

使い方:
  ../.venv/bin/python 05_openfoam_to_usd.py <ケースのパス> [場の名前] [--max-time N]
例:
  ../.venv/bin/python 05_openfoam_to_usd.py /mnt/f/work/.../ana001_buoyantPimple_temp_001 T
"""
import os
import re
import sys
import time
import numpy as np
from pxr import Usd, UsdGeom, Gf, Vt, Sdf


# ============================================================
# OpenFOAM の ASCII ファイルを読むための最小パーサ
# ============================================================
def strip_header(text):
    """FoamFile{...} ヘッダとコメント行を落として本体だけ返す"""
    # /* ... */ 形式のバナーを除去
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    # FoamFile { ... } ブロックを除去
    m = re.search(r'FoamFile\s*\{.*?\}', text, flags=re.S)
    if m:
        text = text[m.end():]
    # // 行コメント除去
    text = re.sub(r'//.*', '', text)
    return text


def read_points(path):
    """constant/polyMesh/points → (N,3) 配列"""
    body = strip_header(open(path, encoding='utf-8', errors='ignore').read())
    m = re.search(r'(\d+)\s*\((.*)\)\s*$', body, flags=re.S)
    n = int(m.group(1))
    nums = np.fromstring(m.group(2).replace('(', ' ').replace(')', ' '), sep=' ')
    pts = nums.reshape(-1, 3)
    assert len(pts) == n, f'points数が不一致: {len(pts)} != {n}'
    return pts


def read_faces(path):
    """constant/polyMesh/faces → 面ごとの頂点インデックス列のリスト"""
    body = strip_header(open(path, encoding='utf-8', errors='ignore').read())
    m = re.search(r'(\d+)\s*\((.*)\)\s*$', body, flags=re.S)
    n = int(m.group(1))
    inner = m.group(2)
    faces = []
    # "4(1 2 3 4)" のような並び
    for fm in re.finditer(r'(\d+)\s*\(([^)]*)\)', inner):
        faces.append(np.fromstring(fm.group(2), sep=' ', dtype=np.int64))
    assert len(faces) == n, f'faces数が不一致: {len(faces)} != {n}'
    return faces


def read_owner(path):
    """faces → 所属セル番号（面の値をセル値から引くのに使う）"""
    body = strip_header(open(path, encoding='utf-8', errors='ignore').read())
    m = re.search(r'(\d+)\s*\((.*)\)\s*$', body, flags=re.S)
    return np.fromstring(m.group(2), sep=' ', dtype=np.int64)


def read_boundary(path):
    """constant/polyMesh/boundary → [(名前, nFaces, startFace, type), ...]"""
    body = strip_header(open(path, encoding='utf-8', errors='ignore').read())
    patches = []
    for pm in re.finditer(r'([A-Za-z_][\w\-.]*)\s*\{([^{}]*)\}', body, flags=re.S):
        name, blk = pm.group(1), pm.group(2)
        nf = re.search(r'nFaces\s+(\d+)', blk)
        sf = re.search(r'startFace\s+(\d+)', blk)
        ty = re.search(r'type\s+(\w+)', blk)
        if nf and sf:
            patches.append((name, int(nf.group(1)), int(sf.group(1)),
                            ty.group(1) if ty else '?'))
    return patches


def read_scalar_field(path, n_cells):
    """時刻ディレクトリのスカラー場 → (nCells,) 配列。uniform表記にも対応"""
    body = strip_header(open(path, encoding='utf-8', errors='ignore').read())
    m = re.search(r'internalField\s+nonuniform\s+List<scalar>\s*(\d+)\s*\((.*?)\)\s*;',
                  body, flags=re.S)
    if m:
        return np.fromstring(m.group(2), sep=' ')
    m = re.search(r'internalField\s+uniform\s+([-\d.eE+]+)\s*;', body)
    if m:
        return np.full(n_cells, float(m.group(1)))
    raise ValueError(f'internalFieldを解釈できない: {path}')


# ============================================================
# メイン
# ============================================================
def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    case = os.path.abspath(sys.argv[1])
    field_name = sys.argv[2] if len(sys.argv) > 2 else 'T'
    max_time = 6
    if '--max-time' in sys.argv:
        max_time = int(sys.argv[sys.argv.index('--max-time') + 1])
    # マルチリージョン(CHT)対応: constant/<region>/polyMesh, <time>/<region>/<field>
    region = None
    if '--region' in sys.argv:
        region = sys.argv[sys.argv.index('--region') + 1]

    print(f'ケース   : {case}')
    print(f'対象の場 : {field_name}')

    pm = (os.path.join(case, 'constant', region, 'polyMesh') if region
          else os.path.join(case, 'constant', 'polyMesh'))
    if region:
        print(f'領域     : {region}')
    if not os.path.isdir(pm):
        print('❌ constant/polyMesh が無い'); sys.exit(1)

    # ---- メッシュ読み込み ----
    t0 = time.perf_counter()
    points = read_points(os.path.join(pm, 'points'))
    print(f'[メッシュ] 点 {len(points):,} 個  ({time.perf_counter()-t0:.1f}s)')

    t0 = time.perf_counter()
    faces = read_faces(os.path.join(pm, 'faces'))
    print(f'[メッシュ] 面 {len(faces):,} 個  ({time.perf_counter()-t0:.1f}s)')

    owner = read_owner(os.path.join(pm, 'owner'))
    n_cells = int(owner.max()) + 1
    print(f'[メッシュ] セル {n_cells:,} 個')

    patches = read_boundary(os.path.join(pm, 'boundary'))
    print(f'[メッシュ] 境界パッチ {len(patches)} 個:')
    for name, nf, sf, ty in patches:
        print(f'            {name:<20} type={ty:<16} faces={nf:,}')

    # ---- 時刻ディレクトリ ----
    times = sorted(
        [d for d in os.listdir(case)
         if re.fullmatch(r'\d+(\.\d+)?', d) and
         os.path.exists(os.path.join(case, d, region, field_name) if region
                        else os.path.join(case, d, field_name))],
        key=float)
    if not times:
        print(f'❌ 場 "{field_name}" を持つ時刻ディレクトリが無い'); sys.exit(1)
    if len(times) > max_time:
        step = max(1, len(times) // max_time)
        times = times[::step][:max_time]
    print(f'[時刻] 使用: {times}')

    # ---- USD 書き出し（境界パッチの面だけを可視化用に出す）----
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '_work')
    os.makedirs(out_dir, exist_ok=True)
    tag = f'{os.path.basename(case)}_{region}' if region else os.path.basename(case)
    out = os.path.join(out_dir, f'05_{tag}_{field_name}.usda')

    stage = Usd.Stage.CreateNew(out)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)     # OpenFOAMは通常メートル
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(len(times) - 1)

    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())
    root = UsdGeom.Xform.Define(stage, '/World/OpenFOAM')

    # 各時刻の場を読む
    fields = {}
    for ti, t in enumerate(times):
        fp = (os.path.join(case, t, region, field_name) if region
              else os.path.join(case, t, field_name))
        vals = read_scalar_field(fp, n_cells)
        fields[ti] = vals
        print(f'[場] t={t:<6} {field_name}: min={vals.min():.3f} max={vals.max():.3f} '
              f'mean={vals.mean():.3f}')

    all_vals = np.concatenate([v for v in fields.values()])
    vmin, vmax = float(all_vals.min()), float(all_vals.max())
    span = (vmax - vmin) or 1.0

    # 境界パッチごとにUSDメッシュを作る（内部セルは面が多すぎるので外表面のみ）
    n_written = 0
    for name, nf, sf, ty in patches:
        if nf == 0:
            continue
        pfaces = faces[sf:sf + nf]
        pcells = owner[sf:sf + nf]

        # 使われる点だけ抜き出してインデックスを振り直す
        used = np.unique(np.concatenate(pfaces))
        remap = {int(g): i for i, g in enumerate(used)}
        pts = points[used]

        counts = [len(f) for f in pfaces]
        indices = [remap[int(v)] for f in pfaces for v in f]

        safe = re.sub(r'\W', '_', name)
        if not re.match(r'[A-Za-z_]', safe):
            safe = 'p_' + safe
        mesh = UsdGeom.Mesh.Define(stage, f'/World/OpenFOAM/{safe}')
        mesh.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, p)) for p in pts]))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray(counts))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(indices))
        mesh.CreateSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)

        pv = UsdGeom.PrimvarsAPI(mesh.GetPrim())
        fpv = pv.CreatePrimvar(field_name, Sdf.ValueTypeNames.FloatArray,
                               UsdGeom.Tokens.uniform)      # uniform = 面ごと
        cpv = pv.CreatePrimvar('displayColor', Sdf.ValueTypeNames.Color3fArray,
                               UsdGeom.Tokens.uniform)

        for ti in fields:
            fv = fields[ti][pcells]                          # 面の値 = 隣接セルの値
            fpv.Set(Vt.FloatArray([float(x) for x in fv]), Usd.TimeCode(ti))
            nrm = np.clip((fv - vmin) / span, 0, 1)
            cpv.Set(Vt.Vec3fArray([Gf.Vec3f(float(v), float(0.25*(1-abs(2*v-1))),
                                            float(1-v)) for v in nrm]),
                    Usd.TimeCode(ti))
        n_written += 1

    stage.GetRootLayer().Save()
    size = os.path.getsize(out) / 1e6
    print(f'\n✅ USD出力: {out}')
    print(f'   パッチ {n_written} 個 / 時刻 {len(times)} ステップ / {size:.1f} MB')
    print(f'   {field_name} の範囲: {vmin:.3f} 〜 {vmax:.3f}')

    # ---- 読み戻し検証 ----
    st2 = Usd.Stage.Open(out)
    prim = next(p for p in st2.Traverse() if p.IsA(UsdGeom.Mesh))
    pv2 = UsdGeom.PrimvarsAPI(prim).GetPrimvar(field_name)
    v0 = np.array(pv2.Get(Usd.TimeCode(0)))
    vN = np.array(pv2.Get(Usd.TimeCode(len(times) - 1)))
    print(f'\n[検証] 読み戻し {prim.GetPath()}')
    print(f'   t=0    : min={v0.min():.3f} max={v0.max():.3f}')
    print(f'   t={len(times)-1}    : min={vN.min():.3f} max={vN.max():.3f}')
    print('   → OpenFOAMの実データがUSDに載った')


if __name__ == '__main__':
    main()

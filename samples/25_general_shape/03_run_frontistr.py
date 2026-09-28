# -*- coding: utf-8 -*-
"""
【試験4-③】どんな形でも使える FrontISTR（熱膨張）：02 の OpenFOAM の温度から、変形・応力を 5 秒おき 121 時刻ぶん計算する

  円筒用（102_1）との違いは「メッシュ」だけ。
    102_1 : 円筒専用の六面体メッシュ（半径4・円周48・高さ20 分割）をプログラムで作る
    ここ  : 01 で gmsh が作った四面体メッシュ（1次、TYPE=341）を使う → 形を選ばない
  温度の移し方（近いセル8個からの距離の重み付き平均）、材料（鋼材）、拘束（3-2-1 の最小拘束）、
  基準温度（20 ℃）、結果の読み方は 102_1 と同じ部品（fistr_case.py・openfoam_temperature.py）を使う。

  3-2-1 の最小拘束：底面（z=0）の3点を選ぶ。A は x・y・z を固定、B（A から x 方向に離れた点）は y・z、
  C（A から y 方向に離れた点）は z だけ固定。部品が自由に熱膨張でき、剛体の動きだけを止める。

使い方: ../../.venv-ai/bin/python 03_run_frontistr.py <形の名前> [並列数]
出力  : Omniverse/cae_data/F_<形の名前>/t_<時刻>/（FrontISTR の入力と結果）、
        Omniverse/cae_data/F_<形の名前>/result.npz（時刻・節点座標・要素・ヒーター節点・温度℃・変位µm・ミーゼス応力MPa）
"""
import os, sys, re, json, time, subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import yaml
from scipy.spatial import cKDTree

P102 = Path('/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion')
sys.path.insert(0, str(P102 / 'python'))
import fistr_case                                                    # noqa: E402  （102_1 の部品）
from openfoam_temperature import load_solid_cell_temperatures, _read_of_scalar_field, _read_of_vector_field   # noqa: E402

ROOT = Path(__file__).resolve().parents[2] / 'cae_data'
MAT = yaml.safe_load((P102 / 'config' / 'material_properties_steel.yaml').read_text(encoding='utf-8'))
TIMES = list(range(0, 601, 5))


def pick_321(X):
    """底面の節点から 3-2-1 の最小拘束に使う3点を選ぶ"""
    b = np.where(np.abs(X[:, 2] - X[:, 2].min()) < 1e-9)[0]; P = X[b]
    A = b[np.argmin(P[:, 0] + P[:, 1])]                                # 左下の角に近い点
    d = X[b] - X[A]
    B = b[np.argmax(d[:, 0] - 3 * np.abs(d[:, 1]))]                    # A から x 方向にいちばん離れた点
    C = b[np.argmax(d[:, 1] - 3 * np.abs(d[:, 0]))]                    # A から y 方向にいちばん離れた点
    return int(A) + 1, int(B) + 1, int(C) + 1


def write_mesh(case_dir, X, E, fix):
    L = ['!HEADER', ' FrontISTR thermal expansion (general shape, TET 341)', '!NODE']
    L += [f'{i + 1:8d}, {x:.12g}, {y:.12g}, {z:.12g}' for i, (x, y, z) in enumerate(X)]
    L.append('!ELEMENT, TYPE=341')
    L += [f'{i + 1:8d}, ' + ', '.join(f'{n + 1:8d}' for n in e) for i, e in enumerate(E)]
    L += ['!NGROUP, NGRP=NALL'] + fistr_case._format_group_ids(list(range(1, len(X) + 1)))
    for g, n in zip(('FIX_XYZ', 'FIX_YZ', 'FIX_Z'), fix):
        L += [f'!NGROUP, NGRP={g}', f' {n}']
    L += ['!EGROUP, EGRP=EALL'] + fistr_case._format_group_ids(list(range(1, len(E) + 1)))
    L += ['!MATERIAL, NAME=STEEL, ITEM=3', '!ITEM=1, SUBITEM=2', f" {MAT['young_modulus_Pa']:.10g}, {MAT['poisson_ratio']:.10g}",
          '!ITEM=2, SUBITEM=1', f" {MAT['density_kg_m3']:.10g}", '!ITEM=3, SUBITEM=1', f" {MAT['thermal_expansion_coeff_per_K']:.10g}",
          '!SECTION, TYPE=SOLID, EGRP=EALL, MATERIAL=STEEL', ' 1.0', '!END']
    (case_dir / f'{fistr_case.CASE_NAME}.msh').write_text('\n'.join(L) + '\n')


def _read_label_list(path):
    """OpenFOAM の labelList（cellProcAddressing など）を読む"""
    m = re.search(r'^(\d+)\s*\n\(\s*\n(.*?)\n\)', path.read_text(), re.S | re.M)
    return np.array(m.group(2).split(), dtype=np.int64)


def solid_temperatures(of_case, t):
    """固体のセル中心と温度。並列計算の分割フォルダ（processor*）があれば、まとめ直さずに直接読み集める。
    （D ドライブ上ではまとめ直し reconstructPar に 1ケース数時間かかったため）
      各 processor の cellProcAddressing ＝「この processor の i 番目のセルは、全体の何番目のセルか」の表"""
    procs = sorted(of_case.glob('processor*'))
    if not procs:
        return load_solid_cell_temperatures(of_case, str(t))
    C = _read_of_vector_field(of_case / '0' / 'solid' / 'C')            # 全体のセル中心（時刻 0 に書いたもの）
    T = np.full(len(C), np.nan)
    for p in procs:
        addr = _read_label_list(p / 'constant' / 'solid' / 'polyMesh' / 'cellProcAddressing')
        v = _read_of_scalar_field(p / str(t) / 'solid' / 'T')
        T[addr] = v if len(v) == len(addr) else v[0]
    if np.isnan(T).any():
        raise RuntimeError(f'{of_case} t={t}: 温度が埋まらないセルがある')
    return C, T


def one_time(args):
    """1時刻：OpenFOAM の固体温度 → 節点温度 → FrontISTR → 変位・応力"""
    of_case, case_dir, t, X, E, fix = args
    case_dir.mkdir(parents=True, exist_ok=True)
    centers, temps = solid_temperatures(of_case, t)
    d, j = cKDTree(centers).query(X, k=8); w = 1.0 / np.maximum(d, 1e-12)
    Tn = (w * temps[j]).sum(1) / w.sum(1)                            # 近いセル8個からの距離の重み付き平均（102_1 と同じ）
    write_mesh(case_dir, X, E, fix); fistr_case.write_hecmw_ctrl(case_dir)
    fistr_case.write_cnt(case_dir, list(range(1, len(X) + 1)), Tn, reference_temperature=MAT['reference_temperature_K'],
                         young_modulus=MAT['young_modulus_Pa'], poisson_ratio=MAT['poisson_ratio'],
                         thermal_expansion_coeff=MAT['thermal_expansion_coeff_per_K'])
    fistr_case.run_fistr(case_dir)
    U = fistr_case.read_displacement(case_dir); M = fistr_case.read_nodal_scalar_group(case_dir, 'NodalMISES')
    n = len(X)
    return t, Tn - 273.15, np.array([U[i] for i in range(1, n + 1)]) * 1e6, np.array([M[i] for i in range(1, n + 1)]) / 1e6


def main():
    name = sys.argv[1]; nw = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    of_case = ROOT / f'G_{name}'; out = ROOT / f'F_{name}'; out.mkdir(exist_ok=True)
    Z = np.load(ROOT / 'shapes' / name / 'fe_mesh.npz'); X, E, heater = Z['X'], Z['E'], Z['heater']
    # セル中心の座標（全時刻に C を書く。形は時間で変わらないが、102_1 の読み込み部品が時刻ごとに C を読むため）
    if list(of_case.glob('processor*')):                                   # 分割フォルダから読む：時刻 0 のセル中心だけ書けばよい
        if not (of_case / '0' / 'solid' / 'C').exists():
            subprocess.run(['bash', '-c', f'source /usr/lib/openfoam/openfoam2406/etc/bashrc && cd {of_case} && '
                            'postProcess -func writeCellCentres -region solid -time 0 > log.writeCellCentres 2>&1'], check=True)
    elif not (of_case / '5' / 'solid' / 'C').exists():
        subprocess.run(['bash', '-c', f'source /usr/lib/openfoam/openfoam2406/etc/bashrc && cd {of_case} && '
                        'postProcess -func writeCellCentres -region solid > log.writeCellCentres 2>&1'], check=True)
    fix = pick_321(X); t0 = time.time()
    with ProcessPoolExecutor(nw) as ex:
        res = sorted(ex.map(one_time, [(of_case, out / f't_{t}', t, X, E, fix) for t in TIMES]), key=lambda r: r[0])
    T = np.stack([r[1] for r in res]); U = np.stack([r[2] for r in res]); M = np.stack([r[3] for r in res])
    np.savez(out / 'result.npz', times=np.array(TIMES), X=X, E=E, heater=heater, T=T.astype(np.float32), U=U.astype(np.float32), M=M.astype(np.float32))
    info = dict(shape=name, n_nodes=int(len(X)), fix_321=fix, fistr_sec=time.time() - t0, workers=nw,
                maxT_C=float(T.max()), maxD_um=float(np.linalg.norm(U, axis=2).max()), maxM_MPa=float(M.max()))
    json.dump(info, open(out / 'info.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

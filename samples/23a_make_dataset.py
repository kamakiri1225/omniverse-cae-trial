# -*- coding: utf-8 -*-
"""【手法比較の準備】試験2（ON 時間7条件）の結果を1つのファイルにまとめる（毎回の読み込み 40秒を省く）
出力: _work/23_dataset.npz（条件・時刻・全節点の温度/変位/応力・節点座標）"""
import os, re, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, '..', '_work')
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cae_data'); NAME = 'hollow_cylinder_thermal_expansion'
ORIG = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py')); fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)
DS = [150, 200, 250, 300, 350, 450, 500]; TIMES = list(range(0, 601, 5))
def cdir(d, t): return os.path.join(ORIG if d == 300 else os.path.join(ROOT, f'fr_D{d}', 'case'), f't_{t}')
def temp(cnt):
    m = re.search(r'!TEMPERATURE[^\n]*\n(.*?)(?=\n!|\Z)', open(cnt).read(), re.S); dd = {}
    for l in m.group(1).strip().splitlines():
        p = l.replace(',', ' ').split()
        if len(p) >= 2: dd[int(p[0])] = float(p[1])
    return np.array([dd[k] for k in sorted(dd)])
nodes, _ = fr.parse_msh(os.path.join(ORIG, 't_0', f'{NAME}.msh')); XYZ = np.array([nodes[i] for i in sorted(nodes)])
cond, F = [], []
for d in DS:
    for t in TIMES:
        _, res = fr.parse_res(os.path.join(cdir(d, t), f'{NAME}.res.0.1'))
        F.append(np.stack([temp(os.path.join(cdir(d, t), f'{NAME}.cnt')) - 273.15, *(res['DISPLACEMENT'][:, :3].T * 1e6), res['NodalMISES'][:, 0] / 1e6], 1))
        cond.append((d, t))
np.savez(os.path.join(WORK, '23_dataset.npz'), cond=np.array(cond), F=np.array(F, np.float32), xyz=XYZ)
print('saved', np.array(F).shape)

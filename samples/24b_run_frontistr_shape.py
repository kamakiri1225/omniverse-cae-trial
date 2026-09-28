# -*- coding: utf-8 -*-
"""
【形を変えた学習データ 2】24a の OpenFOAM 結果ごとに FrontISTR（熱膨張）を回す

102_1 の実行スクリプト（run_timehistory.py）は、円筒の半径が固定（内 20 mm・外 37.5 mm）になっている。
ここでは、その半径の値だけを差し替えてから同じスクリプトを動かす（元のファイルは書き換えない）。
メッシュの分割数（半径4・円周48・高さ20）は同じなので、どの形でも節点は 5,040 個・同じ並び。

使い方: ../.venv-ai/bin/python 24b_run_frontistr_shape.py <OpenFOAM のケース> <出力先> <直径の倍率>
例    : ../.venv-ai/bin/python 24b_run_frontistr_shape.py Omniverse/cae_data/S20_Q15 Omniverse/cae_data/fr_S20_Q15/case 2.0
"""
import sys
import shutil
from pathlib import Path

FR = Path('/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/python')
SRC_OF = Path('/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer')
sys.path.insert(0, str(FR))
import run_thermal_expansion as rte      # noqa: E402
import run_timehistory as rth            # noqa: E402

of_case, case_root, s = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3])
rte.INNER_RADIUS = 0.020 * s               # ★ 半径だけ差し替え（run_one_time はこの値を使う）
rte.OUTER_RADIUS = 0.0375 * s
# セル中心座標 C：形が変わるとメッシュも変わるので、元のケースからコピーせず、このケースで作る
import subprocess, os  # noqa: E402
if not (of_case / '5' / 'solid' / 'C').exists():
    subprocess.run(['bash', '-c', f'source /usr/lib/openfoam/openfoam2406/etc/bashrc && cd {of_case} && '
                    'postProcess -func writeCellCentres -region solid > log.writeCellCentres 2>&1'], check=True)
sys.argv = ['run_timehistory.py', '--of-case', str(of_case), '--case-root', str(case_root), '--interval', '5']
rth.main()

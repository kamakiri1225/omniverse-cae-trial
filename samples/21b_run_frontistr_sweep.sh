#!/bin/bash
# 【条件違いの学習データを作る 2】21a の OpenFOAM 結果（ヒーター 5〜30 W）ごとに FrontISTR（熱膨張）を回す
#   102_1 の実行スクリプト run_timehistory.py をそのまま使う（0〜600秒、5秒おき＝121回）
#   メッシュは変わらないので、セル中心座標 C は元のケースからコピーする
# 使い方: bash 21b_run_frontistr_sweep.sh 5 10 20 25 30
SRC_OF=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
FR=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/python
PY=/mnt/d/work/002_CAE/Omniverse/.venv-ai/bin/python
ROOT=$(cd "$(dirname "$0")/.." && pwd)/cae_data
for P in "$@"; do
  D=$ROOT/Q$P
  for t in $(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$'); do
    [ -d $D/$t/solid ] && cp --update=none $SRC_OF/300/solid/C $D/$t/solid/C
  done
  ( cd $FR && OMP_NUM_THREADS=2 $PY run_timehistory.py --of-case $D --case-root $ROOT/fr_Q$P/case --interval 5 > $ROOT/fr_Q$P.log 2>&1; echo "done Q=$P" >> $ROOT/fr_done.txt ) &
  echo "started FrontISTR sweep Q=$P"
done
wait

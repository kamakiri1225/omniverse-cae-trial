#!/bin/bash
# 【条件違い 2 の学習データ】22a の OpenFOAM 結果（ON 時間 150〜500 秒）ごとに FrontISTR を回す
#   102_1 の実行スクリプト run_timehistory.py をそのまま使う（0〜600秒、5秒おき＝121回）
#   メッシュは変わらないので、セル中心座標 C は元のケースからコピーする
# 使い方: bash 22b_run_frontistr_duration.sh 150 200 250 350 450 500
SRC_OF=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
FR=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/python
PY=/mnt/d/work/002_CAE/Omniverse/.venv-ai/bin/python
ROOT=$(cd "$(dirname "$0")/.." && pwd)/cae_data
for P in "$@"; do
  D=$ROOT/D$P
  for t in $(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$'); do
    [ -d $D/$t/solid ] && cp --update=none $SRC_OF/300/solid/C $D/$t/solid/C
  done
  ( cd $FR && OMP_NUM_THREADS=2 $PY run_timehistory.py --of-case $D --case-root $ROOT/fr_D$P/case --interval 5 > $ROOT/fr_D$P.log 2>&1; echo "done D=$P" >> $ROOT/fr_done_D.txt ) &
  echo "started FrontISTR sweep D=$P"
done
wait

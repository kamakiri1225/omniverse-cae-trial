#!/bin/bash
# 【条件違いの学習データを作る】ヒーターの強さだけを変えて、102_0（OpenFOAM 熱）を並列で回す
#   元のケース（15 W）の メッシュ・設定 をコピーし、0/solid/T の Q だけ書き換える
#   計算は Omniverse/cae_data で行う
# 使い方: bash 21a_run_condition_sweep.sh 5 10 20 25 30
set -e
SRC=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
ROOT=$(cd "$(dirname "$0")/.." && pwd)/cae_data
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
mkdir -p $ROOT
for P in "$@"; do
  D=$ROOT/Q$P
  rm -rf $D; mkdir -p $D
  cp -r $SRC/constant $SRC/system $D/
  cp -r $SRC/0.orig $D/0.orig 2>/dev/null || true
  cp -r $SRC/0 $D/0
  # ヒーターの熱量（0〜300秒）を 15 W → P W に
  sed -i "s/(0       15)/(0       $P)/; s/(299.999 15)/(299.999 $P)/" $D/0/solid/T
  grep -A6 "heaterPower" $D/0/solid/T | grep -E "\(0 |299.999" | tr -s ' ' | head -2
  (cd $D && nohup chtMultiRegionFoam > log.chtMultiRegionFoam 2>&1 &)
  echo "started Q=$P W in $D"
done

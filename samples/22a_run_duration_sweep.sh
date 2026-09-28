#!/bin/bash
# 【条件違い 2】ヒーターの強さは 15 W のまま、ON にしている時間（ON 時間）だけを変えて OpenFOAM を並列で回す
#   元は 0〜300秒 ON。これを D 秒 ON に変える（D 秒で OFF）
# 使い方: bash 22a_run_duration_sweep.sh 150 200 250 350 450 500
set -e
SRC=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
ROOT=$(cd "$(dirname "$0")/.." && pwd)/cae_data
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
for D in "$@"; do
  C=$ROOT/D$D; rm -rf $C; mkdir -p $C
  cp -r $SRC/constant $SRC/system $SRC/0 $C/
  sed -i "s/(299.999 15)/($((D-1)).999 15)/; s/(300     0)/($D     0)/" $C/0/solid/T
  grep -A7 "heaterPower" $C/0/solid/T | grep -E "^\s+\(" | tr -s ' ' | tr '\n' ' '; echo
  (cd $C && nohup chtMultiRegionFoam > log.chtMultiRegionFoam 2>&1 &)
  echo "started D=$D s"
done

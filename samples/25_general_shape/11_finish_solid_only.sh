#!/bin/bash
# 【試験5-補助】OpenFOAM の計算は終わったが「全部のまとめ直し」が遅いケースを、固体だけまとめ直して FrontISTR まで進める
# 使い方: bash 11_finish_solid_only.sh 形の名前 ...
cd "$(dirname "$0")"; CAE=$(cd ../.. && pwd)/cae_data; PYA=$(cd ../.. && pwd)/.venv-ai/bin/python; L=$CAE/run_train_cases.log
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
for n in "$@"; do (
  D=$CAE/G_$n
  for p in $(pgrep -x reconstructPar); do [ "$(readlink /proc/$p/cwd)" = "$D" ] && kill $p; done; sleep 3
  grep -q "^End" $D/log.par || { echo "[$(date +%H:%M)] $n：OpenFOAM が終わっていない" >> $L; exit 1; }
  cd $D && reconstructPar -region solid -newTimes > log.reconstruct.solid 2>&1 && cp log.par log.chtMultiRegionFoam \
    && echo "[$(date +%H:%M)] OpenFOAM 完了（固体だけまとめ直し）$n" >> $L \
    && cd - > /dev/null && $PYA 03_run_frontistr.py $n 4 > $CAE/fr5_$n.log 2>&1 && echo "[$(date +%H:%M)] FrontISTR 完了 $n" >> $L
) & done; wait

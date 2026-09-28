#!/bin/bash
# 【試験5-①】学習用の12形：OpenFOAM（6コア×4ケースずつ順番に）→ 終わったケースから FrontISTR
#   形は 01_make_shapes.py train で作っておく。熱量は 01 の TRAIN_SHAPES の Q。
#   計算データは Omniverse/cae_data/G_<形>/（OpenFOAM）、F_<形>/（FrontISTR）。進み具合は cae_data/run_train_cases.log
# 使い方: bash 10_run_train_cases.sh      （このフォルダで実行）
cd "$(dirname "$0")"; HERE=$(pwd); CAE=$(cd ../.. && pwd)/cae_data; PYA=$(cd ../.. && pwd)/.venv-ai/bin/python
L=$CAE/run_train_cases.log; export HERE CAE PYA L
echo "[$(date +%H:%M)] start" >> $L
run_one() {  # 形:熱量
  n=${1%%:*}; q=${1##*:}; cd $HERE
  FG=1 bash 02_run_openfoam.sh 6 $q $n > $CAE/of5_$n.log 2>&1
  if tail -3 $CAE/G_$n/log.chtMultiRegionFoam 2>/dev/null | grep -q "^End"; then
    echo "[$(date +%H:%M)] OpenFOAM 完了 $n" >> $L
    $PYA 03_run_frontistr.py $n 4 > $CAE/fr5_$n.log 2>&1 && echo "[$(date +%H:%M)] FrontISTR 完了 $n" >> $L
  else
    echo "[$(date +%H:%M)] OpenFOAM 失敗 $n（$CAE/G_$n/log.* を確認）" >> $L
  fi
}
export -f run_one
$PYA -c "import importlib.util as u; s=u.spec_from_file_location('m','01_make_shapes.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print('\n'.join(f'{k}:{v[\"Q\"]}' for k,v in m.TRAIN_SHAPES.items()))" \
  | xargs -P 4 -I{} bash -c 'run_one {}'
echo "[$(date +%H:%M)] all done" >> $L

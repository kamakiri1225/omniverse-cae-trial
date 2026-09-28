#!/bin/bash
# 【試験5-②】見張り役：OpenFOAM が終わったケースから順に FrontISTR（03）へ進め、全部そろったら学習（20）を始める
#   まとめ直し（reconstructPar）が動いていたら止める（03 は processor* から直接読むので不要。D ドライブ上だと数時間かかる）
cd "$(dirname "$0")"; CAE=$(cd ../.. && pwd)/cae_data; PYA=$(cd ../.. && pwd)/.venv-ai/bin/python; L=$CAE/run_train_cases.log
NAMES="rect_pipe_a rect_pipe_b oct_pipe L_thin L_thick plate_1hole plate_thin T_block U_block solid_block D_shaft cross_block"
echo "[$(date +%H:%M)] 見張り開始" >> $L
while true; do
  left=0
  for n in $NAMES; do
    D=$CAE/G_$n; [ -f $CAE/F_$n/result.npz ] && continue; left=$((left+1))
    [ -f $D/log.par ] && grep -q "^End" $D/log.par || continue
    [ -f $CAE/F_$n.running ] && continue
    for p in $(pgrep -x reconstructPar); do [ "$(readlink /proc/$p/cwd)" = "$D" ] && kill $p; done
    cp $D/log.par $D/log.chtMultiRegionFoam; touch $CAE/F_$n.running
    ( $PYA 03_run_frontistr.py $n 4 > $CAE/fr5_$n.log 2>&1 && echo "[$(date +%H:%M)] FrontISTR 完了 $n" >> $L || echo "[$(date +%H:%M)] FrontISTR 失敗 $n" >> $L; rm -f $CAE/F_$n.running ) &
    echo "[$(date +%H:%M)] OpenFOAM 完了 → FrontISTR 開始 $n" >> $L
  done
  [ $left -eq 0 ] && break
  sleep 60
done
wait
echo "[$(date +%H:%M)] 12ケースそろった → 3手法の学習と比較（20_train_compare.py）" >> $L
$PYA 20_train_compare.py > $CAE/train5.log 2>&1
echo "[$(date +%H:%M)] 学習と比較 完了（exit $?）" >> $L

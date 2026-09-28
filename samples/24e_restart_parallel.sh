#!/bin/bash
# 【並列に切り替え】1コアで回している OpenFOAM を止め、途中の時刻から並列計算で続ける（終わったら結果を1つにまとめ直す）
# 使い方: bash 24e_restart_parallel.sh S20_Q15:14 S20_Q25:14 S125_Q10:4 ...（ケース名:コア数）
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
for C in "$@"; do
  N=${C%%:*}; NP=${C##*:}; D=$(cd "$(dirname "$0")/.." && pwd)/cae_data/$N
  # 前に並列で起動したときの「終わったらまとめる」処理（このケースのフォルダにいる bash）→ mpirun → 計算の順に止める
  for x in bash mpirun chtMultiRegionF; do
    for p in $(pgrep -x $x); do [ "$(readlink /proc/$p/cwd)" = "$D" ] && [ $p != $$ ] && kill $p; done
  done
  sleep 5
  # 並列の途中結果は processor* の中にしかない → 消す前に1つにまとめ直す（まだまとめていない時刻だけ）
  if [ -d $D/processor0 ]; then
    # 止めた瞬間に書きかけだった最新の時刻（どれかの processor で solid/T か fluid/T が無い）は、全 processor から消す
    pl=$(ls $D/processor0 | grep -E '^[0-9]+(\.[0-9]+)?$' | sort -g | tail -1)
    for q in $D/processor*; do [ -f $q/$pl/solid/T ] && [ -f $q/$pl/fluid/T ] || { rm -rf "${D:?}"/processor*/"${pl:?}"; break; }; done
    # 1つ上のフォルダ側で書きかけ（solid が無い等）の時刻は、まとめ直しの対象にするため消しておく
    for t in $(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$'); do [ "$t" = 0 ] || [ -f $D/$t/solid/T ] || rm -rf "${D:?}/${t:?}"; done
    (cd $D && reconstructPar -allRegions -newTimes > log.reconstruct.restart 2>&1)
    # まとめ直した結果を全時刻で確認。1つでも欠けていたら processor* を消さずに中止（途中結果を失わないため）
    bad=""; for t in $(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$'); do [ -f $D/$t/solid/T ] && [ -f $D/$t/solid/p ] && [ -f $D/$t/fluid/U ] || bad="$bad $t"; done
    if [ -n "$bad" ]; then echo "!! $N: まとめ直し後も欠けあり（$bad）。processor* は残して中止。log.reconstruct.restart を確認"; continue; fi
  fi
  [ -f $D/log.chtMultiRegionFoam ] && mv $D/log.chtMultiRegionFoam $D/log.serial.$(date +%H%M%S)   # 前の記録は時刻つきで残す
  # 最後の時刻が書きかけなら消す（T が無いもの）
  last=$(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$' | sort -g | tail -1); [ -f $D/$last/solid/T ] && [ -f $D/$last/solid/p ] && [ -f $D/$last/fluid/U ] || rm -rf "${D:?}/${last:?}"
  sed -i "s/^numberOfSubdomains .*/numberOfSubdomains $NP;/" $D/system/decomposeParDict
  cp $D/system/decomposeParDict $D/system/fluid/; cp $D/system/decomposeParDict $D/system/solid/   # 領域ごとにも必要
  rm -rf "${D:?}"/processor*                       # 前回の分割の残りを消す（混ざると大きさが合わないエラー）
  (cd $D && decomposePar -allRegions -latestTime -force > log.decompose 2>&1 && \
     (mpirun --oversubscribe --bind-to none -np $NP chtMultiRegionFoam -parallel > log.par 2>&1 && \
      reconstructPar -allRegions > log.reconstruct 2>&1 && cp log.par log.chtMultiRegionFoam) ) > /dev/null 2>&1 &   # 失敗したときはログを写さない（写すと待ち側が FATAL で止まる）
  echo "restart $N on $NP cores from t=$(ls $D | grep -E '^[0-9]+(\.[0-9]+)?$' | sort -g | tail -1)"
done

#!/bin/bash
# 【試験4-②】01 で作った形ごとに、OpenFOAM（固体＋周りの空気の熱の流れ）を並列で回す
#   円筒のケース（102_0）の設定をそのまま使い、CAD を作る部分（FreeCAD）だけ 01 の表面ファイルに差し替える。
#   ヒーターの熱量は Q W、0〜300 秒 ON、600 秒まで。
# 使い方: bash 02_run_openfoam.sh <コア数> <熱量W> 形の名前 ...
#   例  : bash 02_run_openfoam.sh 6 15 square_pipe hex_pipe L_block plate_2holes
# FG=1 を付けると、終わるまで待つ（例: FG=1 bash 02_run_openfoam.sh 6 10 L_thin）
# 出力  : Omniverse/cae_data/G_<形の名前>/（0〜600 の時刻フォルダ。log.chtMultiRegionFoam の最後に End が出たら完了）
SRC=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
ROOT=$(cd "$(dirname "$0")/../.." && pwd)/cae_data; NP=$1; Q=$2; shift 2
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
for N in "$@"; do
  D=$ROOT/G_$N; S=$ROOT/shapes/$N
  [ -f $S/specimen_mm.stl ] || { echo "!! $S に形がない（先に 01_make_shapes.py）"; continue; }
  [ -e "$D" ] && { echo "!! $D は既にある（消してから実行）"; continue; }
  mkdir -p $D/cad/generated
  cp -r $SRC/system $SRC/0.orig $SRC/config $D/
  cp -r $SRC/constant $D/constant
  rm -rf $D/constant/polyMesh $D/constant/fluid/polyMesh $D/constant/solid/polyMesh $D/constant/triSurface/* $D/constant/extendedFeatureEdgeMesh
  cp $S/specimen_mm.stl $S/heaterSelection_mm.stl $D/cad/generated/
  # Allrun.pre から FreeCAD の部分を除く（表面ファイルは 01 で作ってある）
  python3 - "$SRC/Allrun.pre" "$D/Allrun.pre" <<'PY'
import sys
s = open(sys.argv[1], encoding='utf-8').read()
a = s.index('FREECADCMD='); b = s.index('runApplication -s specimenScale')
open(sys.argv[2], 'w', encoding='utf-8').write(s[:a] + 'mkdir -p constant/triSurface\n\n' + s[b:])
PY
  chmod +x $D/Allrun.pre
  sed -i -E "s/\(0 +15\)/(0      $Q)/; s/\(299.999 +15\)/(299.999 $Q)/" $D/system/solid/changeDictionaryDict
  sed -i "s/^numberOfSubdomains .*/numberOfSubdomains $NP;/" $D/system/decomposeParDict
  cp $D/system/decomposeParDict $D/system/fluid/; cp $D/system/decomposeParDict $D/system/solid/
  echo "G_$N: 熱量 $(grep -o '(0 *[0-9]*)' $D/system/solid/changeDictionaryDict | head -1)、$NP コア"
  ( cd $D && ./Allrun.pre > log.Allrun.pre 2>&1 < /dev/null \
      && decomposePar -allRegions -force > log.decompose 2>&1 \
      && mpirun --oversubscribe --bind-to none -np $NP chtMultiRegionFoam -parallel > log.par 2>&1 \
      && cp log.par log.chtMultiRegionFoam ) > /dev/null 2>&1 &
  # ↑ まとめ直し（reconstructPar）はしない。FrontISTR（03）は processor* から固体の温度を直接読む。
  #   D ドライブ上ではまとめ直しに 1ケース数時間かかったため。ParaView などで見たいときは reconstructPar -allRegions
  [ "$FG" = 1 ] && wait $!      # FG=1 のときは終わるまで待つ（順番待ちで回すとき用）
done

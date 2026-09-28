#!/bin/bash
# 【形を変えた学習データ】直径（外径・内径）を s 倍、ヒーターの熱量を Q W にして、CAD → メッシュ → OpenFOAM を並列で回す
#   高さ・ヒーターの大きさ（50×100 mm）・ON 時間（0〜300秒）は元のまま
# 使い方: bash 24a_run_shape_sweep.sh 1.25:10 1.25:20 1.5:10 1.5:20 1.25:15 2.0:15 2.0:25
SRC=/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_0_openfoam_hollow_cylinder_heat_transfer
ROOT=$(cd "$(dirname "$0")/.." && pwd)/cae_data
source /usr/lib/openfoam/openfoam2406/etc/bashrc || true
for C in "$@"; do
  S=${C%%:*}; Q=${C##*:}; N=S${S/./}_Q$Q; D=$ROOT/$N
  rm -rf $D; mkdir -p $D/cad
  cp -r $SRC/system $SRC/0.orig $SRC/config $SRC/Allrun.pre $D/
  cp -r $SRC/constant $D/constant
  rm -rf $D/constant/polyMesh $D/constant/fluid/polyMesh $D/constant/solid/polyMesh $D/constant/triSurface/* $D/constant/extendedFeatureEdgeMesh
  cp $SRC/cad/create_model.py $D/cad/
  python3 - "$D/config/geometry.yaml" "$S" <<'PY'
import sys, re
p, s = sys.argv[1], float(sys.argv[2]); t = open(p, encoding='utf-8').read()
t = re.sub(r'outer_diameter_mm: [\d.]+', f'outer_diameter_mm: {75.0*s:.3f}', t)
t = re.sub(r'inner_diameter_mm: [\d.]+', f'inner_diameter_mm: {40.0*s:.3f}', t)
open(p, 'w', encoding='utf-8').write(t)
PY
  sed -i -E "s/\(0 +15\)/(0      $Q)/; s/\(299.999 +15\)/(299.999 $Q)/" $D/system/solid/changeDictionaryDict
  echo "$N: $(grep diameter $D/config/geometry.yaml | tr -s ' ' | tr '\n' ' ') Q: $(grep -A3 'mode *power' $D/system/solid/changeDictionaryDict | grep -o '(0 *[0-9]*)')"
  ( cd $D && FORCE_CAD_REBUILD=1 ./Allrun.pre > log.Allrun.pre 2>&1 < /dev/null && chtMultiRegionFoam > log.chtMultiRegionFoam 2>&1 ) &
done

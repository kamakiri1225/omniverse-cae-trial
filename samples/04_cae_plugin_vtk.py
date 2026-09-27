# -*- coding: utf-8 -*-
"""
【触り④】cae-openusd-plugins ― CAEファイルを「変換せずに」USDとして開く（検証記録）

Omniverse の CAE 対応でいちばん効くのがこれ。
  従来: OpenFOAM の結果 → 変換ツール → 中間ファイル → ビューア
  これ: OpenFOAM の結果を、そのまま USD の Stage として開く（遅延読み込み）

★ 2026-09-26 の検証結果（重要）★
  - PyPI の `cae-openusd-plugins` は **中身が空のプレースホルダ**（66バイト）。使えない。
    → 本物は GitHub Releases の zip を取得する。
  - GitHub Releases の zip（v0.1.1, usd-0.25.11, py312, linux-x86_64）を展開すると
    **21個のプラグイン（OpenFOAM / VTK / CGNS / EnSight / Eclipse / EDEM / FLASH 等）**が入っており、
    プラグイン登録（Plug.Registry）までは **成功する**。
  - ただし実際のロードで失敗する。原因は **C++ ABI 不一致**：
      undefined symbol: ..._ZN..._7TfToken15_GetEmptyStringB5cxx11Ev
    `B5cxx11` = `[abi:cxx11]`。プラグインは新ABI（_GLIBCXX_USE_CXX11_ABI=1）でビルドされているが、
    pip の `usd-core` ホイールは旧ABIビルドのため、シンボルが合わない。
    さらに pip版は**モノリシック**（libusd_ms.so 1本）で、プラグインが要求する
    **分割ライブラリ**（libusd_pcp.so 等）を持たない。
  - 結論: **pip の usd-core と CAEプラグインは組み合わせられない。**
    正しい使い方は次のいずれか。
      (a) OpenUSD を対応構成でソースビルドし、それに対してプラグインを使う
      (b) Omniverse Kit（kit-cae）の同梱USDランタイム上で使う ← NVIDIAの想定はこちら

このスクリプトは「どこまで行けて、どこで止まるか」を再現して記録するためのもの。

実行:
  PLUG=_work/cae_plugins/cae_openusd_plugins@0.1.1+openusd.usd-0.25.11.py312.linux-x86_64
  PXR_PLUGINPATH_NAME="$PWD/$PLUG/plugin/usd" ./.venv-usd2511/bin/python samples/04_cae_plugin_vtk.py
"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '_work')
os.makedirs(OUT, exist_ok=True)
VTK_PATH = os.path.join(OUT, '04_plate.vtk')

# ---- 1. テスト用の VTK(legacy ASCII) を自作 --------------------------------
NX, NY = 21, 21
xs, ys = np.linspace(0, 200.0, NX), np.linspace(0, 200.0, NY)
XX, YY = np.meshgrid(xs, ys)
TT = 100.0 * (1.0 - XX / 200.0)      # 左100℃→右0℃の線形分布（解析解）

with open(VTK_PATH, 'w') as f:
    f.write('# vtk DataFile Version 3.0\nplate temperature\nASCII\n')
    f.write(f'DATASET STRUCTURED_GRID\nDIMENSIONS {NX} {NY} 1\nPOINTS {NX*NY} float\n')
    for j in range(NY):
        for i in range(NX):
            f.write(f'{XX[j,i]:.4f} {YY[j,i]:.4f} 0.0\n')
    f.write(f'\nPOINT_DATA {NX*NY}\nSCALARS temperature float 1\nLOOKUP_TABLE default\n')
    for j in range(NY):
        for i in range(NX):
            f.write(f'{TT[j,i]:.4f}\n')

print(f'[1] VTK作成: {os.path.basename(VTK_PATH)} ({os.path.getsize(VTK_PATH)/1024:.1f} KB, '
      f'{NX}x{NY}格子, {TT.min():.0f}〜{TT.max():.0f}℃)')

# ---- 2. プラグインが認識されるか ------------------------------------------
from pxr import Plug, Usd

plugs = sorted(p.name for p in Plug.Registry().GetAllPlugins() if 'omniSci' in p.name)
if not plugs:
    print('[2] ❌ CAEプラグインが見つからない。環境変数 PXR_PLUGINPATH_NAME を確認')
    raise SystemExit(1)

print(f'[2] ✅ CAEプラグイン {len(plugs)}件を認識')
readers = [p for p in plugs if p.endswith('FileFormat')]
print(f'    うちファイル形式リーダー {len(readers)}件:')
for p in readers:
    print(f'      - {p}')

# ---- 3. 実際に開けるか（ここでABI不一致に当たる想定）-----------------------
print(f'\n[3] Usd.Stage.Open("{os.path.basename(VTK_PATH)}") を実行...')
try:
    stage = Usd.Stage.Open(VTK_PATH)
    if stage:
        print('    ✅ 開けた！（環境が合っている）')
        for prim in stage.Traverse():
            print(f'      {prim.GetPath()}  type={prim.GetTypeName()}')
    else:
        print('    ❌ Stageがnullで返った')
except Exception as e:
    msg = str(e)
    print('    ❌ 失敗（想定どおり）')
    if 'cxx11' in msg or 'undefined symbol' in msg:
        print('    原因: C++ ABI不一致。pip版 usd-core は旧ABI／モノリシックビルドのため、')
        print('          新ABI・分割ビルド前提のNVIDIAプラグインをロードできない。')
        print('    対策: OpenUSDをソースビルドするか、Omniverse Kit(kit-cae)上で使う。')
    elif 'cannot open shared object' in msg:
        print('    原因: 分割ライブラリ(libusd_pcp.so 等)が無い。pip版はlibusd_ms.so 1本のみ。')
    else:
        print('    詳細:', msg[:300])

print('\n--- まとめ ---')
print('  プラグインの「存在と対応形式」は確認できた（OpenFOAM含む21件）。')
print('  実データを開くには Omniverse Kit 環境が要る、というのが今回の結論。')

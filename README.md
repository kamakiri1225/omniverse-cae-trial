# NVIDIA Omniverse 調査・検証フォルダ

会社での導入検討にあたり、**Omniverseとは何か**を調べ、**CAEで実際に触ってみた**記録。

調査日: 2026-09-26

---

## ブラウザで見る（GitHub Pages）

- 🌐 **[Omniverse 試行報告（軽量版）](https://kamakiri1225.github.io/omniverse-cae-trial/docs/Omniverse%E8%A9%A6%E8%A1%8C%E5%A0%B1%E5%91%8A_%E8%BB%BD%E9%87%8F%E7%89%88.html)** … まずはこちら（画像を軽くした版）
- 🌐 [Omniverse 試行報告（画像を高画質で入れた版）](https://kamakiri1225.github.io/omniverse-cae-trial/docs/Omniverse%E8%A9%A6%E8%A1%8C%E5%A0%B1%E5%91%8A.html)

---

## まず読むもの

📄 **[docs/README.md](docs/README.md)** … **ドキュメント索引**（ここから入るのが早い）

- [docs/Omniverseとは.md](docs/Omniverseとは.md) … 導入検討用のまとめ（本体）
- [docs/01〜07](docs/README.md) … 議論の記録（論点ごと・連番）
- [docs/NVIDIAドライバ更新手順.md](docs/NVIDIAドライバ更新手順.md) … GPUを使えるようにする手順

---

## 結論だけ先に

| 問い | 答え |
|---|---|
| Omniverseとは？ | 3Dデータを**OpenUSD**という共通形式に集めて、GPUでリアルタイムに見る**基盤**。製品というよりライブラリ群 |
| CAEに使える？ | **可視化・デジタルツイン基盤として使える**。ただし**ソルバの置き換えではない** |
| 目玉機能は？ | CAEファイル（**OpenFOAM**/VTK/CGNS/EnSight等）を**変換せずUSDとして直接開ける** |
| 費用は？ | **2026年から無料**（開発・本番・再配布まで。サブスク不要）。サポートSLAが要る場合のみ有償 |
| ボスのPCで動く？ | GPU **Quadro RTX 4000**（RTX世代）なので要件は満たす。**VRAM 8GBが制約**になりうる |

---

## 実際に試したこと

環境: WSL2 + Python 3.12（GPUはWSLから見えないためCPU実行）

| # | サンプル | 内容 | 結果 |
|---|---|---|---|
| 01 | [samples/01_usd_basics.py](samples/01_usd_basics.py) | OpenUSDの最小例（階層・座標系・時刻サンプル） | ✅ 成功 |
| 02 | [samples/02_cae_heat_to_usd.py](samples/02_cae_heat_to_usd.py) | 平板の定常熱伝導を解き、温度場をUSDメッシュ+primvarに | ✅ 成功（解析解との誤差 0.13℃） |
| 03 | [samples/03_warp_heat_kernel.py](samples/03_warp_heat_kernel.py) | 同じ問題をNVIDIA Warpのカーネルで解く | ✅ 成功（NumPy版と一致、f32差0.012℃） |
| 04 | [samples/04_cae_plugin_vtk.py](samples/04_cae_plugin_vtk.py) | CAEプラグインでVTKを直接USDとして開く | ⚠️ **プラグイン認識まで成功／ロードはABI不一致で失敗** |
| 05 | [samples/05_openfoam_to_usd.py](samples/05_openfoam_to_usd.py) | **手持ちのOpenFOAM実ケースをUSDへ**（自前リーダー） | ✅ **成功**（下記） |

### 05: 実データ検証の結果（2026-09-26）

対象ケース: `F:\work\002_CAE\openfoam\20251017_OpenCAE2025\ana001_buoyantPimple_temp_001`
（buoyantPimpleFoam・昇温解析、🟢公開OK区分）

| 項目 | 値 |
|---|---|
| 点 | 426,341 |
| 面 | 1,075,527 |
| セル | 327,157 |
| 境界パッチ | 15（maintankInlet / topSlip / underWall / tempOutlet ほか） |
| 温度 T | 298.150 K → 304.820 K（昇温を正しく再現） |
| 出力USD | 18.3 MB（境界面のみ・5時刻） |
| 読み戻し検証 | ✅ 一致 |

![OpenFOAM実ケースのUSD変換検証](_work/05_openfoam_usd_check.png)

**わかったこと**: NVIDIA公式プラグインが使えなくても、**OpenFOAMのデータ構造は素直で、
自前パーサでUSDに載せられる**。つまり「自社データをOmniverseに持ち込めるか」の答えは **YES**。
公式プラグインが動けばもっと楽になる、という位置づけ。

### 04でわかった重要な注意点

1. **PyPIの `cae-openusd-plugins` は中身が空**（66バイトのプレースホルダ）。
   → 本物は [GitHub Releases](https://github.com/NVIDIA-Omniverse/cae-openusd-plugins/releases) のzip。
2. zipには **21プラグイン（OpenFOAM含む）** が入っており、登録までは通る。
3. しかし **pip版 `usd-core` とはABI非互換**（旧ABI・モノリシック vs 新ABI・分割ビルド）でロード不可。
4. **解決の糸口**: NVIDIA公式の `usd-exchange`（`--extra-index-url https://pypi.nvidia.com`）は
   **分割ライブラリ38本を同梱**しており、プラグインが求める形に近い。
   ただし現行の usd-exchange 3.0.0 は **USD 26.8**、プラグインは **USD 25.11/25.2** 用でバージョンがずれる。
   → **バージョンを揃えれば動く可能性が高い**。実運用は Omniverse Kit（kit-cae）上が本筋。

---

## フォルダ構成

```
Omniverse/
├── README.md                ← いまここ
├── docs/
│   └── Omniverseとは.md      ← 導入検討用のまとめ（メイン）
├── samples/
│   ├── 01_usd_basics.py
│   ├── 02_cae_heat_to_usd.py
│   ├── 03_warp_heat_kernel.py
│   └── 04_cae_plugin_vtk.py
├── _work/                   ← 出力物（USDファイル、DLしたプラグイン等）
├── .venv/                   ← usd-core 26.8 + warp + numpy
└── .venv-usd2511/           ← usd-core 25.11（CAEプラグイン検証用）
```

## 実行方法

```bash
cd /mnt/d/work/002_CAE/Omniverse

./.venv/bin/python samples/01_usd_basics.py
./.venv/bin/python samples/02_cae_heat_to_usd.py
./.venv/bin/python samples/03_warp_heat_kernel.py

# 04はプラグインのパス指定が要る
PLUG="_work/cae_plugins/cae_openusd_plugins@0.1.1+openusd.usd-0.25.11.py312.linux-x86_64"
PXR_PLUGINPATH_NAME="$PWD/$PLUG/plugin/usd" ./.venv-usd2511/bin/python samples/04_cae_plugin_vtk.py
```

生成されたUSDファイル（`_work/*.usda`）は、Omniverse・Blender・usdview などで開ける。

---

## 次にやるなら

1. **手持ちのOpenFOAMケースで試す** … `omniSciOpenFoamFileFormat` が実データを読めるか
2. **Windows側でkit-caeを動かす** … GPU（RTX 4000）を使った本来の姿を見る
3. **費用・ライセンスをNVIDIAに確認** … Kit SDKの商用条件、Enterprise価格
4. **VRAM 8GBで足りるか評価** … 実データ規模での制約確認

## 参考リンク

- [Omniverse 公式（日本語）](https://www.nvidia.com/ja-jp/omniverse/)
- [NVIDIA-Omniverse GitHub](https://github.com/NVIDIA-Omniverse)
- [cae-openusd-plugins](https://github.com/NVIDIA-Omniverse/cae-openusd-plugins)
- [kit-cae](https://github.com/NVIDIA-Omniverse/kit-cae)
- [NVIDIA Warp](https://github.com/NVIDIA/warp)

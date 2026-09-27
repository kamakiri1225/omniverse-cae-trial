# サンプルプログラム一覧

実行環境: `../.venv/bin/python`（usd-core + warp + numpy + matplotlib）

```bash
cd /mnt/d/work/002_CAE/Omniverse
./.venv/bin/python samples/<ファイル名>
```

---

## 学習用（USDの基本）

| # | ファイル | 内容 | 出力 | 解説 |
|---|---|---|---|---|
| 01 | [01_usd_basics.py](01_usd_basics.py) | OpenUSDの最小例。階層・単位系・時刻サンプル | `01_basics.usda` | [00](../docs/00_USDとは何か.md) |
| 02 | [02_cae_heat_to_usd.py](02_cae_heat_to_usd.py) | 平板の熱伝導を解いて温度場をUSD化（解析解と照合） | `02_heat_plate.usda` | — |
| 03 | [03_warp_heat_kernel.py](03_warp_heat_kernel.py) | 同じ問題をNVIDIA Warpのカーネルで | — | [08](../docs/08_GPUで何が速くなるのか.md) |

## 実データ変換（ここが本番）

| # | ファイル | 内容 | 使い方 |
|---|---|---|---|
| 05 | **[05_openfoam_to_usd.py](05_openfoam_to_usd.py)** | **OpenFOAM → USD**。polyMesh＋場を読み、境界面をメッシュ化 | `python 05_... <ケース> T [--region solid] [--max-time N]` |
| 09 | **[09_frontistr_to_usd.py](09_frontistr_to_usd.py)** | **FrontISTR → USD**。`.msh`＋`.res`を読み、外表面抽出＋変形形状 | `python 09_... <ケースフォルダ>` |

> 05は要素タイプ 341/351/361（四面体・三角柱・六面体）に対応。
> 09は `*.msh` を自動検出するのでファイル名固定でなくてよい。

## 統合・検証

| # | ファイル | 内容 | 位置づけ |
|---|---|---|---|
| 07 | [07_scene_compose.py](07_scene_compose.py) | 疑似CAD2台＋解析結果を1シーンに。**単位の地雷**の実例 | [07](../docs/07_実演_複数データを1シーンに並べる.md) |
| 10 | [10_openfoam_plus_frontistr.py](10_openfoam_plus_frontistr.py) | 流体＋構造の統合（**無関係な2データ＝作り物**） | ⚠️ 教訓用 |
| 11 | [11_cross_query.py](11_cross_query.py) | 「またぐ質問」のデモ（10の続き） | ⚠️ 教訓用 |
| 12 | **[12_coupled_cylinder.py](12_coupled_cylinder.py)** | **同一対象の本物のペア**で統合。位置指定ゼロ | ✅ **本物の実例** |

> ⚠️ 10・11 は「無関係な2データを手で並べた」ため答えに物理的意味がない。
> **12 が本物**（同じ中空円筒の熱→熱膨張・一方向連成）。この対比自体が教訓として価値がある。

## 応用

| # | ファイル | 内容 | 出力 |
|---|---|---|---|
| 08 | [08_warp_gpu_benchmark.py](08_warp_gpu_benchmark.py) | Warp CPU/GPU比較（最大109倍） | `08_bench.log` |
| 13 | **[13_auto_report.py](13_auto_report.py)** | **判定つきレポートの自動生成（0.65秒）** | `13_auto_report.png` |
| 14 | [14_paraview_render.py](14_paraview_render.py) | ParaView（pvbatch）で温度断面を画像化（比較用） | `14_pv_4_timeseries.png` |
| **15** | **[15_overlay_heat_on_structure.py](15_overlay_heat_on_structure.py)** | **重ねる：OpenFOAMの温度をFrontISTRの形に載せ「熱→変形」を1物体で（0〜600秒）** | `15_heat_deform_overlay.usda` / `.csv` / `.png` |
| **16** | **[16_cad_step_to_usd.py](16_cad_step_to_usd.py)** | **CAD（STEP）→ USD（FreeCADで三角形化）** | `16_cad_hollow_cylinder_heater.usda` |
|  | `_work/18_cad_and_result.usda` | 15＋16を1つのシーンに（Omniverseで ▶ 再生） | `18_omniverse_f*.png` |

> 13が**経営層向けデモの本体**。許容値はスクリプト冒頭の
> `T_LIMIT_K` / `STRESS_LIMIT_MPA` で変更できる。

## 調査の記録

| # | ファイル | 内容 | 結果 |
|---|---|---|---|
| 04 | [04_cae_plugin_vtk.py](04_cae_plugin_vtk.py) | NVIDIA公式CAEプラグインでVTKを直接開く試み | ⚠️ プラグイン認識は成功、ロードはABI不一致で失敗 |

> 欠番: 06（07に統合したため）

---

## 実行順の推奨

```
01 → 02 → 03        （USDとWarpの基本を掴む）
05, 09              （自分のデータを変換）
12                  （本物のペアで統合）
13                  （判定レポートを出す）
```

---

## 注意点（ハマりどころ）

| 症状 | 原因・対処 |
|---|---|
| 変換したのに中身が空っぽ | ケースが未計算。`ls <ケース>` して数字フォルダが `0` だけなら計算していない |
| 統合したら物が巨大/極小になる | **USDは単位を自動変換しない。** 明示的にスケールを掛ける（[07](../docs/07_実演_複数データを1シーンに並べる.md)） |
| Warpが `cpu` しか出ない | GPUドライバが古い（[NVIDIAドライバ更新手順](../docs/NVIDIAドライバ更新手順.md)） |
| 3D表示したい | 本サンプル群は検証用の2D投影のみ。3DはParaView/Blender/Omniverseで |

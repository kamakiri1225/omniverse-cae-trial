# 10. kit-cae のビルドと起動 ― WSLの限界が判明

実施日: 2026-09-26
結論: **ビルドと起動は成功。しかしWSLではGPU描画ができない。**

---

## やったこと

Omniverse本体（kit-cae）をWSL上でビルドし、起動を試みた。

```bash
cd /mnt/d/work/002_CAE/Omniverse/kit
git clone --depth 1 https://github.com/NVIDIA-Omniverse/kit-cae.git
cd kit-cae && chmod +x repo.sh
./repo.sh build -r
./repo.sh launch -n omni.cae.kit
```

---

## 結果

| 段階 | 結果 | 所要 |
|---|---|---|
| 依存取得（packman） | ✅ 成功 | 約12GB |
| C++コンパイル（CAEスキーマ） | ✅ 成功 | — |
| **ビルド全体** | ✅ **BUILD (RELEASE) SUCCEEDED** | **1,146秒（19分）** |
| 起動・拡張機能読み込み | ✅ 成功（全拡張が startup） | — |
| **app ready** | ✅ **到達** | 177秒（3分） |
| **ウィンドウ表示** | ❌ **出ない** | — |
| **GPU描画** | ❌ **失敗** | — |

### ビルドされたアプリ

| アプリ | 用途 |
|---|---|
| `omni.cae.kit` | 標準版（CAE可視化） |
| `omni.cae_streaming.kit` | ストリーミング版 |
| `omni.cae_vtk.kit` | レガシーVTK版 |

CAE専用スキーマもコンパイル済み（`omniCaeOpenFoam.so` `omniCaeCgns.so` `omniCaeEnSight.so` など全56個の共有ライブラリ）。

---

## 🔴 失敗の原因：WSLのGPU提供方式

### エラーメッセージ

```
[Error] [omni.rtx] No device could be created. Some known system issues:
[Error] [omni.gpu_foundation_factory.plugin] Failed to create any GPU devices,
        including an attempt with compatibility mode.
[Error] [omni.kit.renderer.plugin] GPU Foundation is not initialized!
[Warning] [rtx.neuraylib.plugin] It appears that the "nvidia" kernel module is not loaded.
[Warning] [rtx.neuraylib.plugin] There are no "nvidia" device nodes, e.g., /dev/nvidia0.
```

### 何が起きているか

| | 必要なもの | WSLにあるもの |
|---|---|---|
| Omniverse RTXレンダラー | `/dev/nvidia0`（Linuxネイティブドライバ） | ❌ 無い |
| WSLのGPU提供方式 | — | `/dev/dxg`（**DirectX経由の仮想化**） |

**CUDA計算は動くのに、RTX描画だけ動かない。** この2つは別経路のため。

| 機能 | WSLで動くか | 根拠 |
|---|---|---|
| CUDA計算（Warp） | ✅ 動く | 2048²格子で109倍を実測（[08](08_GPUで何が速くなるのか.md)） |
| RTXレンダリング | ❌ 動かない | 本項のエラー |

### ストリーミング版でも回避できない

`omni.cae_streaming.kit`（ブラウザ配信方式）も試したが、**同じエラー**。
配信方式を変えても**描画自体にGPUが必要**なため。

---

## 検討した回避策

| # | 方法 | 結果 |
|---|---|---|
| ① | ストリーミング版 | ❌ 同じエラー（実測） |
| ② | Docker + Web UI（公式提供あり） | ⚠️ 未検証。コンテナ内でも `/dev/nvidia0` が要るため同じ制約の可能性が高い |
| ③ | **Windowsネイティブビルド** | ◎ **有力**。ただし **Visual Studio 2022 が必要** |
| ④ | プリビルド配布を探す | ❌ GitHub Releasesにバイナリ配布なし（ソースのみ） |

### なぜWindowsなら動く見込みがあるか

- WindowsではGPUドライバが直接見える（仮想化を挟まない）
- NVIDIAが公式に対応環境として記載している
- GPU（Quadro RTX 4000）とドライバ（597.16）は既に条件を満たしている
- **WSLでビルドと起動が通った**＝依存関係の問題は無い。違いはGPUの見え方だけ

### なぜ Visual Studio 2022 が必要か

kit-cae は **C++のソースを含み、コンパイルが必須**。

```
wrapTokens.cpp / module.cpp / wrapStreamlinesAPI.cpp  ← C++ソース
Linking _omniCaeViz                                    ← リンク
```

| OS | 標準C++コンパイラ | 状況 |
|---|---|---|
| Linux/WSL | GCC / Clang | ✅ 標準で存在（だからWSLではビルドできた） |
| Windows | **MSVC**（Visual Studio同梱） | ❌ 標準では無い |

> ⚠️ **よくある誤解**: 「Visual Studioでコードを書くため」ではない。
> **付属のC++コンパイラとWindows SDK**が必要なだけで、IDEは一度も開かない。
>
> インストール時は「**C++によるデスクトップ開発**」ワークロードのみ選択すればよい（約8〜10GB）。
> 全部入れると30GB超えるので選択を絞ること。

---

## ディスク使用量（参考）

| 場所 | サイズ |
|---|---|
| `~/.cache/packman`（Cドライブ） | **12 GB** |
| `Omniverse/kit`（Dドライブ） | 225 MB |
| Cドライブ空き | 106 GB |

> Windowsでビルドする場合、**packmanキャッシュは再ダウンロードになる**（WSL版は流用不可）。
> VS 10GB + packman 12GB で **+20〜25GB** を見込むこと。

---

## 今日時点の到達点

```
✅ データをUSDにできる（OpenFOAM / FrontISTR 両方）
✅ 複数データを統合できる
✅ 判定を自動生成できる（0.65秒）
✅ GPU計算が使える（Warp 109倍）
✅ Omniverse本体のビルドが通る
✅ Omniverse本体が起動する（app ready）
❌ 3D描画だけができない ← WSLの制約。Windowsで解決見込み
```

**「実物そっくりの3D表示」は次回に持ち越し。** それ以外は全部動いている。

---

## 次にやるなら

1. **Visual Studio 2022 Community をインストール**（無料・C++ワークロードのみ）
2. Windows側でkit-caeをクローン＆ビルド（`repo.bat build -r`）
3. `repo.bat launch -n omni.cae.kit` で起動、3D表示を確認
4. 今日作ったUSD（中空円筒の熱＋構造）を読み込んで表示

→ 索引に戻る: [README.md](README.md)

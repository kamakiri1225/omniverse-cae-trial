# NVIDIA Omniverse とは何か（CAE視点の整理）

調査日: 2026-09-26 / 調査者: ごまたまAIちゃん
出典: [公式ページ](https://www.nvidia.com/ja-jp/omniverse/) / [GitHub NVIDIA-Omniverse](https://github.com/NVIDIA-Omniverse)

---

## 1. ひとことで言うと

> **「3Dのデータを1つの共通形式に集めて、GPUでリアルタイムに見て・動かして・シミュレーションするための基盤」**

製品というより**プラットフォーム／ライブラリ群**。「Omniverseを買う」というより「Omniverseの部品を自社ワークフローに組み込む」という使い方になる。

最近のNVIDIAの位置づけは **フィジカルAI（Physical AI）の開発基盤**。
実世界に出す前に、ロボットや工場をデジタル空間で訓練・検証する、という文脈が前面に出ている。

---

## 2. 中核にあるのは OpenUSD

Omniverseを理解する鍵はこれ。**OpenUSD（Universal Scene Description）** はPixar発の3Dシーン記述フォーマットで、Omniverseの「共通言語」。

| | 従来のCAEワークフロー | OpenUSDを使う場合 |
|---|---|---|
| データ | ソルバごとにバラバラ（.foam, .cgns, .vtu, .encas…） | どれもUSDのStageとして開ける |
| 受け渡し | 変換ツールで中間ファイルを作る | **変換せず、参照して遅延読み込み** |
| 複数データの合成 | 手作業でマージ | レイヤーとして重ねる（非破壊） |
| 時系列 | ファイル連番 | TimeCodeとして1ファイル内に持てる |

ポイントは **「変換しない」**。元ファイルはそのまま置いておき、USDが「見に行く」構造。
これにより、出所（provenance）と精度（fidelity）が保たれる。

---

## 3. 主な構成要素

| 要素 | 役割 | CAEとの関係 |
|---|---|---|
| **OpenUSD** | シーン記述の共通形式 | CAE結果の受け皿。メッシュ＋場の値を持てる |
| **Omniverse Kit** | アプリを組み立てるSDK | 自社ビューア／ツールを作る土台 |
| **RTX Renderer / IndeX** | 高品質・大規模レンダリング | ボリュームレンダリング、大規模データの可視化 |
| **PhysX / Newton Physics** | 剛体・接触・動力学 | 機構、組立、ロボット。※汎用CAEソルバの代替ではない |
| **NVIDIA Warp** | PythonでGPUカーネルを書く | 等値面・流線などポスト処理の高速化。自作ソルバも可 |
| **Isaac Sim** | ロボットシミュレーション | ロボット導入検討、合成データ生成 |
| **Nucleus** | データの共同管理サーバ | チームでのシーン共有 |

---

## 4. CAE向けの具体的な仕掛け（ここが本題）

NVIDIAはCAE専用のリポジトリを公開している。**すべてApache-2.0**。

### 4.1 cae-openusd-plugins
[github.com/NVIDIA-Omniverse/cae-openusd-plugins](https://github.com/NVIDIA-Omniverse/cae-openusd-plugins)

CAEファイルを**変換せずにUSDとして開く**プラグイン群。実際に v0.1.1 のパッケージを展開して、
以下のリーダーが含まれていることを確認した。

| リーダー | 対応形式 | 備考 |
|---|---|---|
| `omniSciOpenFoam` | **OpenFOAM** | 主に使っているソルバ |
| `omniSciVtk` | VTK (.vtu/.vtk等) | 既定で有効 |
| `omniSciCgns` | CGNS | 追加ライブラリ必要 |
| `omniSciEnSight` | EnSight Gold | Fluent等の出力 |
| `omniSciReservoir` | Eclipse（貯留層） | 石油・地質 |
| `omniSciFlash` | FLASH AMR | 天体・AMR |
| `omniSciTrimesh` | Trimesh対応形式 | STL等 |
| `omniSciPythonProxy` | **自作Pythonリーダ** | 独自形式を自分で繋げる |

> 💡 `omniSciPythonProxyFileFormat` があるのが大きい。**社内独自フォーマットでも、
> Pythonで読み出し関数を書けばUSD経由でOmniverseに載せられる**ということ。

### 4.2 kit-cae
[github.com/NVIDIA-Omniverse/kit-cae](https://github.com/NVIDIA-Omniverse/kit-cae)

上のプラグイン＋Warp＋RTX/IndeXを組み合わせた**CAEビューアの参照実装**。
等値面・流線・ボリュームレンダリングなどの可視化オペレータが、スキーマ指定で構成できる。

「Omniverseで大規模CAEデータをどう見せるか」の見本。自社ツールを作るならここから読むのが早い。

---

## 5. 何に効きそうか／効かなそうか（CAE屋としての評価）

### ✅ 効きそうなところ

1. **大規模データのインタラクティブ可視化**
   ParaViewが重くなる規模でも、RTX/IndeX＋Warpでぐりぐり動かせる可能性。
2. **複数ソルバの結果を1つの空間で重ねる**
   構造(FrontISTR)＋流体(OpenFOAM)＋機構 を同じシーンに置ける。
3. **デジタルツイン／説明用ビジュアル**
   写実的レンダリングが標準装備。客先説明・社内報告の見栄えは段違い。
4. **Pythonで完結する拡張性**
   Warpで自作アルゴリズム、PythonProxyで自社フォーマット対応。

### ⚠️ 期待してはいけないところ

1. **汎用CAEソルバではない。** OpenFOAMやFrontISTRの置き換えにはならない。
   PhysXは剛体・接触向けで、熱流体や構造の精密解析用ではない。
2. **GPUが要る。** RTX世代必須。VRAMがデータ規模を直接制限する。
3. **学習コストが高い。** OpenUSDの概念（Stage/Prim/Layer/Composition）を覚える必要がある。
4. **CAEプラグインはまだ若い。** v0.1.1（2026-08）でダウンロード数も数件。
   本番投入前に、自社データで読めるかの検証が必須。

---

## 5.5 「AIエージェント駆動開発」の文脈での価値（2026-09-26 追記）

> 社の方針が「AIエージェント駆動の開発に変え、圧倒的スピードで開発を進める」である場合、
> Omniverseの位置づけは「可視化ツール」ではなく **「AIが物理世界を触るための土台」** になる。

### なぜAIエージェントにOmniverseが要るのか

いま業務で使えるAI（ChatGPT / Claude など）は、**文字とコードしか扱えない**。
しかし製造業の仕事の本体は「形・流れ・熱・動き」という **3Dの物理**にある。

現状、社内データはAIから見て次の状態になっている。

| データ | 形式 | AIが扱えるか |
|---|---|---|
| CADモデル | CADソフトの独自形式 | ❌ ほぼ不可 |
| CAE結果 | OpenFOAM / FrontISTR の独自形式 | ❌ 変換が必要 |
| 図面 | PDF | ❌ 画像として読むのみ |
| 設備レイアウト | 2D図 | ❌ |

バラバラで機械可読でないため、AIに
**「この部品を5mm動かして、熱解析をやり直して、結果を見せて」**
と指示することができない。

OpenUSDで全データを1つのシーングラフに統合すると、
**AIが「シーン内のオブジェクト」として指定・変更・評価できる**ようになる。
これがAIエージェント駆動開発におけるOmniverseの本質的な価値。

### 具体的に効く4つの使い道

#### ① 設計の自動探索ループ
`AIが形状案を出す → 自動で解析 → 評価 → 次の案` を人間の待ち時間なしで回す。
社内テーマ「AIとCAE」に直結。Omniverseはこのループの**解析実行・評価・可視化**を担う。

#### ② AIサロゲートによる高速化（「圧倒的スピード」の正体）
CFDが1回40時間かかる状態では探索が成立しない。
学習済みモデル（サロゲート）で秒オーダーに短縮すれば、AIが数百案を試せる。
NVIDIAは用途別に **PhysicsNeMo（旧Modulus）** と **Warp** をOmniverseと一体で提供している。

> 速くなるのは「解析ソフトが速くなる」からではなく、**解析をAIで置き換えて回転数を上げる**から。

#### ③ 合成データ生成（Synthetic Data）
検査AI・ロボット学習に必要な「大量のラベル付き画像」をCADから自動生成できる。
実物撮影とラベル付けの工数がまるごと不要になる。

#### ④ 実機製作前の検証
工場設置前・ロボット稼働前にシミュレーションで試す。
失敗コストがゼロなので試行回数を増やせる＝結果的に速い。

### Aras Innovator（PLM）との役割分担

社内で並行検討しているArasとは**層が違う。両方必要**。

| | Aras Innovator（PLM） | Omniverse |
|---|---|---|
| 役割 | **データの管理** | **データの統合と実行** |
| 答える問い | 「これは誰の・いつの・どの版か」 | 「これを動かすとどうなるか」 |
| 例えると | 図書館の目録 | 実験室 |

AIエージェントには**両方**要る（どのデータを使うか＋そのデータで何ができるか）。

### 正直な注意点

- ❌ **導入すれば速くなる、ではない。** 道具が揃うだけ。「AIに何をさせたいか」を決めるのが先。
- ❌ **最大のボトルネックは道具ではない。** 「CADデータが整っていない」「解析条件が人によってバラバラ」
  といった手前の問題が残っていると、AIも動けない。
- ❌ **可視化だけが目的ならParaViewで十分。** 乗り換える理由はない（5章参照）。

### 社内で確認すべき質問

方針が「AIエージェント駆動」であるなら、次を確認すると議論が具体化する。

1. **AIエージェントに最終的に何をさせたいか**（設計案出し／解析自動化／検査／ロボット）
2. **そのために、いまどのデータが機械可読でないか**
3. **Omniverseは手段のどこに当たるか**（可視化か、AIの実行環境か）

ここが未定のままツールを導入すると「入れたが使われない」になりやすい。

---

## 6. ライセンス・費用（2026-09-26 重要な更新）

### 🔴 2026年5月、無料になった

調査の結果、**2026年にライセンス体系が大きく変わっていた**ことが判明した。

| 時期 | 本番利用（商用） |
|---|---|
| 以前 | NVIDIA AI Enterprise の**有償サブスクリプションが必要** |
| **2026年〜** | **開発・本番・再配布まで無料。サブスクリプション不要** |

| 対象 | ライセンス |
|---|---|
| OpenUSD / cae-openusd-plugins / kit-cae / Warp | **Apache-2.0（無償・商用可）** |
| **Omniverse Kit SDK 本体** | **無償。商用の本番利用・再配布も可** |
| サポート | 無償はコミュニティ（フォーラム・Discord）のみ |
| SLA付きサポートが必要な場合 | NVIDIA AI Enterprise を別途契約（**任意**） |

**どこから有料になるか（2026-09-26 確認）**

| 区分 | 費用 |
|---|---|
| Omniverse（Kit SDK・kit-cae・USD・Warp・CAD変換） | **0円**（2026年5月から本番利用・再配布も無料） |
| 保証つきサポート（SLA）が欲しいとき | NVIDIA AI Enterprise：**約4,500ドル／GPU／年**（買い切り約22,500ドル／GPU、クラウドは約1ドル／GPU時間）※参考価格 |
| 自社製品に組み込んで売る | 組込みライセンス（embedded）を相談 |
| **Omniverse以外で必ずかかるもの** | RTX GPU付きPC（またはクラウドGPU代）、データをそろえる人の手間、CATIA・Ansys等の**元のソフトのライセンス**（今までどおり） |

**ずっと無料か？** → **保証はない**。規約は NVIDIA が更新する（規約ページも 2026-09-21 に更新されている）。ただし、
- OpenUSD・kit-cae・Warp などは**オープンソース**なので、有料化されても手元の版は使い続けられる。
- 大事なデータは**USD（オープン規格）**で持つので、Omniverseから離れてもデータは残る。
- 導入時は、その時点の規約を保存しておくこと。

出典：[NVIDIA Omniverse Licensing](https://docs.omniverse.nvidia.com/usd/latest/common/NVIDIA_Omniverse_License_Agreement.html)、[StorageReview（2026-07-03）](https://www.storagereview.com/news/nvidia-quietly-makes-omniverse-free-for-production-use)

> 💡 **導入検討への意味**: 「費用がネックで入れられない」という理屈は成立しなくなった。
> 判断軸は **費用ではなく「使う目的があるか」** に移る。
> ただしサポートSLAが要件なら、その分だけ有償契約を検討する。

### 🔴 Omniverse Launcher は廃止された（2025年10月1日）

以前の「Launcherを入れて、そこからCreate/Viewを入れる」方式は**終了している**。
現在は **Kit App Template** を使い、必要な機能だけを組み込んだアプリを
**コマンドラインでビルドする**開発者寄りの方式に変わった。

> ⚠️ ネット上の解説記事はLauncher前提のものが多く残っている。
> **2025年10月より前の記事は手順が通用しない**ので注意。

### 確認すべきこと（NVIDIA／代理店へ）

無償化されたとはいえ、企業導入では次を確認しておくとよい。

1. 自社製品にOmniverseを組み込んで販売する場合の条件（embedded licensing）
2. サポートSLAが必要な範囲と、その場合の費用
3. Kit App Template 方式での推奨構成（オンプレ／クラウド）

## 7. 動作環境（担当者のPCでの確認結果）

| 項目 | 担当者のPC | 判定 |
|---|---|---|
| GPU | NVIDIA **Quadro RTX 4000**（Turing、RTX世代） | ✅ 要件は満たす |
| VRAM | 8GB | ⚠️ 最低限。大規模データはきつい可能性 |
| RAM | 125.7 GB | ✅ 十分 |
| OS | Windows + WSL2 | ✅ Omniverse本体はWindows側で動かす |
| WSLからのCUDA | **見えない**（ドライバ未設定） | ⚠️ GPU使うならWindows側で実行 |

---

## 7.5 実データ検証の結果（2026-09-26 追記）

手持ちのOpenFOAMケース（buoyantPimpleFoam 昇温解析、327,157セル）で検証した。

| 検証項目 | 結果 |
|---|---|
| NVIDIA公式プラグインで直接読めるか | ⚠️ **不可**（ABI不一致。Omniverse Kit環境が要る） |
| 自前パーサでUSDに載せられるか | ✅ **可能**。メッシュ・温度場・時系列すべて変換成功 |
| 温度の再現 | ✅ 298.150 K → 304.820 K（昇温を正しく再現） |

**結論**: 「自社のOpenFOAMデータをOmniverseに持ち込めるか」の答えは **YES**。
公式プラグインが使えれば変換すら不要になるが、使えなくても自前で橋渡しできる。
→ **データ形式は導入の障壁にならない**、と判断してよい。

詳細は [../README.md](../README.md) の「05: 実データ検証の結果」を参照。

---

## 8. 次にやるなら（推奨ステップ）

1. ~~**無償部分で評価**~~ ✅ 完了（`samples/01〜04`）
2. ~~**自社データで読めるか確認**~~ ✅ 完了（`samples/05`、USD変換成功）
3. **kit-cae を動かす**（Windows側、GPU必要）
   - `./repo.bat build -r` → `./repo.bat launch -n omni.cae.kit`
4. **費用・ライセンス確認**
   - NVIDIAに Kit SDK の商用条件と Enterprise 価格を問い合わせ
5. **判断**
   - 「可視化基盤として入れる」のか「デジタルツインまでやる」のかで規模が全く変わる

---

## 参考リンク

- [Omniverse 公式（日本語）](https://www.nvidia.com/ja-jp/omniverse/)
- [NVIDIA-Omniverse GitHub組織](https://github.com/NVIDIA-Omniverse)
- [cae-openusd-plugins](https://github.com/NVIDIA-Omniverse/cae-openusd-plugins) — CAEファイル用USDプラグイン
- [kit-cae](https://github.com/NVIDIA-Omniverse/kit-cae) — CAEビューア参照実装
- [NVIDIA Warp](https://github.com/NVIDIA/warp) — PythonでGPUカーネル
- [OpenUSD 公式](https://openusd.org/)

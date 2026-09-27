# 23. OpenUSD と USD Composer：ファイル形式とGUIを使い分ける

> 2026-09-27。きっかけ：「USD ComposerやOpenUSDがどういうものかわからない。使いやすいGUIのイメージがない」
>
> USDを手で書く方法ではなく、OpenFOAMの結果を変換して、GUIで開いて確認する流れを説明する。

---

## 先に結論

- **OpenUSD** は、3Dシーンを記録・組み立てるための技術・仕様・ライブラリ。単体のGUIアプリ名ではない。
- **USD Composer** は、OpenUSDを使ってシーンを開き、3D表示・配置・照明・レイヤー編集などを行うGUIアプリ。
- `.usda` の長い数値配列を人が手で編集する必要はない。OpenFOAMなどから変換プログラムで作り、USD ComposerやParaViewで見る運用にする。
- **解析結果の確認・数値可視化はParaView、CADや設備と重ねたシーンの組み立て・見せ方はUSD Composer**、という使い分けがわかりやすい。

```mermaid
flowchart LR
    A[OpenFOAMの計算結果] --> B[変換プログラム<br/>Pythonなど]
    B --> C[USDファイル<br/>形・属性・時刻]
    C --> D[USD Composer<br/>3DシーンをGUIで確認]
    C --> E[ParaView<br/>解析結果を詳しく可視化]
    B --> F[元の解析結果はそのまま保存]
```

OpenUSDの公式資料では、USDの画面上の構成要素として、シーン内のオブジェクト（Prim）、属性（Property）、組み立て後のシーン（Stage）、重ねるファイル（Layer）などが説明されている。[OpenUSD Quickstart Guide](https://openusd.org/files/USD_Quickstart_Guide.pdf)

---

## 1. 名前が似ているけれど、役割が違う

| 名前 | 何か | たとえると |
|---|---|---|
| **OpenUSD** | 3Dシーンを記述・合成するオープンな技術一式。ファイル形式、データモデル、APIやライブラリを含む | 画像形式や文書形式の仕様＋読み書きライブラリ |
| **USD** | OpenUSDで作られたシーンや、そのファイル形式を指す呼び方 | その形式で保存したファイル |
| **USD Composer** | NVIDIA Omniverse Kit上で動く、USDを開いて編集・表示するGUIアプリ | 3Dシーン用の編集・確認ソフト |
| **Omniverse Kit** | USD ComposerなどのOmniverseアプリを作る土台 | GUIアプリを組み立てる開発基盤 |

USD Composerは、シーンを組み立て、照明を調整し、シミュレーションやレンダリングを行うアプリとして案内されている。ただし、**OpenFOAMの代わりに熱流体解析を解くソフトではない**。今回は、解析済みの結果を読み込んで3Dシーンとして見る側だよ。[USD Composer概要](https://docs.omniverse.nvidia.com/composer/latest/)

### 「OmniverseのGUI」と「USD Composer」も同じではない

`kit-cae` のようなKit製アプリもUSDを扱えるけれど、USD Composerとは別のアプリ。画面やボタンの構成は、入っている拡張機能やアプリの設定によって変わる。**USDを扱う共通基盤があるから、すべてのOmniverseアプリの画面が同じになるわけではない**。

---

## 2. GUIを開くと、だいたい何が見える？

次は画面の役割を示す模式図。実際のUSD Composerのスクリーンショットではなく、初めて使うときに見る場所を簡略化している。

```text
┌──────────────────┬────────────────────────────────┐
│ Stage             │ Viewport                       │
│ シーンの目次       │ 3Dモデルを見て、回転・拡大する │
│                   │                                │
│ World             │        温度色のついた           │
│  └ OpenFOAM       │        中空円筒メッシュ         │
│      ├ solid...   │                                │
│      └ heater...  │                                │
├──────────────────┼────────────────────────────────┤
│ Layers            │ Property                       │
│ 元データ・変更層   │ 選択した物体の属性や設定       │
├───────────────────┴────────────────────────────────┤
│ Timeline / Sequencer：時刻を動かして表示を確認      │
└────────────────────────────────────────────────────┘
```

| 画面の場所 | 何を見るところ？ | 今回の例なら |
|---|---|---|
| **Stage** | シーンの階層。オブジェクトをツリーで選ぶ | `/World/OpenFOAM/solid_to_fluid` などのMeshを選択 |
| **Viewport** | 3D表示。視点を変えたり、シーン全体を見たりする | 温度を色で表した中空円筒を見る |
| **Property** | 選択したオブジェクトの属性・設定を確認 | Meshや属性の情報を見る |
| **Layer** | 元データと追加・変更レイヤーを管理 | 元の解析USDを保ったまま、配置・注記などを別レイヤーへ保存 |
| **Timeline / Sequencer** | 時刻・アニメーションを再生、移動する | USDに保存された時刻サンプル間を確認 |

USD Composerでは、WindowメニューからStage、Property、Layer、Viewportなどのパネルを表示できる。パネルはドッキングして自分の見やすい配置にできる。[USD Composerの画面とパネル](https://docs.omniverse.nvidia.com/composer/latest/interface.html) [Windowメニュー](https://docs.omniverse.nvidia.com/composer/latest/menu_window.html)

---

## 3. 今回の `solid_T.usda` は、何が書かれている？

今回確認したファイルは、指定された `id_T.usda` ではなく、内容が一致すると思われる次のファイルだった。

[`_work/05_102_0_openfoam_hollow_cylinder_heat_transfer_solid_T.usda`](../_work/05_102_0_openfoam_hollow_cylinder_heat_transfer_solid_T.usda)

ファイルは約2.6 MB。人が読むための文章というより、メッシュと各面の数値を保存するデータファイルだよ。中には主に次のものが入っている。

| USD上の項目 | このファイルでの役割 |
|---|---|
| `World`、`OpenFOAM` | シーン内の親子関係（階層） |
| `Mesh` | OpenFOAM結果を表示するメッシュ |
| `points`、`faceVertexCounts`、`faceVertexIndices` | 頂点座標、面を作る頂点数、頂点の接続関係 |
| `primvars:T` | メッシュに対応づけた温度の数値 |
| `primvars:displayColor` | 画面に表示する色。温度を色に変換した値 |
| `timeSamples` | 時刻ごとに変化する値 |

`Mesh`、`primvars`、`timeSamples` はUSDの構造や仕組みに沿った記述。一方、**属性名`T`が温度で、単位がKであることは、名前や値、変換側の約束から判断する必要がある**。USDファイルだけを渡せば、あらゆるアプリが意味や単位まで同じように理解する、というわけではない。

### このファイルを開いたときに期待できること／できないこと

- `displayColor` が入っているので、対応したUSDビューアでは、色のついたメッシュとして表示できる。
- `T` は温度の数値属性として格納されている。ただし、Composerがそれを自動で「温度のカラーマップ」に割り当てるとは限らない。
- 色の凡例、℃/K表示、プローブ、断面、任意のカラースケール変更が自動で揃うわけではない。そうした解析可視化は、ParaViewが得意。
- このUSDではヘッダー上の時間範囲は0〜3で、時刻サンプルも0〜3。**これだけでは実時間の秒数だとは分からない**。秒との対応を確実に伝えたい場合、変換プログラムとファイル側に時間単位・対応関係を明示する。

---

## 4. 手で書かずに使う、基本のGUI手順

USD Composerがインストールされ、起動できる場合の最初の確認手順。

1. Windowsで **USD Composer** を起動する。
2. **File → Open** を選び、対象の `.usda` / `.usd` ファイルを開く。
3. **Stage** で `World` → `OpenFOAM` を展開し、表示したい `Mesh` を選ぶ。
4. **Viewport** で形と色を見る。モデルが見つけにくい場合は、Stageで対象のMeshを選び、画面のフレーム／フォーカス操作を使う。
5. **Property** で、そのMeshに付いている属性を確認する。
6. 時系列データがある場合は、**Timeline** を表示して時刻を動かす。実時間の単位・対応は変換元の設定も確認する。
7. カメラ、照明、注記、配置などを調整する場合は、元ファイルへ上書きせず、別名保存または新しい編集レイヤーを使う。

USD ComposerのFileメニューには、USDファイルを開く操作や、新しい編集レイヤーを加えて開く操作がある。[Fileメニュー](https://docs.omniverse.nvidia.com/composer/latest/menu_file.html)

### 元の解析結果を壊さないコツ

元のUSDを解析結果の受け渡し用として扱い、画面づくりの変更は別レイヤーまたは別ファイルに保存する。USDのLayerは重ね合わせ方式なので、変更分だけを上のレイヤーに持たせられる。ただし、Composerのレイヤー操作を間違えて元レイヤーを編集対象にすると、元ファイルへ変更が保存されることがある。**作業前に現在の編集対象レイヤーを確認する**。[USDのLayers拡張機能](https://docs.omniverse.nvidia.com/extensions/latest/ext_core/ext_layers.html)

---

## 5. どのGUIが使いやすい？

| やりたいこと | おすすめ | 理由 |
|---|---|---|
| OpenFOAMの温度・圧力、断面、凡例、プローブ、時刻ごとの解析結果を調べる | **ParaView** | CAEの数値可視化に向く。OpenFOAMの結果を直接読み込む既存手順を使える |
| USDファイルを軽く開いて、階層や属性を確認する | **usdview** | OpenUSDに付属する確認用ビューア。USDの構造を調べる用途向け。使える機能はComposerより少ない |
| CAD、解析結果、設備、注記、カメラ、照明などを1つのシーンにまとめて見せる | **USD Composer** | USDをGUIで組み立て、表示・編集するアプリ。USDのLayerやStageを扱える |
| 同じ変換を何ケースも繰り返す／数値と色の意味を揃える | **Python変換プログラム＋USD API** | 手作業ではなく、再現可能な手順でファイルを生成できる |

**最初からComposerで解析業務を全部置き換える必要はない**。まずParaViewで解析値を確認し、USD化したものをComposerでCADや設備と一緒に見せる、という順番が現実的。

---

## 6. ボスのケースでのおすすめ運用

1. OpenFOAMケースと計算結果を解析の正本として保管する。
2. Python変換プログラムで、メッシュ・温度・単位・時刻をUSDに出力する。大量の配列を手書きしない。
3. USD Composerを使うときは、まず今回の `.usda` を開いて、Stage・Viewport・Propertyの関係に慣れる。
4. ParaViewで作るような凡例や断面を必要とする解析確認は、引き続きParaViewを使う。
5. CADとの重ね合わせ、別条件との並列表示、カメラや照明の設定、説明用シーンの保存にUSD Composerを使う。
6. 時刻の秒数、温度の単位、色の範囲、メッシュとの対応を変換時に記録する。見る人が推測しなくてよいデータにする。

### まず覚える操作は4つだけ

> **開く → Stageで選ぶ → Viewportで見る → 別レイヤー／別名で保存する**

最初からUSDの全仕様やPython APIを覚えなくて大丈夫。使っていて「温度の色範囲を変えたい」「凡例を自動で出したい」などが出た段階で、変換プログラムや追加ツールを検討する。

---

## 参考リンク

- [OpenUSD公式サイト](https://openusd.org/release/)
- [Pixar/OpenUSD Quickstart Guide（用語・usdviewの画面例）](https://openusd.org/files/USD_Quickstart_Guide.pdf)
- [NVIDIA USD Composer概要](https://docs.omniverse.nvidia.com/composer/latest/)
- [USD Composer画面構成](https://docs.omniverse.nvidia.com/composer/latest/interface.html)
- [USD ComposerのFileメニュー](https://docs.omniverse.nvidia.com/composer/latest/menu_file.html)
- [USD ComposerのWindowメニュー](https://docs.omniverse.nvidia.com/composer/latest/menu_window.html)
- [Omniverse Layers拡張機能](https://docs.omniverse.nvidia.com/extensions/latest/ext_core/ext_layers.html)

---

→ 前提：[00. USDとは何か](00_USDとは何か.md) ／ 実演：[17. Omniverseの道具を使ってみた](17_Omniverseの道具を使ってみた.md)

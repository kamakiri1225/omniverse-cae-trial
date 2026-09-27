# 16. Omniverse に入っている道具と、もっとできること

> 2026-09-26 調査（途中経過）。今回使ったのは「集める・見せる」の一部だけ。Omniverse 全体で何ができるかを整理した。

![Omniverseに入っている道具](img/19_Omniverseに入っている道具.png)

---

## 1. 入っている道具（2026年）

| 分類 | 道具 | 何をするか | 今回 |
|---|---|---|---|
| 集める | OpenUSD | 共通の3D形式。CAD・解析・設備・センサ値を同じ座標・同じ時間で1つの世界に | ● 使った |
| | CAD 変換 | CATIA V5・3DEXPERIENCE（.3dxml）・SOLIDWORKS・NX・Creo・STEP → USD | ○（今回は FreeCAD で変換） |
| | kit-cae | CAE 結果（CGNS・EnSight・VTK・OpenFOAM 等）の読込・表示 | ● 使った |
| | Kit SDK | Omniverse アプリの土台 | ● 使った |
| 見せる | RTX 描画 | リアルタイムの高品質表示 | ● 使った |
| | Kit App Streaming | ブラウザへ配信（重い3DもサーバーのGPUで描く） | ○ |
| | XR | Apple Vision Pro などへ配信 | ○ |
| 動かす | PhysX | 剛体・柔体などの物理 | ○ |
| | Warp | Python で GPU 計算を書く | ● 使った（109倍の実験） |
| | Isaac Sim / Isaac Lab | ロボットの検証・学習（オープンソース） | ○ |
| | Sensor RTX | カメラ・LiDAR などのセンサを再現 | ○ |
| 予測する・学ぶ | PhysicsNeMo | 解析結果から AI 代理モデルを作る（オープンソース） | ○ |
| | CAE Blueprint | 解析を AI で即時予測し、Omniverse で表示する参照実装 | ○ |
| | Replicator / Cosmos | AI 学習用の画像・動画を仮想で生成 | ○ |
| 現実を取り込む | NuRec | 写真・スキャンから3Dを再構成（3D ガウシアン・スプラッティング） | ○ |
| 大きくする | Mega Blueprint | 工場・ロボット群・搬送車の検証 | ○ |
| | DSX Blueprint | AI データセンターの設計 | ○ |

---

## 2. 設計・解析・製造で、もっとできること

| できること | 使う道具 | 会社での使い方の例 | 他社・NVIDIA の実例 |
|---|---|---|---|
| **形を変えたら、数秒で解析結果が出る** | PhysicsNeMo ＋ CAE Blueprint | 過去の解析結果を AI に学習させ、会議中に寸法や条件を変えながら温度・流れを確認 | Luminary Cloud の仮想風洞（車の空力をリアルタイム予測）、Ansys Fluent が採用 |
| **実験値・センサ値を解析と同じ画面で比べる** | OpenUSD ＋ kit-cae | 熱電対の測定点を同じ座標に置き、解析とのずれを時間つきで見る。データ同化にもつながる | NVIDIA は CAD・シミュレーション・実測を1つの世界にまとめることを掲げる（GTC 2026） |
| **今ある工場・設備を写真から3Dに** | NuRec | 既存ラインを撮影して3D化し、新設備や解析結果を置いて確かめる | Isaac Sim・CARLA に組込み済み |
| **ロボット・搬送の動きを作る前に試す** | Isaac Sim、Mega | ロボットセル・AGV の配置・動作・渋滞を仮想で確認、教示も先に | KION・GXO の倉庫、Foxconn 新工場、トヨタ、FANUC |
| **外観検査 AI の学習画像を仮想で作る** | Replicator、Cosmos | 不良品の写真が集まらない検査でも、CAD に傷を付けた画像で学習 | Siemens：検査 AI の立ち上げ約5倍速（数か月→数日） |
| **どこからでも同じ3Dを見る** | Streaming、XR | 客先・現場とブラウザで同じ3D画面を見る | Apple Vision Pro への配信 |

---

## 3. 必要な環境（正直な注記）

- 「解析を数秒で予測」の公式デモ（流体、digital-twins-for-fluid-simulation）は、
  - 軽量版：GPU メモリ **16GB 以上**（RTX 5080 など）
  - AI を動かす版：**40GB×2 または 80GB 級**、メモリ 128GB
  → **今回の PC（Quadro RTX 4000、8GB）では動かない**。
- AI 代理モデルを自社の解析で作るには、**過去の解析結果（数十〜数百ケース）**が要る。今回のように USD で結果がそろっていると、学習データとして集めやすい。
- ロボット・工場系（Isaac Sim、Mega）も高めの GPU が要る。

---

## 4. 出典

- [NVIDIA GTC 2026：Virtual Worlds Powering the Physical AI Era](https://blogs.nvidia.com/blog/gtc-2026-virtual-worlds-physical-ai/)
- [NVIDIA：New Omniverse Libraries, Cosmos Physical AI Models（NuRec 等）](https://nvidianews.nvidia.com/news/nvidia-opens-portals-to-world-of-robotics-with-new-omniverse-libraries-cosmos-physical-ai-models-and-ai-computing-infrastructure)
- [NVIDIA：Omniverse Real-Time Physics Digital Twins（CAE Blueprint）](https://nvidianews.nvidia.com/news/nvidia-announces-omniverse-real-time-physics-digital-twins-with-industry-software-leaders)
- [GitHub：digital-twins-for-fluid-simulation（必要環境）](https://github.com/NVIDIA-Omniverse-blueprints/digital-twins-for-fluid-simulation)
- [GitHub：PhysicsNeMo](https://github.com/NVIDIA/physicsnemo)
- [NVIDIA：Mega Omniverse Blueprint の産業採用](https://blogs.nvidia.com/blog/mega-omniverse-blueprint-industrial-digital-twins/)
- [NVIDIA：Siemens × Omniverse Replicator（検査AI 5倍速）](https://blogs.nvidia.com/blog/siemens-omniverse-replicator-aws-synthetic-data-generation/)
- [NVIDIA：Omniverse × Apple Vision Pro](https://blogs.nvidia.com/blog/omniverse-apple-vision-pro/)
- [Omniverse Kit App Streaming](https://docs.omniverse.nvidia.com/kit/docs/kit-app-template/latest/docs/streaming.html)

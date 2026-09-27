# 22. 手順書：AI なしで「条件違いの解析 → AI 代理モデル → 答え合わせ」を再現する

> 2026-09-27。AI（Claude Code など）が無い別の PC でも、同じことを人が手で再現できるようにまとめた手順書。
> コマンドはそのままコピーして貼り付ければ動くように書いた。`$` の行を順に実行する。

---

## 0. 全体の流れ

```
① 環境を用意する（OpenFOAM・FrontISTR・FreeCAD・Python）
② 条件を変えた解析を回す（OpenFOAM → FrontISTR）… 学習データを作る
③ 学習データを1つのファイルにまとめる
④ AI を学習させ、学習していない条件で答え合わせする
⑤ 結果を図・Omniverse・HTML 資料にする
```

| 段階 | 時間の目安（Quadro RTX 4000・48コアの場合） |
|---|---|
| ② OpenFOAM 1条件 | 約1時間20分（直径×2.0 は約2倍）。複数条件は並列に回せる |
| ② FrontISTR 1条件（121時刻） | 約3〜15分（並列数による） |
| ③ まとめる | 約40秒 |
| ④ 学習 | 全結合NN 約1分、pix2pix 約6分、Transolver 約30分 |

---

## 1. フォルダとプログラムの場所

| 場所 | 中身 |
|---|---|
| `D:\work\002_CAE\openfoam\20260505_datadoka\sample\102_0_openfoam_hollow_cylinder_heat_transfer` | **元の解析（温度）**。OpenFOAM の中空円筒の熱伝導ケース（ヒーター 15 W、0〜300秒 ON）。形は `config/geometry.yaml`、ヒーターの熱量は `system/solid/changeDictionaryDict` と `0/solid/T` |
| `D:\work\002_CAE\openfoam\20260505_datadoka\sample\102_1_frontistr_hollow_cylinder_thermal_expansion` | **元の解析（変形）**。OpenFOAM の温度を5秒ごとに FrontISTR に渡して熱膨張を計算する仕組み（`python/run_timehistory.py`） |
| `D:\work\002_CAE\Omniverse\samples` | **今回作ったプログラム**（下の表） |
| `D:\work\002_CAE\Omniverse\_work` | 結果（まとめたデータ・学習結果・予測・Omniverse 用 USD） |
| `D:\work\002_CAE\Omniverse\docs` | 資料（HTML・連番の md・図） |
| WSL の `~/omni_cond`（`\\wsl$\Ubuntu\home\<ユーザー>\omni_cond`） | **条件を変えた解析の計算結果**（約20GB）。WSL の中で計算すると速いのでここに置いた |

### 今回作ったプログラム（`samples/`）

| ファイル | 何をするか | 入力 | 出力 |
|---|---|---|---|
| `21a_run_condition_sweep.sh` | ヒーターの**熱量**を変えて OpenFOAM を並列実行 | 元のケース、熱量（W）の一覧 | `~/omni_cond/Q<熱量>/` |
| `21b_run_frontistr_sweep.sh` | その温度で FrontISTR を実行 | `~/omni_cond/Q*` | `~/omni_cond/fr_Q<熱量>/case/t_<時刻>/` |
| `21c_train_condition_surrogate.py` | 試験1：熱量を変えた学習と答え合わせ（全結合NN） | 上の結果 | `_work/21_condition_surrogate_summary.json`、図31 |
| `22a_run_duration_sweep.sh` | ヒーターの **ON 時間**を変えて OpenFOAM を並列実行 | 元のケース、ON 時間（秒）の一覧 | `~/omni_cond/D<秒>/` |
| `22b_run_frontistr_duration.sh` | その温度で FrontISTR を実行 | `~/omni_cond/D*` | `~/omni_cond/fr_D<秒>/case/` |
| `22c_train_duration_surrogate.py` | 試験2：ON 時間を変えた学習と答え合わせ（全結合NN） | 上の結果 | `_work/22_duration_surrogate_summary.json`、図33 |
| `23a_make_dataset.py` | 試験2 のデータを1つのファイルにまとめる | `~/omni_cond/fr_D*` など | `_work/23_dataset.npz` |
| `23b_compare_models.py` | 試験2 で **全結合NN・pix2pix・Transolver** を比較 | `_work/23_dataset.npz` | `_work/23_compare_summary.json` |
| `24a_run_shape_sweep.sh` | **直径と熱量**を変えて CAD → メッシュ → OpenFOAM を並列実行 | 元のケース、「倍率:熱量」の一覧 | `~/omni_cond/S<倍率>_Q<熱量>/` |
| `24b_run_frontistr_shape.py` | 直径を変えた形で FrontISTR を実行 | `~/omni_cond/S*`、倍率 | `~/omni_cond/fr_S*/case/` |
| `24c_train_shape_compare.py` | 試験3：形も変えた学習と答え合わせ（3手法比較） | 上の結果 | `_work/24_shape_summary.json` |
| `24d_plot_shape_results.py` | 試験3の時間変化の図（正解と3手法） | 上の JSON | 図 `38_…A/B/C.png` |
| `24e_restart_parallel.sh` | 1コアで遅い OpenFOAM を途中から並列計算に切り替える | ケース名:コア数 | 同じケースの続き |
| `09_frontistr_to_usd.py` | FrontISTR の結果ファイル（.msh・.res）を読む関数（上のプログラムが中で使う） | ― | ― |
| `19b_surrogate_to_usd.py`・`21d_condition_to_usd.py` | AI の予測と計算を Omniverse 用の USD に並べる | 予測結果 | `_work/*.usda` |

---

## 2. 何を入力にして何を学習させたか

### 共通
- **学習データの1組** ＝ 「条件（と時刻）」→「全 5,040 節点の 温度・変位 x・y・z・応力（ミーゼス）」＝ 25,200 個の数。
- 条件ごとに 0〜600秒を5秒おき（121時刻）で計算してあるので、1条件で121組。
- **学習に使う条件**と**答え合わせに使う条件**を分ける。答え合わせの条件は学習では一切見せない。
- ものさしとして、AI を使わない「**隣の条件を直線でつなぐ**」予測とも比べる。

### 試験ごとの入力

| 試験 | 変えた条件 | 学習 | 答え合わせ | AI への入力 |
|---|---|---|---|---|
| 1 | ヒーターの熱量 5〜30 W | 5・10・20・25 W | 15 W（中）、30 W（外） | 熱量、ON の経過時間、OFF 後の経過時間 |
| 2 | ヒーターの ON 時間 150〜500 秒 | 150・250・300・350・450 秒 | 200 秒（中）、500 秒（外） | ON 時間、時刻（＋比較では部品の形とヒーターの位置） |
| 3 | 直径 ×1.0〜×2.0 と熱量 | ×1.0・×1.25・×1.5 × 10・20 W | ×1.25・15 W、×2.0・15 W、×2.0・25 W | 熱量、ON・OFF の経過時間、節点の座標、ヒーターの位置（全結合NN は座標の代わりに直径の倍率） |

### 手法ごとのデータの形（試験2・3の比較）

| 手法 | 入力の形 | 出力の形 |
|---|---|---|
| 全結合NN | 数の列（条件だけ） | 25,200 個の数の列 |
| pix2pix | 画像：円筒を「円周48 × 高さ24」に開き、条件（全画素に同じ値）＋ヒーターの位置＋座標を色（チャンネル）として重ねる | 画像：半径5層 × 5項目 ＝ 25 色 |
| Transolver | 点の集まり：5,040 点それぞれに（座標、条件、ヒーターかどうか） | 各点の5項目 |

---

## 3. 手順

### 3-1. 環境を用意する（1回だけ）

WSL2（Ubuntu）を使う。GPU は NVIDIA（ドライバを新しくしておく。手順は `docs/NVIDIAドライバ更新手順.md`）。

```bash
# OpenFOAM v2406（ESI 版）
$ curl https://dl.openfoam.com/add-debian-repo.sh | sudo bash
$ sudo apt install openfoam2406-default
$ source /usr/lib/openfoam/openfoam2406/etc/bashrc        # 毎回、OpenFOAM を使う前に実行
$ chtMultiRegionFoam -help | head -3                     # 表示されれば OK

# FrontISTR：このPCでは ~/local/frontistr/bin/fistr1 にビルド済み
$ ls ~/local/frontistr/bin/fistr1                          # 別の場所なら、環境変数 FISTR1 にパスを入れる
$ export FISTR1=/path/to/fistr1

# FreeCAD（形を変えるとき CAD を作り直す）：AppImage を展開して使う
$ ls ~/apps/FreeCAD-1.1.1/usr/bin/freecadcmd               # 別の場所なら、環境変数 FREECADCMD に入れる

# Python（AI 用）
$ cd /mnt/d/work/002_CAE/Omniverse
$ python3 -m venv .venv-ai
$ ./.venv-ai/bin/pip install --retries 30 --resume-retries 20 torch --index-url https://download.pytorch.org/whl/cu128
$ ./.venv-ai/bin/pip install nvidia-physicsnemo matplotlib usd-core pyyaml
$ ./.venv-ai/bin/pip install --no-deps --force-reinstall torchvision --index-url https://download.pytorch.org/whl/cu128
$ ./.venv-ai/bin/python -c "import torch, physicsnemo; print(torch.cuda.is_available(), physicsnemo.__version__)"
#   → True 2.2.2 のように出れば OK
```

**つまずき**
- PyTorch のダウンロード（約3GB）が途中で止まる → `--retries` `--resume-retries` を付けて入れ直す。
- `operator torchvision::nms does not exist` → torchvision を上の最後の行のとおり入れ替える。
- Transolver で `transformer_engine` が無いと言われる → モデルを作るときに `use_te=False` を指定する（プログラムでは指定済み）。

### 3-2. 条件を変えた解析を回す（試験2：ON 時間の例）

```bash
$ cd /mnt/d/work/002_CAE/Omniverse/samples
# ① OpenFOAM を6条件並列で起動（バックグラウンドで約1.5時間）
$ bash 22a_run_duration_sweep.sh 150 200 250 350 450 500
# 進み具合の確認（600 になれば終わり）
$ for D in 150 200 250 350 450 500; do grep "^Time = " ~/omni_cond/D$D/log.chtMultiRegionFoam | tail -1; done
# 全部終わったか（6 と出れば全部終わり）
$ for D in 150 200 250 350 450 500; do tail -5 ~/omni_cond/D$D/log.chtMultiRegionFoam | grep -c "^End"; done | paste -sd+ | bc

# ② FrontISTR（全部終わってから。約15分）
$ bash 22b_run_frontistr_duration.sh 150 200 250 350 450 500
$ ls ~/omni_cond/fr_D200/case | wc -l          # 121 あれば OK
```

**中で何をしているか（22a）**：元のケースの `constant`・`system`・`0` をコピーし、`0/solid/T` のヒーターの表
`(299.999 15) (300 0)` を `(D-0.001 15) (D 0)` に書き換えて `chtMultiRegionFoam` を実行。

**試験1（熱量）**の場合は `21a_run_condition_sweep.sh 5 10 20 25 30` → `21b_run_frontistr_sweep.sh 5 10 20 25 30`。

**試験3（形）**の場合：

```bash
$ bash 24a_run_shape_sweep.sh 1.25:10 1.25:20 1.5:10 1.5:20 1.25:15 2.0:15 2.0:25
#   「直径の倍率:熱量」。中で config/geometry.yaml の外径・内径を倍にし、Allrun.pre（FreeCAD → メッシュ）→ chtMultiRegionFoam
# 全部終わったら、1ケースずつ FrontISTR（並列に起動してよい）
$ ../.venv-ai/bin/python 24b_run_frontistr_shape.py ~/omni_cond/S20_Q15 ~/omni_cond/fr_S20_Q15/case 2.0
#   （S125_Q10 1.25、S125_Q20 1.25、S15_Q10 1.5、S15_Q20 1.5、S125_Q15 1.25、S20_Q25 2.0 も同様）
```

**大きな形（直径 ×2.0）は1コアだと遅い**（約13時間）。途中から並列計算に切り替えられる：

```bash
# 「ケース名:コア数」。途中の時刻から並列で続け、終わったら結果を1つにまとめ直す（reconstructPar）
$ bash 24e_restart_parallel.sh S20_Q15:6 S20_Q25:6 S125_Q10:2 S125_Q15:2 S125_Q20:2 S15_Q10:2 S15_Q20:2
```

- コア数の合計は **物理コア数（このPCは24）以内**にする。48（ハイパースレッド込み）まで使うと、かえって遅くなった。
- 1コアあたりのセル数が少なすぎる（数千）と、分けても速くならない。直径 ×2.0（約7.5万セル）は6分割で約6倍速くなった。
- 分割の設定ファイル `decomposeParDict` は、`system/` だけでなく `system/fluid/` と `system/solid/` にも必要。
- 前の分割の残り（`processor*` フォルダ）があると「Size … is not equal to the expected length」のエラーになる → 消してから分割する（スクリプトで対応済み）。
- プロセスを止めるときは `pkill -x chtMultiRegionF` と `pkill -x mpirun`（名前の完全一致で止める）。
- `mpirun` には `--bind-to none` を付ける。付けないと、別々に起動した並列計算が同じコアに重なって遅くなる（スクリプトで対応済み）。
- 途中で止めた計算は、最後の時刻フォルダが**書きかけ**のことがある（`solid/` に `T` だけあって `p` が無い、`fluid/` しか無い など）。そのまま続けると「cannot find file …/solid/p」のエラーになる。スクリプトは最後の時刻に `solid/T`・`solid/p`・`fluid/U` がそろっているか確かめ、欠けていればその時刻を消して1つ前から続ける。1つ前も欠けていれば、同じ手順で手で消してから再実行する：
  ```bash
  $ ls ~/omni_cond/S20_Q25/40/solid      # T と p の両方があるか確認
  $ rm -rf ~/omni_cond/S20_Q25/40        # 欠けていたらその時刻だけ消す（消す前に中身を確認）
  $ bash 24e_restart_parallel.sh S20_Q25:6
  ```
- 並列計算が終わると `log.par` が `log.chtMultiRegionFoam` に写され、末尾に `End` が出る。失敗したときは写さないので、`log.par` の最後を見て原因を確認する。

### 3-3. AI を学習させて答え合わせ

```bash
$ cd /mnt/d/work/002_CAE/Omniverse/samples
# 試験2：全結合NN（約1分）
$ ../.venv-ai/bin/python 22c_train_duration_surrogate.py
# 試験2：3手法の比較（データをまとめてから。合計 約40分）
$ ../.venv-ai/bin/python 23a_make_dataset.py
$ ../.venv-ai/bin/python 23b_compare_models.py mlp pix2pix transolver
#   試しに短く動かすとき：EP_SCALE=0.01 ../.venv-ai/bin/python 23b_compare_models.py
# 試験3：形も変えた3手法の比較
$ ../.venv-ai/bin/python 24c_train_shape_compare.py
```

画面に、手法ごとの学習時間・GPU メモリ・誤差（%）が表示される。数値は `_work/*_summary.json` にも保存される。

### 3-4. 図・Omniverse・HTML にする

```bash
$ cd /mnt/d/work/002_CAE/Omniverse/samples
$ ../.venv/bin/python 21d_condition_to_usd.py            # 計算と AI 予測を並べた USD → Omniverse で開く
$ ../.venv/bin/python 24d_plot_shape_results.py          # 試験3：テスト A・B・C の時間変化（正解と3手法）→ 図38
$ ../.venv/bin/python 24f_animate_compare.py shape       # 試験3：温度・変形の分布をアニメで比較 → docs/img/39_アニメ_shape_A/B/C.gif
$ ../.venv/bin/python 24f_animate_compare.py duration    # 試験2：同じく 200秒・500秒 → 39_アニメ_duration_*.gif
#   1本 10〜15分かかる（OpenFOAM を回していないときはもっと速い）。コマ数は STEP、変形の拡大率は AMP で変えられる
$ cd ../docs/html && ../../.venv/bin/python make_report.py # 資料 HTML を作り直す（JSON の数字を自動で入れる）
```

**別の PC で資料 HTML を見るとき**：`docs/Omniverse試行報告.html` の1ファイルだけをコピーすればよい。

- 図・アニメーション（GIF）・画面で動く部分（スライダー）は、すべて HTML の中に埋め込んである（別の画像ファイルを探しに行かない）。フォルダ構成が変わっても切れない。
- ネットにつながらない PC では、Google のフォントの代わりにメイリオ・游ゴシックで表示される（内容は同じ）。フォントの読み込みを待たずに表示するようにしてある。
- 参考文献などの外部リンク（https://…）は、ネットにつながっているときだけ開ける。
- 大きさは約16MB（試験3のアニメを入れると約22MB）。メールに添付できない大きさのときは、共有フォルダか USB で渡す。
- 確かめ方：ネットを切った状態で、HTML を別のフォルダにコピーしてダブルクリック → Edge / Chrome で図とアニメが出れば OK。

Omniverse での表示・撮影の方法は `docs/10_kit-caeのビルドと起動_WSLの限界.md` と `docs/13_実演_…md` を参照。

---

## 4. 結果の確認のしかた

| 見るもの | 見方 |
|---|---|
| `disp_rel_pct` | 変形の誤差（%）。**答え合わせの条件で小さいほど良い** |
| `baseline` | AI を使わない「直線でつなぐ」やり方の誤差。**AI がこれより小さくなければ、AI を使う意味がない** |
| `train_sec`、`infer_ms` | 学習時間（秒）、予測時間（ミリ秒） |
| `peak_mem_GB` | 使った GPU メモリ（8GB を超えると動かない） |

---

## 5. 注意

- 計算データ（`~/omni_cond`）は約20GB ある。消すと、学習をやり直すときに OpenFOAM から計算し直しになる。
- 答え合わせの条件を学習に混ぜないこと（混ぜると正確に見えるが、未知の条件で使えるかがわからなくなる）。
- AI は学習した範囲の外では外れることがある。範囲の外で使うときは、計算で確かめる。

# 試験4：まったく違う形で、学習済みの AI（Transolver）を試す

円筒だけで学習した Transolver（試験3）を、学習し直さずに角パイプ・六角パイプ・L字・穴あき板に使い、
実際に計算した正解（OpenFOAM＋FrontISTR）と比べる。解説は `docs/25_…md`、手法ごとの整理は `docs/26_…md`。

| 順番 | ファイル | すること | 時間の目安 |
|---|---|---|---|
| 1 | `01_make_shapes.py` | 形を作る（CAD・OpenFOAM 用の表面・FrontISTR 用の四面体メッシュ）。形は中の `SHAPES` に書く | 1 分 |
| 2 | `02_run_openfoam.sh 6 15 <形…>` | OpenFOAM（温度）を形ごとに6コア並列で。15 は熱量 W | 1.5〜2 時間 |
| 3 | `03_run_frontistr.py <形> 6` | FrontISTR（変形・応力）を121時刻。6 は同時に動かす数 | 10〜20 分 |
| 4 | `04_predict_transolver.py` | 学習済みの Transolver で予測し、正解と比べる。推論時間も測る | 1 分 |
| 5 | `05_plot_results.py` | 図40〜42とアニメ43を作る | 図 1 分、アニメ 1本 10 分 |

実行する場所：このフォルダ。Python は 01・03・04 が `../../.venv-ai/bin/python`、05 が `../../.venv/bin/python`。
データの置き場所：`~/omni_cond/shapes/<形>/`（形）、`G_<形>/`（OpenFOAM）、`F_<形>/`（FrontISTR と result.npz）。
前提：`_work/models/24_transolver.pt`（`SAVE_MODEL=1 ../../.venv-ai/bin/python ../24c_train_shape_compare.py transolver` で作る）。

新しい形を足すとき：`01_make_shapes.py` の `SHAPES` に1行足す → 01〜05 を同じ順で実行。
ヒーターは「+X 側の平らな面」に貼る決まりなので、+X に平らな面がある形にする（曲面に貼る場合は 01 の選び方を変える）。

追加：`06_compare_points.py shape4`（または `shape3`）… 表面の6か所（ヒーター中央・上・横、反対側、上面、底の角）で、正解と予測の時間変化を比べる → 図44。

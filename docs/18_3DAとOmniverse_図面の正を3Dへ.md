# 18. 3DA と Omniverse：図面の「正」を 3D に移すと何がつながるか

> 2026-09-27。3DA（注記付き3Dモデル）の考え方と、今回の Omniverse 試行とのつながりを整理した。
> 3DA／MBD の議論の詳細（規格・日本と世界の動き・論点）は、別資料 `AI秘書/3D_2D図面/docs/2D図面_3DA_MBD_統合まとめ.html` にまとめてある。

---

## 1. 3DA とは

**3DA（注記付き3Dモデル）**は、これまで2D図面に書いていた **寸法・公差・基準（データム）を、3Dモデルの「面」に直接付けたもの**。

![3DAの例](img/25_3DAの例_公差を3Dの面に付ける.png)

| | 2D図面 | 3DA |
|---|---|---|
| 形 | 3D CAD にある | 3D CAD にある |
| 寸法・公差 | 2D図面に別に書く（二重管理） | **3Dモデルの面に付ける（1つにまとまる）** |
| 読むのは | 人（読み取って、加工・検査・解析に入力し直す） | **人も機械も**（面との結びつきを機械が読める＝Semantic PMI） |
| 規格 | JIS の製図 | JIS B 0060 ／ ISO 16792 ／ ASME Y14.41、受け渡しは STEP AP242 |

- **Semantic PMI**：公差が「どの面の話か」まで構造として持っている。機械（加工機・測定機・AI）がそのまま使える。
- **Presentation PMI**：画面に公差の絵が浮いているだけ。人は読めるが機械は意味がわからない。→ これだと下流の自動化には効かない。

## 2. 3DA で何がうれしいか：公差から測定を自動化できる

![3DAから測定を自動化](img/26_3DAから測定を自動化.png)

公差が「どの面に」付いているかを機械が読めるので、**どこを・どの順番で測るかを自動で作り、測定機が自動で測る**ことができる。人が図面を読んで測定プログラムを作る手間がなくなる。

## 3. やってみた（`samples/20_3da_part_to_usd.py`）

1. FreeCAD で説明用の部品（ベース板＋立ち壁＋位置決めピン2本＋穴）を作り、STEP でも保存。
2. 面ごとに分けて USD にし、公差を付ける面に **公差の種類・値・基準を属性として書き込んだ**（例：`/World/Part/Face_BaseTop` に `pmi:type="平面度"`、`pmi:tolerance_mm=0.02`、`pmi:datum_label="D"`）。
3. 公差ごとに測定点（24点）と、面の外から近づいて触り離れる経路を自動で作成。
4. **プログラムが USD を読むだけで、次の一覧が自動で出た**（人は図面を見ていない）。

| 面 | 公差 | 値 | 基準 | 自動で決めた測定点 |
|---|---|---|---|---|
| ベース上面 | 平面度 | 0.02 mm | （これが基準 D） | 6点 |
| 立ち壁の前面 | 直角度 | 0.03 mm | D（これが基準 E） | 6点 |
| 右の側面 | 直角度 | 0.03 mm | D・E（これが基準 F） | 4点 |
| ピン1・ピン2 | 位置度（φ12 ±0.05） | φ0.1 mm | D・E・F | 各4点 |

> 注：USD には公差を表す正式な書き方がまだ無いので、独自の名前（`pmi:`〜）で書き込んだ。

## 4. Omniverse・3DEXPERIENCE・CATIA は 3DA に対応しているか

| ツール | 3DA を作れるか | 公差（PMI）の受け渡し | 役割 |
|---|---|---|---|
| **CATIA V5** | ○ 3D Functional Tolerancing & Annotation（FT&A） | STEP AP242 で Semantic PMI として書き出せる | 3DA を作る側 |
| **3DEXPERIENCE（CATIA）** | ○ 3D Tolerancing & Annotation（3DT&A）。3D を「正」にする目的の機能 | STEP AP242、3DXML。PLM で版・承認と一緒に管理 | 3DA を作り「正」として管理する側 |
| **Omniverse** | × 作る機能はない | △ CAD 変換の設定「Convert Metadata」をオンにすると、**PMI を含む情報を USD の属性として取り込める**（初期設定はオフ）。公差の枠を描く・意味を解釈する機能は確認できていない | 3DA の形と公差を参照して、解析・実験・工場と重ねる側 |

出典：[CATI（CATIA V5 の PMI を STEP AP242 で）](https://www.cati.com/blog/export-catia-v5-parts-with-pmi-using-step-ap242/)、[GoEngineer](https://www.goengineer.com/blog/catia-step-exchange-3d-models-with-pmi-or-composites-data)、[TECHNIA（3DEXPERIENCE 3DT&A）](https://www.technia.com/en/training/catia-3dexperience-3d-tolerancing-annotation-3dta/)、[NVIDIA（CAD 変換の設定 Convert Metadata）](https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.hoops_core/latest/Overview.html)

**まとめ**：3DA を作って「正」として管理するのは CATIA／3DEXPERIENCE。STEP AP242 で受け渡し、Omniverse（USD）は公差を属性として取り込んで、解析結果・実験値と重ねる・AI に判定させる場所。今回の試行は、この「取り込んだ後」の使い方を先取りしたもの。

## 5. 全体の中での位置づけ

![3DAを正に](img/24_3DAを正にしてAIと製造が同じ情報を読む.png)

- **2D図面を全廃するのではなく、「正」を1つにする**。2D図面は 3DA から出す「見るための図」として必要な相手に渡す。
- 3DA の公差と解析結果を AI が突き合わせる（例：熱変形 最大6.5 µm が、その面の公差に収まるか）。

| 論点 | 事実 | 出典 |
|---|---|---|
| 規格 | 3Dモデルだけの方式と 3D＋2D の方式の両方が正式に認められている | [ITmedia（JIS B 0060 解説）](https://techfactory.itmedia.co.jp/tf/articles/1808/21/news006.html)、[JAMA](https://www.jama.or.jp/operation/it/dg_egr/3d_drawing.html) |
| 日本の現状 | 3Dデータだけで設計している企業は17.0%（2019年調査） | [ものづくり白書2020](https://www.meti.go.jp/report/whitepaper/mono/2020/honbun_html/honbun/101031_2.html) |
| 効果 | 図面だけ → 3D併用で製造・検査28〜30%短縮、公差付き3D単独でさらに5〜9%短縮 | [Uski et al. 2022](https://doi.org/10.1017/pds.2022.66) |
| 詰まりやすい所 | 加工機・測定機が公差を読めないと、結局図面を起こすことになる | [電通総研](https://mfg.dentsusoken.com/blog/detail/001837.php) |

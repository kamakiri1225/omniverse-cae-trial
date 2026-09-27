# NVIDIAドライバ更新手順（Quadro RTX 4000）

作成: 2026-09-26 / ごまたまAIちゃん
目的: **GPUをCUDA/RTXとして使えるようにする**（Omniverse・Warp・WSLのGPU利用のため）

---

## 1. なぜ必要か

このPCは **GPU自体は載っているのに、CUDAとして使えない状態**だった。

| 項目 | 調査結果（更新前） |
|---|---|
| GPU | NVIDIA Quadro RTX 4000（Turing世代・RTX対応） ✅ |
| GPUの状態 | Status = OK（正常認識） ✅ |
| **ドライバ** | **24.21.14.1195（2018年11月8日）** ❌ 約8年前 |
| `nvidia-smi.exe`（Windows） | **存在しない** ❌ |
| WSLのGPU受け渡し口 `/dev/dxg` | 存在する ✅ |
| WSLのCUDAライブラリ `/usr/lib/wsl/lib/` | **D3D12のみ。CUDA系なし** ❌ |

**WSLでCUDAが使えるのは2020年以降のドライバから。** 2018年版にはその機能自体が入っていない。
そのため Warp は CPU 実行にフォールバックし、Omniverse も動かせない。

---

## 2. 更新するドライバ

| 項目 | 内容 |
|---|---|
| 種別 | **NVIDIA RTX Enterprise / Quadro — Production Branch (R595)** |
| バージョン | **597.16**（2026年9月22日リリース） |
| ファイル | `597.16-quadro-rtx-desktop-notebook-win10-win11-64bit-international-dch-whql.exe` |
| サイズ | 約712 MB |
| 対象OS | Windows 10 / 11 64bit（このPCは Windows 11 Pro for Workstations, Build 26200）✅ |
| 入手元 | https://us.download.nvidia.com/Windows/Quadro_Certified/597.16/597.16-quadro-rtx-desktop-notebook-win10-win11-64bit-international-dch-whql.exe （ドライバ検索: https://www.nvidia.com/ja-jp/drivers/ ） |
| 保存先 | `D:\work\002_CAE\Omniverse\_work\driver\` |

> 📌 **なぜ「Quadro / RTX Enterprise」版か**
> GeForce用ドライバではなく、Quadro系専用のドライバを使う。ISV認証付きで、CAD/CAE系ソフトとの
> 相性が検証されている系統。Quadro RTX 4000 は Turing 世代で、R595 でもサポート対象。

---

## 3. 事前確認（更新前にやること）

```powershell
# 現在のドライバを記録しておく（戻すとき用）
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate
```

- [ ] **作業中のファイルを保存して閉じる**（インストール中に画面が数回暗転する）
- [ ] 現在のドライバ版をメモ（上のコマンド結果）
- [ ] 時間を30分ほど確保（再起動を含む）

---

## 4. インストール手順

### 方法A: GUI（推奨・確実）

1. エクスプローラーで `D:\work\002_CAE\Omniverse\_work\driver\` を開く
2. `597.16-quadro-rtx-win10-win11-64bit-dch-whql.exe` を**右クリック → 管理者として実行**
3. 展開先を聞かれる → 既定のままでOK（一時フォルダに展開される）
4. **「NVIDIA グラフィックスドライバー」** を選択（PhysXなどは任意）
5. インストールオプションで **「カスタム（詳細）」→「クリーンインストールの実行」にチェック**
   （古い2018年版の設定が残らないようにするため）
6. インストール中、**画面が数回暗転・点滅する**（正常）
7. 完了したら **再起動**

### 方法B: サイレントインストール（コマンド）

管理者権限のPowerShellで：

```powershell
cd D:\work\002_CAE\Omniverse\_work\driver
.\597.16-quadro-rtx-win10-win11-64bit-dch-whql.exe -s -clean -noreboot
# -s      : サイレント
# -clean  : クリーンインストール（古い設定を消す）
# -noreboot: 自動再起動しない（あとで手動再起動）
```

終わったら手動で再起動。

---

## 5. 更新後の確認

### Windows側

```powershell
# ドライバ版が新しくなったか
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate

# nvidia-smi が使えるようになっているか（更新前は存在しなかった）
nvidia-smi
```

期待される表示：GPU名・ドライバ版・CUDA版・VRAM使用量の表。

### WSL側

```bash
# CUDAライブラリが現れたか（更新前はD3D12だけだった）
ls /usr/lib/wsl/lib/

# nvidia-smi が動くか
nvidia-smi

# Warpから見えるか
cd /mnt/d/work/002_CAE/Omniverse
./.venv/bin/python -c "import warp as wp; wp.init(); print(wp.get_devices())"
```

**成功の判定**：
- `/usr/lib/wsl/lib/` に `libcuda.so.1` `libnvidia-ml.so.1` `nvidia-smi` が出現する
- Warpの出力に `"cuda:0"` が含まれる（更新前は `"cpu"` だけだった）

---

## 6. うまくいかないときの戻し方

| 症状 | 対処 |
|---|---|
| 画面が映らない | セーフモードで起動 → デバイスマネージャー → ディスプレイアダプター → **ドライバを元に戻す** |
| 解像度がおかしい | 再起動してみる。直らなければ上と同じ手順 |
| アプリが不安定 | 一つ前のブランチ **582.78**（R580）を試す |
| どうしても駄目 | Windowsの「システムの復元」でインストール前に戻す |

> 💡 更新前に**復元ポイントを作っておく**と安心（`システムのプロパティ → システムの保護 → 作成`）

---

## 7. 更新後にできるようになること

| できること | 更新前 | 更新後（見込み） |
|---|---|---|
| WSLからCUDAを使う | ❌ | ✅ |
| Warp をGPUで実行 | ❌ CPU実行のみ | ✅ `device='cuda'` |
| Omniverse を動かす | ❌ | ✅ |
| RTXレンダリング（実物そっくりの3D） | ❌ | ✅ |
| 普段の3D表示・CAE作業 | 2018年の性能 | 改善の可能性 |

---

## 8. 記録欄（実施したら埋める）

- 実施日: ____________
- 更新前ドライバ: `24.21.14.1195`（2018/11/08）
- 更新後ドライバ: ____________
- `nvidia-smi` 動作: ☐ OK / ☐ NG
- WSLから `cuda:0` 認識: ☐ OK / ☐ NG
- 気づいたこと:
  -

---

## 参考

- [NVIDIA ドライバダウンロード](https://www.nvidia.com/en-us/drivers/)
- [RTX Enterprise / Quadro ドライバ ブランチ履歴](https://www.nvidia.com/en-us/drivers/rtx-enterprise-and-quadro-driver-branch-history/)

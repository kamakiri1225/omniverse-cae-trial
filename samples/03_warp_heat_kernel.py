# -*- coding: utf-8 -*-
"""
【触り③】NVIDIA Warp ― Pythonで書いてGPUで走らせる

Warp は「Pythonの関数に @wp.kernel を付けるだけで、CUDAカーネルにコンパイルされる」ライブラリ。
CAE屋にとっての意味:
  - C++/CUDAを書かずに、GPU並列の陽解法ソルバやポスト処理が書ける
  - デバイスを 'cpu' / 'cuda' で切り替えるだけで同じコードが走る
  - Omniverse の kit-cae では、可視化(等値面・流線)の高速化にこれが使われている

ここでは 02 と同じ熱伝導を Warp で解いて、NumPy版と一致するかを確認する。

実行: ../.venv/bin/python 03_warp_heat_kernel.py
"""
import numpy as np
import warp as wp
import time

wp.init()
DEVICE = 'cuda' if wp.get_cuda_device_count() > 0 else 'cpu'
print(f'使用デバイス: {DEVICE}')
if DEVICE == 'cpu':
    print('  （WSLからCUDAドライバが見えないためCPU実行。Windows側なら cuda になる想定）')

NX, NY = 41, 41
N_ITER = 4000


# ---- Warpカーネル: ヤコビ法の1反復 -----------------------------------------
# tid = 各格子点。GPUなら全点が同時に計算される
@wp.kernel
def jacobi_step(T_in: wp.array2d(dtype=float),
                T_out: wp.array2d(dtype=float),
                nx: int, ny: int):
    i, j = wp.tid()

    if i == 0:                      # 左端: 100℃固定（ディリクレ）
        T_out[j, i] = 100.0
    elif i == nx - 1:               # 右端: 0℃固定
        T_out[j, i] = 0.0
    elif j == 0:                    # 上端: 断熱（ノイマン）
        T_out[j, i] = T_in[1, i]
    elif j == ny - 1:               # 下端: 断熱
        T_out[j, i] = T_in[ny - 2, i]
    else:                           # 内部: 4近傍の平均
        T_out[j, i] = 0.25 * (T_in[j, i + 1] + T_in[j, i - 1] +
                              T_in[j + 1, i] + T_in[j - 1, i])


# ---- Warpで解く -------------------------------------------------------------
T0 = np.zeros((NY, NX), dtype=np.float32)
T0[:, 0] = 100.0

T_a = wp.array(T0, dtype=float, device=DEVICE)
T_b = wp.zeros_like(T_a)

t_start = time.perf_counter()
for it in range(N_ITER):
    wp.launch(jacobi_step, dim=(NX, NY), inputs=[T_a, T_b, NX, NY], device=DEVICE)
    T_a, T_b = T_b, T_a          # ピンポンバッファ
wp.synchronize()
t_warp = time.perf_counter() - t_start

T_warp = T_a.numpy()
print(f'\n[Warp] {N_ITER}反復 {t_warp*1000:.1f} ms')
print(f'[Warp] 中央の温度: {T_warp[NY//2, NX//2]:.4f} ℃')


# ---- NumPyで同じものを解いて突き合わせ --------------------------------------
T = T0.copy().astype(np.float64)
t_start = time.perf_counter()
for it in range(N_ITER):
    Tn = T.copy()
    Tn[1:-1, 1:-1] = 0.25 * (T[1:-1, 2:] + T[1:-1, :-2] + T[2:, 1:-1] + T[:-2, 1:-1])
    Tn[0, :] = Tn[1, :]
    Tn[-1, :] = Tn[-2, :]
    Tn[:, 0] = 100.0
    Tn[:, -1] = 0.0
    T = Tn
t_numpy = time.perf_counter() - t_start

print(f'\n[NumPy] {N_ITER}反復 {t_numpy*1000:.1f} ms')
print(f'[NumPy] 中央の温度: {T[NY//2, NX//2]:.4f} ℃')


# ---- 検証 -------------------------------------------------------------------
diff = np.max(np.abs(T_warp.astype(np.float64) - T))
exact = 100.0 * (1.0 - np.linspace(0, 1, NX))
err_warp = np.max(np.abs(T_warp[NY // 2, :].astype(np.float64) - exact))

print('\n=== 検証 ===')
# Warpは float32、NumPy版は float64。この規模の反復では 1e-2 ℃ 程度の差が出るのが正常。
print(f'  Warp(f32) vs NumPy(f64) 最大差 : {diff:.6f} ℃  → {"想定内(単精度誤差)" if diff < 0.1 else "要確認"}')
print(f'  Warp vs 解析解の最大誤差 : {err_warp:.4f} ℃  → {"OK" if err_warp < 0.5 else "反復不足"}')
print(f'  速度比 (NumPy/Warp)      : {t_numpy/t_warp:.2f} 倍')
print('''
--- 結果の読み方 ---
・Warp と NumPy の差(約0.01℃)は「単精度 vs 倍精度」の差。バグではない。
  CAEで精度が要る場合は wp.float64 を使う（GPUでは倍精度が遅い点に注意）。
・この規模(41x41)ではCPU実行のWarpはNumPyより遅い。1反復ごとのカーネル起動
  オーバーヘッドが支配的なため。格子が大きく、GPUで走らせるほどWarpが効く。
・重要なのは速度ではなく「同じPythonコードが device='cuda' でGPUに載る」こと。
  Omniverse(kit-cae)は、大規模CAEデータの等値面・流線計算をこれで高速化している。''')

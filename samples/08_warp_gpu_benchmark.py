# -*- coding: utf-8 -*-
"""
【GPU検証】Warp を CPU と GPU で比較する

2026-09-26 にドライバを 597.16 へ更新し、WSLからCUDAが使えるようになった。
03では格子が小さくGPUの利点が出なかったので、格子を大きくして比較する。

実行: ../.venv/bin/python 08_warp_gpu_benchmark.py
"""
import numpy as np
import warp as wp
import time

wp.init()
has_cuda = wp.get_cuda_device_count() > 0
print(f'CUDA: {"✅ 利用可能" if has_cuda else "❌ 不可"}')
if has_cuda:
    d = wp.get_device('cuda:0')
    print(f'  GPU: {d.name} / {d.total_memory // 2**30} GiB / {d.arch}')


@wp.kernel
def jacobi_step(T_in: wp.array2d(dtype=float), T_out: wp.array2d(dtype=float),
                nx: int, ny: int):
    i, j = wp.tid()
    if i == 0:
        T_out[j, i] = 100.0
    elif i == nx - 1:
        T_out[j, i] = 0.0
    elif j == 0:
        T_out[j, i] = T_in[1, i]
    elif j == ny - 1:
        T_out[j, i] = T_in[ny - 2, i]
    else:
        T_out[j, i] = 0.25 * (T_in[j, i+1] + T_in[j, i-1] + T_in[j+1, i] + T_in[j-1, i])


def run(n, iters, device):
    T0 = np.zeros((n, n), dtype=np.float32); T0[:, 0] = 100.0
    a = wp.array(T0, dtype=float, device=device)
    b = wp.zeros_like(a)
    wp.launch(jacobi_step, dim=(n, n), inputs=[a, b, n, n], device=device)  # ウォームアップ
    wp.synchronize_device(device)
    t0 = time.perf_counter()
    for _ in range(iters):
        wp.launch(jacobi_step, dim=(n, n), inputs=[a, b, n, n], device=device)
        a, b = b, a
    wp.synchronize_device(device)
    return time.perf_counter() - t0, a.numpy()


ITERS = 500
# CPUは大格子で極端に遅くなるため、規模に応じて反復数を調整して外挿する
print(f'\n{"格子":>12} | {"セル数":>10} | {"CPU":>11} | {"GPU":>10} | {"速度比":>8}')
print('-' * 64)
for n in [64, 256, 512, 1024, 2048]:
    cpu_iters = ITERS if n <= 512 else 50      # 大格子はCPUを少なく回して換算
    tc_raw, Tc = run(n, cpu_iters, 'cpu')
    tc = tc_raw * (ITERS / cpu_iters)          # ITERS相当に換算
    if has_cuda:
        tg, Tg = run(n, ITERS, 'cuda:0')
        ratio = tc / tg
        mark = '' if cpu_iters == ITERS else '*'
        print(f'{n:>5}x{n:<6} | {n*n:>10,} | {tc:>9.2f}s{mark} | {tg:>8.3f}s | {ratio:>6.1f}倍')
    else:
        print(f'{n:>5}x{n:<6} | {n*n:>10,} | {tc:>9.2f}s | {"-":>10} | {"-":>8}')

print(f'\n※ {ITERS}反復あたり。* はCPUを50反復だけ実測して換算した値')
print('※ 格子が大きいほどGPUが効く＝実際のCAE規模で差が出る')

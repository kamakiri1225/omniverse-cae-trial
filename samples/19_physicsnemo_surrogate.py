# -*- coding: utf-8 -*-
"""
【PhysicsNeMo を試す】FrontISTR の計算結果から「温度 → 変形・応力」の AI 代理モデルを作る

102_1 では、OpenFOAM の温度を 5秒ごとに FrontISTR へ渡し、121回（0〜600秒）変形を計算している。
この 121 組（入力＝全節点の温度、出力＝全節点の変位と応力）を学習データにして、
FrontISTR を回さずに AI で即時に変形・応力を予測できるかを試す。

2つの試験
  A. 時間の内挿 : 10秒おき（61組）で学習 → 間の 5秒ずれた時刻（60組）を予測
  B. 未知の状況 : 加熱中（0〜300秒）だけで学習 → 冷める途中（305〜600秒）を予測（学習にない状況）

モデル : PhysicsNeMo の FullyConnected（全結合ネットワーク）
実行   : ../.venv-ai/bin/python 19_physicsnemo_surrogate.py
出力   : _work/19_surrogate_*.png / .csv / .json、_work/19_surrogate_pred.npz
"""
import os
import re
import json
import time
import importlib.util
import numpy as np
import torch
from physicsnemo.models.mlp.fully_connected import FullyConnected

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '_work'))
CASE = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
NAME = 'hollow_cylinder_thermal_expansion'
TIMES = list(range(0, 601, 5))
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
torch.manual_seed(0); np.random.seed(0)

spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)


def read_temp(cnt):
    txt = open(cnt).read()
    m = re.search(r'!TEMPERATURE[^\n]*\n(.*?)(?=\n!|\Z)', txt, re.S)
    d = {}
    for line in m.group(1).strip().splitlines():
        p = line.replace(',', ' ').split()
        if len(p) >= 2:
            d[int(p[0])] = float(p[1])
    return np.array([d[k] for k in sorted(d)])


print('=== 1. FrontISTR の結果 121 組を読む ===')
t0 = time.perf_counter()
X, Y = [], []
for t in TIMES:
    X.append(read_temp(os.path.join(CASE, f't_{t}', f'{NAME}.cnt')))
    _, res = fr.parse_res(os.path.join(CASE, f't_{t}', f'{NAME}.res.0.1'))
    Y.append(np.concatenate([res['DISPLACEMENT'][:, :3].ravel() * 1e6,        # 変位 [µm]
                             res['NodalMISES'][:, 0] / 1e6]))                  # 応力 [MPa]
X, Y = np.array(X), np.array(Y)
N = X.shape[1]
print(f'   {len(TIMES)} 組 × 節点 {N:,}（入力 {X.shape[1]}、出力 {Y.shape[1]}）  {time.perf_counter()-t0:.1f}s')

# FrontISTR 1回の計算時間（ログから）
fst = []
for t in TIMES[::10]:
    m = re.search(r'TOTAL TIME \(sec\) :\s*([\d.]+)', open(os.path.join(CASE, f't_{t}', 'log.fistr1')).read())
    if m: fst.append(float(m.group(1)))
FST = float(np.mean(fst)); print(f'   FrontISTR 1回の計算時間（平均）: {FST:.2f} 秒')

xm, xs = 293.15, 6.0                                  # 温度の正規化（20℃基準、±6K程度）
ym, ys = Y.mean(0), Y.std(0) + 1e-6


def train(tr_idx, epochs=4000):
    xt = torch.tensor((X[tr_idx] - xm) / xs, dtype=torch.float32, device=dev)
    yt = torch.tensor((Y[tr_idx] - ym) / ys, dtype=torch.float32, device=dev)
    model = FullyConnected(in_features=N, out_features=Y.shape[1], layer_size=256, num_layers=3,
                           activation_fn='silu').to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    t1 = time.perf_counter()
    for ep in range(epochs):
        opt.zero_grad(); loss = torch.mean((model(xt) - yt) ** 2); loss.backward(); opt.step(); sch.step()
    if dev == 'cuda':
        torch.cuda.synchronize()
    return model, time.perf_counter() - t1, float(loss)


def predict(model, idx):
    xt = torch.tensor((X[idx] - xm) / xs, dtype=torch.float32, device=dev)
    with torch.no_grad():
        model(xt[:1])                                                  # 準備運転
        if dev == 'cuda':
            torch.cuda.synchronize()
        t1 = time.perf_counter(); p = model(xt)
        if dev == 'cuda':
            torch.cuda.synchronize()
        dt = (time.perf_counter() - t1) / len(idx)
    return p.cpu().numpy() * ys + ym, dt


def scores(P, idx):
    D_true = Y[idx][:, :3 * N].reshape(len(idx), N, 3); D_pred = P[:, :3 * N].reshape(len(idx), N, 3)
    M_true = Y[idx][:, 3 * N:]; M_pred = P[:, 3 * N:]
    dmag_t = np.linalg.norm(D_true, axis=2); dmag_p = np.linalg.norm(D_pred, axis=2)
    err_d = np.linalg.norm(D_pred - D_true, axis=2)
    return dict(disp_err_mean_um=float(err_d.mean()), disp_err_max_um=float(err_d.max()),
                disp_max_true_um=float(dmag_t.max()),
                disp_rel_err_pct=float(100 * err_d.mean() / dmag_t[dmag_t > 0].mean()),
                mises_err_mean_MPa=float(np.abs(M_pred - M_true).mean()),
                mises_err_max_MPa=float(np.abs(M_pred - M_true).max()),
                maxdisp_true=dmag_t.max(1).tolist(), maxdisp_pred=dmag_p.max(1).tolist(),
                maxmises_true=M_true.max(1).tolist(), maxmises_pred=M_pred.max(1).tolist())


out = {'frontistr_sec_per_step': FST, 'device': torch.cuda.get_device_name(0) if dev == 'cuda' else 'cpu'}
tests = {'A_内挿': ([i for i, t in enumerate(TIMES) if t % 10 == 0], [i for i, t in enumerate(TIMES) if t % 10 == 5]),
         'B_未知の状況': ([i for i, t in enumerate(TIMES) if t <= 300], [i for i, t in enumerate(TIMES) if t > 300])}
preds = {}
for key, (tr, te) in tests.items():
    print(f'=== 2. 試験 {key}：学習 {len(tr)} 組 → 予測 {len(te)} 組 ===')
    model, ttrain, loss = train(tr)
    P, dt = predict(model, te)
    sc = scores(P, te)
    print(f'   ※ 予測時間は {len(te)} 組をまとめて GPU で計算した 1組あたりの時間')
    sc.update(train_sec=ttrain, infer_ms=dt * 1000, speedup=FST / dt, test_times=[TIMES[i] for i in te],
              n_train=len(tr), n_test=len(te), final_loss=loss)
    out[key] = sc; preds[key] = (te, P)
    print(f'   学習 {ttrain:.1f} 秒 / 予測 1回 {dt*1000:.2f} ms（FrontISTR の約 {FST/dt:,.0f} 倍速）')
    print(f'   変位の誤差 平均 {sc["disp_err_mean_um"]:.3f} µm（最大変位 {sc["disp_max_true_um"]:.2f} µm、相対 {sc["disp_rel_err_pct"]:.1f}%）'
          f' / 応力の誤差 平均 {sc["mises_err_mean_MPa"]:.3f} MPa')

json.dump({k: ({kk: vv for kk, vv in v.items() if not isinstance(vv, list)} if isinstance(v, dict) else v)
           for k, v in out.items()}, open(os.path.join(WORK, '19_surrogate_summary.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
np.savez(os.path.join(WORK, '19_surrogate_pred.npz'), **{f'{k}_idx': np.array(v[0]) for k, v in preds.items()},
         **{f'{k}_pred': v[1] for k, v in preds.items()}, times=np.array(TIMES))

# ---- グラフ ----
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'
fm.fontManager.addfont(fp); plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
alld = np.linalg.norm(Y[:, :3 * N].reshape(len(TIMES), N, 3), axis=2).max(1)
allm = Y[:, 3 * N:].max(1)
fig, ax = plt.subplots(2, 2, figsize=(14, 8.2))
for r, key in enumerate(tests):
    sc = out[key]; tt = sc['test_times']; tr = [TIMES[i] for i in tests[key][0]]
    for c, (allv, tv, pv, lab) in enumerate([(alld, sc['maxdisp_true'], sc['maxdisp_pred'], '最大変位 [µm]'),
                                             (allm, sc['maxmises_true'], sc['maxmises_pred'], '最大応力 [MPa]')]):
        a = ax[r, c]
        a.plot(TIMES, allv, '-', color='#9aa3ad', lw=1, label='FrontISTR（全時刻）')
        a.plot(tr, allv[[TIMES.index(t) for t in tr]], 'o', ms=3, color='#245b85', label='学習に使った時刻')
        a.plot(tt, pv, 'x', ms=6, color='#c4471d', label='AI の予測（学習に使っていない時刻）')
        a.axvspan(0, 300, color='#fff3e0', zorder=0); a.set_xlabel('時間 [秒]'); a.set_ylabel(lab); a.grid(alpha=.3)
        ttl = 'A：間の時刻を予測（内挿）' if r == 0 else 'B：加熱中だけで学習 → 冷める途中を予測'
        a.set_title(f'{ttl}　変位の誤差 平均 {sc["disp_err_mean_um"]:.3f} µm（{sc["disp_rel_err_pct"]:.1f}%）' if c == 0 else f'{ttl}　応力の誤差 平均 {sc["mises_err_mean_MPa"]:.3f} MPa', fontsize=11)
        if r == 0 and c == 0:
            a.legend(fontsize=9)
fig.suptitle(f'PhysicsNeMo：温度 → 変形・応力の AI 代理モデル（AI の予測 1組あたり約 {out["A_内挿"]["infer_ms"]:.3f} ms ／ FrontISTR 1回 {FST:.2f} 秒）', fontsize=13)
fig.tight_layout(); fig.savefig(os.path.join(WORK, '19_surrogate_result.png'), dpi=130)
print('✅ 19_surrogate_result.png / 19_surrogate_summary.json')

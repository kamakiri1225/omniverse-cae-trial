# -*- coding: utf-8 -*-
"""
【条件違いで学習する AI 代理モデル】ヒーターの強さと時刻から、温度・変形・応力の分布を一瞬で予測する

学習データ（21a・21b で作成）
  ヒーター 5・10・15・20・25・30 W の6条件 × 0〜600秒（5秒おき121時刻）
  各データ＝ OpenFOAM（温度）→ FrontISTR（変形・応力）を実際に計算した結果

AI に覚えさせること（入力 → 出力）
  入力：ヒーターの強さ Q [W]、ヒーターON の経過時間、OFF 後の経過時間（3つの数）
  出力：全 5,040 節点の 温度・変位（x,y,z）・応力（ミーゼス）＝ 25,200 個の数
  → OpenFOAM（1条件 約1時間）＋ FrontISTR（121回）の代わりに、条件を入れるだけで全時刻の分布が出る

答え合わせ（学習に使わない条件で試す）
  学習：5・10・20・25 W
  試験1：15 W（学習した範囲の「中」、見たことのない条件）
  試験2：30 W（学習した範囲の「外」）
  比べる相手（ものさし）：隣の条件の結果を直線でつないだだけの予測（AI を使わない簡単なやり方）

実行: ../.venv-ai/bin/python 21c_train_condition_surrogate.py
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
IMG = os.path.abspath(os.path.join(HERE, '..', 'docs', 'img'))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cae_data')
ORIG = '/mnt/d/work/002_CAE/openfoam/20260505_datadoka/sample/102_1_frontistr_hollow_cylinder_thermal_expansion/case'
NAME = 'hollow_cylinder_thermal_expansion'
QS = [5, 10, 15, 20, 25, 30]; TRAIN = [5, 10, 20, 25]; TEST = [15, 30]
TIMES = list(range(0, 601, 5))
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
torch.manual_seed(0); np.random.seed(0)
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)


def case_dir(q, t):
    return os.path.join(ORIG if q == 15 else os.path.join(ROOT, f'fr_Q{q}', 'case'), f't_{t}')


def read_temp(cnt):
    m = re.search(r'!TEMPERATURE[^\n]*\n(.*?)(?=\n!|\Z)', open(cnt).read(), re.S)
    d = {}
    for line in m.group(1).strip().splitlines():
        p = line.replace(',', ' ').split()
        if len(p) >= 2:
            d[int(p[0])] = float(p[1])
    return np.array([d[k] for k in sorted(d)])


def features(q, t):
    """入力の3つの数：ヒーターの強さ、ON の経過時間、OFF 後の経過時間（0〜1 に正規化）"""
    return [q / 30.0, min(t, 300) / 300.0, max(t - 300, 0) / 300.0]


print('=== 1. 学習データを読む（6条件 × 121時刻） ===')
t0 = time.perf_counter()
X, Y, key = [], [], []
for q in QS:
    for t in TIMES:
        d = case_dir(q, t)
        T = read_temp(os.path.join(d, f'{NAME}.cnt'))
        _, res = fr.parse_res(os.path.join(d, f'{NAME}.res.0.1'))
        X.append(features(q, t))
        Y.append(np.concatenate([T - 273.15, res['DISPLACEMENT'][:, :3].ravel() * 1e6, res['NodalMISES'][:, 0] / 1e6]))
        key.append((q, t))
X, Y = np.array(X, np.float32), np.array(Y, np.float32); N = 5040
print(f'   {len(X)} 組（入力 {X.shape[1]}、出力 {Y.shape[1]}）読込 {time.perf_counter()-t0:.0f}s')
qi = {q: [i for i, (qq, _) in enumerate(key) if qq == q] for q in QS}
tr = sum([qi[q] for q in TRAIN], [])
ym, ys = Y[tr].mean(0), Y[tr].std(0) + 1e-6

print('=== 2. 学習（5・10・20・25 W の 484 組） ===')
xt = torch.tensor(X[tr], device=dev); yt = torch.tensor((Y[tr] - ym) / ys, device=dev)
model = FullyConnected(in_features=3, out_features=Y.shape[1], layer_size=256, num_layers=4, activation_fn='silu').to(dev)
opt = torch.optim.Adam(model.parameters(), lr=1e-3); EP = 6000
sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EP)
t1 = time.perf_counter()
for ep in range(EP):
    opt.zero_grad(); loss = torch.mean((model(xt) - yt) ** 2); loss.backward(); opt.step(); sch.step()
if dev == 'cuda':
    torch.cuda.synchronize()
TTRAIN = time.perf_counter() - t1
NPARAM = sum(p.numel() for p in model.parameters())
print(f'   学習 {TTRAIN:.1f} 秒（{EP} 回、重み {NPARAM:,} 個、最終誤差 {loss.item():.2e}）')


def predict(idx):
    x = torch.tensor(X[idx], device=dev)
    with torch.no_grad():
        model(x[:1])
        if dev == 'cuda':
            torch.cuda.synchronize()
        t2 = time.perf_counter(); p = model(x)
        if dev == 'cuda':
            torch.cuda.synchronize()
        dt = time.perf_counter() - t2
    return p.cpu().numpy() * ys + ym, dt


def split(A):
    return A[:, :N], A[:, N:4 * N].reshape(len(A), N, 3), A[:, 4 * N:]


def score(P, idx):
    Tt, Dt, Mt = split(Y[idx]); Tp, Dp, Mp = split(P)
    dmag = np.linalg.norm(Dt, axis=2)
    return dict(T_err_mean_K=float(np.abs(Tp - Tt).mean()), T_err_max_K=float(np.abs(Tp - Tt).max()),
                disp_err_mean_um=float(np.linalg.norm(Dp - Dt, axis=2).mean()),
                disp_rel_pct=float(100 * np.linalg.norm(Dp - Dt, axis=2).mean() / dmag[dmag > 0].mean()),
                mises_err_mean_MPa=float(np.abs(Mp - Mt).mean()),
                maxT_true=Tt.max(1).tolist(), maxT_pred=Tp.max(1).tolist(),
                maxD_true=dmag.max(1).tolist(), maxD_pred=np.linalg.norm(Dp, axis=2).max(1).tolist(),
                maxM_true=Mt.max(1).tolist(), maxM_pred=Mp.max(1).tolist())


out = dict(train_sec=TTRAIN, n_param=NPARAM, epochs=EP, n_train=len(tr), device=torch.cuda.get_device_name(0) if dev == 'cuda' else 'cpu')
preds = {}
for q in TEST:
    P, dt = predict(qi[q]); sc = score(P, qi[q]); sc['infer_ms_all_121'] = dt * 1000
    # ものさし：隣の2条件を直線でつなぐ（15 W＝10と20の平均、30 W＝20と25から直線で延ばす）
    base = (0.5 * (Y[qi[10]] + Y[qi[20]])) if q == 15 else (Y[qi[25]] + (Y[qi[25]] - Y[qi[20]]))
    sc['baseline'] = {k: v for k, v in score(base, qi[q]).items() if not isinstance(v, list)}
    out[f'Q{q}'] = sc; preds[q] = P
    print(f'=== 3. 試験 {q} W（{"範囲の中" if q == 15 else "範囲の外"}） ===')
    print(f'   121時刻ぶんを {dt*1000:.2f} ms で予測')
    print(f'   AI      : 温度の誤差 平均 {sc["T_err_mean_K"]:.3f} K / 変位 {sc["disp_err_mean_um"]:.3f} µm（{sc["disp_rel_pct"]:.1f}%） / 応力 {sc["mises_err_mean_MPa"]:.3f} MPa')
    b = sc['baseline']
    print(f'   直線つなぎ: 温度 {b["T_err_mean_K"]:.3f} K / 変位 {b["disp_err_mean_um"]:.3f} µm（{b["disp_rel_pct"]:.1f}%） / 応力 {b["mises_err_mean_MPa"]:.3f} MPa')
json.dump({k: ({kk: vv for kk, vv in v.items() if not isinstance(vv, list)} if isinstance(v, dict) else v) for k, v in out.items()},
          open(os.path.join(WORK, '21_condition_surrogate_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
np.savez(os.path.join(WORK, '21_condition_pred.npz'), Q15=preds[15], Q30=preds[30], times=np.array(TIMES))

# ---- 図 ----
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fp = '/mnt/c/Windows/Fonts/meiryo.ttc'; fm.fontManager.addfont(fp)
plt.rcParams['font.family'] = fm.FontProperties(fname=fp).get_name()
fig, axs = plt.subplots(2, 3, figsize=(17, 9))
for r, q in enumerate(TEST):
    sc = out[f'Q{q}']
    for c, (kt, kp, lab) in enumerate([('maxT_true', 'maxT_pred', '最高温度 [℃]'), ('maxD_true', 'maxD_pred', '最大変形量 [µm]'), ('maxM_true', 'maxM_pred', '最大応力 [MPa]')]):
        a = axs[r, c]; a.axvspan(0, 300, color='#fff3e0', zorder=0)
        for qq in TRAIN:                                 # 学習に使った条件（薄い線）
            s2 = score(Y[qi[qq]], qi[qq]); a.plot(TIMES, s2[kt], '-', color='#c9d4de', lw=1.2)
        a.plot(TIMES, sc[kt], '-', color='#6b7680', lw=2.5, label=f'正解：{q} W を実際に計算')
        a.plot(TIMES[::2], sc[kp][::2], 'x', ms=7, mew=2, color='#c4471d', label=f'AI の予測（{q} W は学習していない）')
        a.set_xlabel('時間 [秒]'); a.set_ylabel(lab); a.grid(alpha=.3)
        if c == 0:
            a.set_title(f'{q} W：学習した範囲の{"中" if q == 15 else "外"}', fontsize=14, loc='left')
        if r == 0 and c == 2:
            a.plot([], [], '-', color='#c9d4de', label='学習に使った条件（5・10・20・25 W）'); a.legend(fontsize=9.5)
fig.suptitle('条件違いで学習した AI の答え合わせ（ヒーターの強さを変えた6条件、学習は4条件）', fontsize=15)
fig.tight_layout(); fig.savefig(os.path.join(IMG, '31_条件違いの学習_答え合わせ.png'), dpi=130)
print('✅ 図 31・21_condition_surrogate_summary.json')

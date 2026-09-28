# -*- coding: utf-8 -*-
"""
【形も変える】直径の倍率とヒーターの熱量を変えた解析で学習し、学習していない形・熱量で答え合わせ（3手法を比較）

学習（6ケース）：直径 ×1.0・×1.25・×1.5 × ヒーター 10 W・20 W
答え合わせ（3ケース）：
  A  直径 ×1.25・15 W … 形は学習した範囲の中、熱量は未学習
  B  直径 ×2.0 ・15 W … 形が学習した範囲の外（全然違う大きさ）
  C  直径 ×2.0 ・25 W … 形も熱量も学習した範囲の外
各ケース 0〜600秒（5秒おき121時刻）、ヒーターは 0〜300秒 ON。

入力（3手法とも同じ情報）
  条件：ヒーターの熱量 Q、ON の経過時間、OFF 後の経過時間
  形  ：節点の座標（直径の倍率で変わる）、ヒーターが当たる節点（外周・+X 側・円周長 100 mm・高さ 25〜75 mm）
  全結合NN は座標を直接扱えないので、代わりに「直径の倍率」を入力に足す
出力：全 5,040 節点の 温度・変位 x,y,z・応力（ミーゼス）

ものさし（AI を使わないやり方）：A＝10 W と 20 W の平均、B・C＝×1.25→×1.5 を直線で延ばし（C はさらに熱量に比例させる）

実行: ../.venv-ai/bin/python 24c_train_shape_compare.py
出力: _work/24_shape_summary.json、_work/24_shape_dataset.npz、_work/24_pred_<手法>_<ケース>.npz
"""
import os, re, sys, json, time, importlib.util
import numpy as np
import torch
import torch.nn.functional as Fn
from physicsnemo.models.mlp.fully_connected import FullyConnected
from physicsnemo.models.pix2pix import Pix2Pix
from physicsnemo.models.transolver import Transolver

HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, '..', '_work')
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cae_data'); NAME = 'hollow_cylinder_thermal_expansion'
dev = 'cuda'; torch.manual_seed(0); np.random.seed(0)
SCALE = float(os.environ.get('EP_SCALE', '1'))
spec = importlib.util.spec_from_file_location('fr', os.path.join(HERE, '09_frontistr_to_usd.py')); fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)
TIMES = list(range(0, 601, 5))
CASES = {  # 名前: (直径の倍率, 熱量W, 結果の場所)
    'S100_Q10': (1.0, 10, 'fr_Q10'), 'S100_Q20': (1.0, 20, 'fr_Q20'),
    'S125_Q10': (1.25, 10, 'fr_S125_Q10'), 'S125_Q20': (1.25, 20, 'fr_S125_Q20'),
    'S150_Q10': (1.5, 10, 'fr_S15_Q10'), 'S150_Q20': (1.5, 20, 'fr_S15_Q20'),
    'S125_Q15': (1.25, 15, 'fr_S125_Q15'), 'S200_Q15': (2.0, 15, 'fr_S20_Q15'), 'S200_Q25': (2.0, 25, 'fr_S20_Q25')}
TRAIN = ['S100_Q10', 'S100_Q20', 'S125_Q10', 'S125_Q20', 'S150_Q10', 'S150_Q20']; TEST = ['S125_Q15', 'S200_Q15', 'S200_Q25']


def temp(cnt):
    m = re.search(r'!TEMPERATURE[^\n]*\n(.*?)(?=\n!|\Z)', open(cnt).read(), re.S); dd = {}
    for l in m.group(1).strip().splitlines():
        p = l.replace(',', ' ').split()
        if len(p) >= 2: dd[int(p[0])] = float(p[1])
    return np.array([dd[k] for k in sorted(dd)])


# ---------- 1. データを読む（初回だけ。以後は npz） ----------
DS = os.path.join(WORK, '24_shape_dataset.npz')
if not os.path.exists(DS):
    F, XYZ, KEY = [], {}, []
    for name, (s, q, d) in CASES.items():
        nodes, _ = fr.parse_msh(os.path.join(ROOT, d, 'case', 't_0', f'{NAME}.msh')); XYZ[name] = np.array([nodes[i] for i in sorted(nodes)])
        for t in TIMES:
            c = os.path.join(ROOT, d, 'case', f't_{t}'); _, res = fr.parse_res(os.path.join(c, f'{NAME}.res.0.1'))
            F.append(np.stack([temp(os.path.join(c, f'{NAME}.cnt')) - 273.15, *(res['DISPLACEMENT'][:, :3].T * 1e6), res['NodalMISES'][:, 0] / 1e6], 1)); KEY.append((name, t))
        print('read', name, flush=True)
    np.savez(DS, F=np.array(F, np.float32), names=np.array([k[0] for k in KEY]), times=np.array([k[1] for k in KEY]), **{f'xyz_{k}': v for k, v in XYZ.items()})
Z = np.load(DS); F = Z['F']; NM = Z['names']; TT = Z['times']; N = F.shape[1]
XYZ = {k: Z[f'xyz_{k}'] for k in CASES}
idx = {k: np.where(NM == k)[0] for k in CASES}; tr = np.concatenate([idx[k] for k in TRAIN])
fm, fs = F[tr].mean((0, 1)), F[tr].std((0, 1)) + 1e-8; Fn_ = (F - fm) / fs

# ---------- 2. 形の情報：節点の座標とヒーターの位置 ----------
x0 = XYZ['S100_Q10']; r0 = np.hypot(x0[:, 0], x0[:, 1]); th0 = np.arctan2(x0[:, 1], x0[:, 0]); z0 = x0[:, 2]
ir = np.round((r0 - 0.020) / 0.004375).astype(int); iz = np.round(z0 / (0.1005 / 20)).astype(int)
ths = np.unique(np.round(th0, 4)); it = np.searchsorted(ths, np.round(th0, 4))


def geo(name):
    """節点の座標（m を 0.1 で割った程度の大きさにそろえる）とヒーターの当たる節点"""
    s = CASES[name][0]; X = XYZ[name]; r = np.hypot(X[:, 0], X[:, 1]); th = np.arctan2(X[:, 1], X[:, 0])
    half = 0.050 / (0.0375 * s)                                     # 円周長 100 mm の半分 ÷ 外半径 = 半角 [rad]
    heat = ((ir == 4) & (np.abs(th) < half) & (X[:, 2] > 0.02525) & (X[:, 2] < 0.07525)).astype(np.float32)
    pos = np.stack([X[:, 0] / 0.1, X[:, 1] / 0.1, X[:, 2] / 0.1 * 2 - 1, (r - 0.0375) / 0.05], 1).astype(np.float32)
    return pos, heat


GEO = {k: geo(k) for k in CASES}
PROBE = int(np.argmin(np.abs(ir - 4) * 10 + np.abs(th0) + np.abs(z0 - 0.05025) * 10))   # ヒーター中央の外側の節点
CP, SP = float(np.cos(th0[PROBE])), float(np.sin(th0[PROBE]))


def cond(ids):                                                       # (熱量, ON 経過, OFF 経過, 直径の倍率)
    out = []
    for i in ids:
        s, q, _ = CASES[NM[i]]; t = TT[i]; out.append([q / 30.0, min(t, 300) / 300.0, max(t - 300, 0) / 300.0, s / 2.0])
    return np.array(out, np.float32)


def evaluate(P, ids):
    T = F[ids]; D = np.linalg.norm(T[..., 1:4], axis=2); dE = np.linalg.norm(P[..., 1:4] - T[..., 1:4], axis=2)
    return dict(T_err_mean_K=float(np.abs(P[..., 0] - T[..., 0]).mean()), disp_err_mean_um=float(dE.mean()),
                disp_rel_pct=float(100 * dE.mean() / D[D > 0].mean()), mises_err_mean_MPa=float(np.abs(P[..., 4] - T[..., 4]).mean()),
                maxT_pred=P[..., 0].max(1).tolist(), maxD_pred=np.linalg.norm(P[..., 1:4], axis=2).max(1).tolist(),
                maxT_true=T[..., 0].max(1).tolist(), maxD_true=D.max(1).tolist(),
                maxM_pred=P[..., 4].max(1).tolist(), maxM_true=T[..., 4].max(1).tolist(),
                # ヒーター中央の外側の1点（外周・θ=0・高さ 50 mm）：温度と外向き（半径方向）の変形
                probeT_pred=P[:, PROBE, 0].tolist(), probeT_true=T[:, PROBE, 0].tolist(),
                probeUr_pred=(P[:, PROBE, 1] * CP + P[:, PROBE, 2] * SP).tolist(), probeUr_true=(T[:, PROBE, 1] * CP + T[:, PROBE, 2] * SP).tolist())


# ---------- 3. 3手法 ----------
def run_mlp():
    m = FullyConnected(in_features=4, out_features=N * 5, layer_size=256, num_layers=4, activation_fn='silu').to(dev)
    x = torch.tensor(cond(tr), device=dev); y = torch.tensor(Fn_[tr].reshape(len(tr), -1), device=dev)
    opt = torch.optim.Adam(m.parameters(), 1e-3); EP = int(6000 * SCALE); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EP)
    for _ in range(EP):
        opt.zero_grad(); Fn.mse_loss(m(x), y).backward(); opt.step(); sch.step()
    return m, lambda ids: m(torch.tensor(cond(ids), device=dev)).reshape(len(ids), N, 5)


H, W = 24, 48
def to_img(a):                                                       # (n, 5040, C) → (n, 5C, 24, 48)
    n, _, C = a.shape; img = np.zeros((n, 5, C, H, W), np.float32)
    for k in range(5):
        s_ = ir == k; img[:, k, :, iz[s_], it[s_]] = np.moveaxis(a[:, s_, :], 1, 0)
    return img.reshape(n, 5 * C, H, W)
def from_img(img):                                                   # (n, 25, 24, 48) → (n, 5040, 5)
    n = img.shape[0]; im = img.reshape(n, 5, 5, H, W); out = torch.zeros((n, N, 5), device=img.device)
    for k in range(5):
        sel = ir == k; zi = torch.tensor(iz[sel], device=img.device); ti = torch.tensor(it[sel], device=img.device)
        out[:, torch.tensor(sel, device=img.device), :] = torch.moveaxis(im[:, k][:, :, zi, ti], 1, 2)
    return out
STATIC = {k: to_img(np.concatenate([GEO[k][1][None, :, None], GEO[k][0][None]], 2))[0] for k in CASES}
def img_in(ids):
    c = cond(ids)[:, :3]; st = np.stack([STATIC[NM[i]] for i in ids])
    return np.concatenate([np.broadcast_to(c[:, :, None, None], (len(ids), 3, H, W)), st], 1).astype(np.float32)
def run_pix2pix():
    X_ = torch.tensor(img_in(tr), device=dev); Y = torch.tensor(to_img(Fn_[tr]), device=dev)
    mask = torch.tensor(to_img(np.ones((1, N, 5), np.float32))[0] > 0, device=dev)
    m = Pix2Pix(in_channels=X_.shape[1], out_channels=25, dimension=2, conv_layer_size=64, n_downsampling=2, n_upsampling=2, n_blocks=6).to(dev)
    opt = torch.optim.Adam(m.parameters(), 2e-4); EP = int(300 * SCALE); B = 16; steps = max(1, EP * ((len(tr) + B - 1) // B))
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for _ in range(EP):
        perm = torch.randperm(len(tr), device=dev)
        for i in range(0, len(tr), B):
            b = perm[i:i + B]; opt.zero_grad(); ((torch.abs(m(X_[b]) - Y[b]) * mask).sum() / (mask.sum() * len(b))).backward(); opt.step(); sch.step()
    return m, lambda ids: from_img(m(torch.tensor(img_in(ids), device=dev)))


def run_transolver():
    m = Transolver(functional_dim=4, out_dim=5, embedding_dim=4, n_layers=4, n_hidden=128, n_head=8, slice_num=32,
                   unified_pos=False, structured_shape=None, use_te=False).to(dev)
    def inputs(ids):
        c = torch.tensor(cond(ids)[:, :3], device=dev)[:, None, :].expand(-1, N, -1)
        h = torch.tensor(np.stack([GEO[NM[i]][1] for i in ids]), device=dev)[:, :, None]
        p = torch.tensor(np.stack([GEO[NM[i]][0] for i in ids]), device=dev)
        return torch.cat([c, h], 2), p
    opt = torch.optim.AdamW(m.parameters(), 1e-3); EP = int(150 * SCALE); B = 8; steps = max(1, EP * ((len(tr) + B - 1) // B))
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=steps)
    for _ in range(EP):
        perm = np.random.permutation(len(tr))
        for i in range(0, len(tr), B):
            b = tr[perm[i:i + B]]; fx, p = inputs(b); opt.zero_grad(); Fn.mse_loss(m(fx, p), torch.tensor(Fn_[b], device=dev)).backward(); opt.step(); sch.step()
    def pred(ids):
        out = []
        for i in range(0, len(ids), 16):
            fx, p = inputs(ids[i:i + 16]); out.append(m(fx, p))
        return torch.cat(out)
    return m, pred


RUN = {'mlp': run_mlp, 'pix2pix': run_pix2pix, 'transolver': run_transolver}
SAVE = os.environ.get('SAVE_MODEL')                   # 例 SAVE_MODEL=1：学習した AI を Omniverse/models/ に保存（結果は別の JSON に書く）
path = os.path.join(WORK, '24_shape_summary_saved.json' if SAVE else ('24_shape_summary.json' if SCALE == 1 else '24_shape_trial.json'))
summary = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
# ものさし（AI なし）
base = {'S125_Q15': 0.5 * (F[idx['S125_Q10']] + F[idx['S125_Q20']])}
ext = lambda q: (F[idx[f'S150_Q{q}']] + 2 * (F[idx[f'S150_Q{q}']] - F[idx[f'S125_Q{q}']]))   # ×1.5→×2.0 を ×1.25→×1.5 の傾きで延長
base['S200_Q15'] = 0.5 * (ext(10) + ext(20)); base['S200_Q25'] = ext(20) + 0.5 * (ext(20) - ext(10))
summary['baseline'] = {k: {kk: vv for kk, vv in evaluate(v, idx[k]).items() if not isinstance(vv, list)} for k, v in base.items()}
for name in (sys.argv[1:] or list(RUN)):
    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); t0 = time.perf_counter()
    model, pred = RUN[name](); torch.cuda.synchronize(); ttrain = time.perf_counter() - t0
    res = dict(train_sec=ttrain, peak_mem_GB=torch.cuda.max_memory_allocated() / 1e9, n_param=int(sum(p.numel() for p in model.parameters())))
    model.eval()
    for k in TEST:
        ids = idx[k]
        with torch.no_grad():
            pred(ids[:2]); torch.cuda.synchronize(); t1 = time.perf_counter(); P = pred(ids); torch.cuda.synchronize(); ti = time.perf_counter() - t1
        P = P.cpu().numpy() * fs + fm; sc = evaluate(P, ids); sc['infer_ms_121'] = ti * 1000
        res[k] = {kk: vv for kk, vv in sc.items() if not isinstance(vv, list)}; res[k + '_curves'] = {kk: vv for kk, vv in sc.items() if isinstance(vv, list)}
        np.savez(os.path.join(WORK, f'24_pred_{name}_{k}.npz'), P=P.astype(np.float32))
    if SAVE:   # 重み・正規化の値・入力の作り方の設定を1つのファイルに（別の形で使うときに同じ前処理をするため）
        os.makedirs(os.path.join(HERE, '..', 'models'), exist_ok=True)
        torch.save(dict(state_dict=model.state_dict(), fm=fm, fs=fs, method=name, train_cases=TRAIN,
                        note='pos=(x/0.1, y/0.1, z/0.1*2-1, (r-0.0375)/0.05)、fx=(Q/30, ON経過/300, OFF後/300, ヒーター節点=1)、出力=温度℃・変位µm(x,y,z)・ミーゼスMPa を (値-fm)/fs'),
                   os.path.join(HERE, '..', 'models', f'24_{name}.pt'))
    summary[name] = res; json.dump(summary, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{name:10s} 学習 {ttrain:6.0f}秒 推論(121時刻) {res['S200_Q15']['infer_ms_121']:.1f}ms メモリ {res['peak_mem_GB']:.2f}GB  "
          + '  '.join(f"{k}: {res[k]['disp_rel_pct']:.2f}%" for k in TEST), flush=True)
    del model; torch.cuda.empty_cache()
print('ものさし  ' + '  '.join(f"{k}: {summary['baseline'][k]['disp_rel_pct']:.2f}%" for k in TEST))

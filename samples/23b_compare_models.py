# -*- coding: utf-8 -*-
"""
【手法の比較】同じ問題（ヒーターの ON 時間を変える、試験2）で、3つの AI 代理モデルを競わせる

  ① 全結合NN（MLP）  : 入力＝ON 時間・時刻（2つの数） → 全節点の値をまとめて出す
  ② pix2pix（生成器） : 円筒を「円周48 × 高さ24（21を余白で埋める）」の画像に開き、半径5層×5項目＝25色の画像を出す
                        入力画像＝ON 時間・時刻（全画素に同じ値）＋ヒーターの位置＋座標
                        ※ PhysicsNeMo の Pix2Pix は生成ネットワーク（GAN の判定器なし）。誤差（L1）だけで学習
  ③ Transolver       : 5,040 節点の座標（点の集まり）＋各点の特徴（ON 時間・時刻・ヒーターの位置）→ 各点の5項目

  学習：ON 150・250・300・350・450 秒（605組）／答え合わせ：200 秒（範囲の中）・500 秒（範囲の外）
  出力の5項目：温度・変位 x・y・z・応力（ミーゼス）。評価は 21c・22c と同じ指標。

実行: ../.venv-ai/bin/python 23b_compare_models.py [mlp pix2pix transolver]
出力: _work/23_compare_summary.json、_work/23_pred_<手法>.npz
"""
import os, sys, json, time
import numpy as np
import torch
import torch.nn.functional as Fn
from physicsnemo.models.mlp.fully_connected import FullyConnected
from physicsnemo.models.pix2pix import Pix2Pix
from physicsnemo.models.transolver import Transolver

HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, '..', '_work')
dev = 'cuda'; torch.manual_seed(0)
SCALE = float(os.environ.get('EP_SCALE', '1'))     # 試運転用に学習回数を減らす倍率; np.random.seed(0)
Z = np.load(os.path.join(WORK, '23_dataset.npz')); COND = Z['cond']; F = Z['F']; XYZ = Z['xyz']   # F: (847, 5040, 5)
TRAIN = [150, 250, 300, 350, 450]; TEST = [200, 500]
tr = np.where(np.isin(COND[:, 0], TRAIN))[0]; N = F.shape[1]
fm, fs = F[tr].mean((0, 1)), F[tr].std((0, 1)) + 1e-8            # 項目ごとの平均・ばらつき（正規化用）
Fn_ = (F - fm) / fs
# ---- 節点を (半径5, 円周48, 高さ21) の格子に並べる ----
r = np.hypot(XYZ[:, 0], XYZ[:, 1]); th = np.arctan2(XYZ[:, 1], XYZ[:, 0]); z = XYZ[:, 2]
ir = np.round((r - 0.020) / 0.004375).astype(int); iz = np.round(z / (0.1005 / 20)).astype(int)
ths = np.unique(np.round(th, 4)); it = np.searchsorted(ths, np.round(th, 4))
assert ir.max() == 4 and iz.max() == 20 and it.max() == 47
# ヒーターの位置（外周面・ヒーター側、CAD の HeaterMat の範囲）
heater = ((ir == 4) & (np.abs(th) < np.radians(77)) & (z > 0.0252) & (z < 0.0752)).astype(np.float32)
coords = np.stack([(r - 0.02875) / 0.00875, np.cos(th), np.sin(th), z / 0.1005 * 2 - 1], 1).astype(np.float32)


def cond_feat(idx):
    return np.stack([COND[idx, 0] / 600.0, COND[idx, 1] / 600.0], 1).astype(np.float32)


def evaluate(P, idx):
    """P: (n, 5040, 5) 元の単位。21c と同じ指標"""
    T = F[idx]; D = np.linalg.norm(T[..., 1:4], axis=2); Dp = np.linalg.norm(P[..., 1:4] - T[..., 1:4], axis=2)
    return dict(T_err_mean_K=float(np.abs(P[..., 0] - T[..., 0]).mean()), disp_err_mean_um=float(Dp.mean()),
                disp_rel_pct=float(100 * Dp.mean() / D[D > 0].mean()), mises_err_mean_MPa=float(np.abs(P[..., 4] - T[..., 4]).mean()),
                maxD_pred=np.linalg.norm(P[..., 1:4], axis=2).max(1).tolist())


# ================= ① MLP =================
def run_mlp():
    m = FullyConnected(in_features=2, out_features=N * 5, layer_size=256, num_layers=4, activation_fn='silu').to(dev)
    x = torch.tensor(cond_feat(tr), device=dev); y = torch.tensor(Fn_[tr].reshape(len(tr), -1), device=dev)
    opt = torch.optim.Adam(m.parameters(), 1e-3); EP = int(6000 * SCALE); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EP)
    for _ in range(EP):
        opt.zero_grad(); l = Fn.mse_loss(m(x), y); l.backward(); opt.step(); sch.step()
    def pred(idx):
        with torch.no_grad():
            return m(torch.tensor(cond_feat(idx), device=dev)).cpu().numpy().reshape(len(idx), N, 5)
    return m, pred


# ================= ② pix2pix（画像どうしの変換） =================
H, W = 24, 48                                            # 高さ21→24（余白）、円周48


def to_img(feat_nodes):                                   # (n, 5040, C) → (n, C*5, 24, 48)  半径5層をチャンネルに
    n, _, C = feat_nodes.shape; img = np.zeros((n, 5, C, H, W), np.float32)
    for k in range(5):
        sel = ir == k
        img[:, k, :, iz[sel], it[sel]] = np.moveaxis(feat_nodes[:, sel, :], 1, 0)
    return img.reshape(n, 5 * C, H, W)


def from_img(img):                                        # (n, 25, 24, 48) → (n, 5040, 5)
    n = img.shape[0]; im = img.reshape(n, 5, 5, H, W); out = np.zeros((n, N, 5), np.float32)
    for k in range(5):
        sel = ir == k
        out[:, sel, :] = np.moveaxis(im[:, k, :, iz[sel], it[sel]], 0, 1)
    return out


def input_img(idx):
    c = cond_feat(idx); n = len(idx)
    static = to_img(np.concatenate([heater[None, :, None], coords[None]], 2))[0]   # (5*5, H, W)
    const = np.broadcast_to(c[:, :, None, None], (n, 2, H, W))
    return np.concatenate([const, np.broadcast_to(static, (n,) + static.shape)], 1).astype(np.float32)


def run_pix2pix():
    xin = input_img(tr); yimg = to_img(Fn_[tr]); mask = torch.tensor(to_img(np.ones((1, N, 5), np.float32))[0] > 0, device=dev)
    m = Pix2Pix(in_channels=xin.shape[1], out_channels=25, dimension=2, conv_layer_size=64, n_downsampling=2, n_upsampling=2, n_blocks=6).to(dev)
    X = torch.tensor(xin, device=dev); Y = torch.tensor(yimg, device=dev)
    opt = torch.optim.Adam(m.parameters(), 2e-4); EP = int(400 * SCALE); B = 16; steps = EP * ((len(tr) + B - 1) // B)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for ep in range(EP):
        perm = torch.randperm(len(tr), device=dev)
        for i in range(0, len(tr), B):
            b = perm[i:i + B]; opt.zero_grad()
            l = (torch.abs(m(X[b]) - Y[b]) * mask).sum() / (mask.sum() * len(b)); l.backward(); opt.step(); sch.step()
    def pred(idx):
        with torch.no_grad():
            out = torch.cat([m(torch.tensor(input_img(idx[i:i + 32]), device=dev)) for i in range(0, len(idx), 32)])
        return from_img(out.cpu().numpy())
    return m, pred


# ================= ③ Transolver（点の集まり） =================
def run_transolver():
    m = Transolver(functional_dim=3, out_dim=5, embedding_dim=4, n_layers=4, n_hidden=128, n_head=8, slice_num=32,
                   unified_pos=False, structured_shape=None, use_te=False).to(dev)
    pos = torch.tensor(coords, device=dev)[None]; hz = torch.tensor(heater, device=dev)[None, :, None]
    def fx(idx):
        c = torch.tensor(cond_feat(idx), device=dev)[:, None, :].expand(-1, N, -1)
        return torch.cat([c, hz.expand(len(idx), -1, -1)], 2)
    Y = torch.tensor(Fn_[tr], device=dev)
    opt = torch.optim.AdamW(m.parameters(), 1e-3); EP = int(200 * SCALE); B = 8; steps = EP * ((len(tr) + B - 1) // B)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=steps)
    for ep in range(EP):
        perm = np.random.permutation(len(tr))
        for i in range(0, len(tr), B):
            b = perm[i:i + B]; opt.zero_grad()
            l = Fn.mse_loss(m(fx(tr[b]), pos.expand(len(b), -1, -1)), Y[b]); l.backward(); opt.step(); sch.step()
    def pred(idx):
        with torch.no_grad():
            return torch.cat([m(fx(idx[i:i + 16]), pos.expand(len(idx[i:i + 16]), -1, -1)) for i in range(0, len(idx), 16)]).cpu().numpy()
    return m, pred


RUN = {'mlp': run_mlp, 'pix2pix': run_pix2pix, 'transolver': run_transolver}
names = sys.argv[1:] or list(RUN)
path = os.path.join(WORK, '23_compare_summary.json' if SCALE == 1 else '23_compare_trial.json')
summary = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
for name in names:
    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); t0 = time.perf_counter()
    model, pred = RUN[name]()
    torch.cuda.synchronize(); ttrain = time.perf_counter() - t0
    res = dict(train_sec=ttrain, peak_mem_GB=torch.cuda.max_memory_allocated() / 1e9, n_param=int(sum(p.numel() for p in model.parameters())))
    for d in TEST:
        idx = np.where(COND[:, 0] == d)[0]
        torch.cuda.synchronize(); t1 = time.perf_counter(); P = pred(idx) * fs + fm; torch.cuda.synchronize()
        sc = evaluate(P, idx); sc['infer_ms_all_121'] = (time.perf_counter() - t1) * 1000
        res[f'D{d}'] = {k: v for k, v in sc.items() if k != 'maxD_pred'}; res[f'D{d}_maxD'] = sc['maxD_pred']
        np.savez(os.path.join(WORK, f'23_pred_{name}_D{d}.npz'), P=P.astype(np.float32))
    summary[name] = res
    json.dump(summary, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{name:10s} 学習 {ttrain:6.0f}秒 メモリ {res["peak_mem_GB"]:.2f}GB 重み {res["n_param"]:,}  '
          f'200秒: 変形 {res["D200"]["disp_rel_pct"]:.2f}%  500秒: 変形 {res["D500"]["disp_rel_pct"]:.2f}%', flush=True)
    del model; torch.cuda.empty_cache()

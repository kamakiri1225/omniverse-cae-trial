# -*- coding: utf-8 -*-
"""
【試験5】いろいろな形で学習し、学習していない形（試験4 の4つ）で答え合わせ：全結合NN・pix2pix・Transolver を比べる

学習データ（18ケース × 121時刻）
  円筒 6ケース（直径 ×1.0・×1.25・×1.5 × 10・20 W、試験3 と同じ）＋ いろいろな形 12ケース（10_run_train_cases.sh）
答え合わせ（学習に入れない）
  角パイプ・六角パイプ・L字ブロック・穴2つの厚板（15 W、試験4 と同じ正解）

どの手法にも同じ情報を入れる（試験4 でずれた原因への対策を入れてある）
  形       : 断面の「中か外か」と表面からの距離（どの形も高さ方向に断面が同じ柱の形）
  ヒーター : 位置と面積
  熱       : 熱量 Q と 熱流束 q＝Q÷ヒーター面積（試験4 では面積を入れていなかった）
  時間     : ON からの経過、OFF からの経過
  変位     : 全体のずれ・傾き（剛体の動き）を除いた「形の変わり方」を学習・評価する（止めた点の違いの影響を消す）

手法ごとのデータの形
  全結合NN   : 入力＝断面のマス目（32×32）の「中か外か」とヒーターの位置を1列に並べたもの＋4つの数
               出力＝3Dのマス目（32×32×高さ12）の温度・変位・応力 → 各形の節点に移して比べる
  pix2pix    : 入力＝断面の画像（中か外か・表面からの距離・ヒーター・座標・条件の4つの数、9色）
               出力＝同じ画像に「高さ12層 × 5項目 ＝ 60色」
  Transolver : 各形の節点（点の集まり）をそのまま。点ごとに 座標・表面からの距離・ヒーターからの距離・ヒーターか・条件

使い方: ../../.venv-ai/bin/python 20_train_compare.py [mlp pix2pix transolver]
        試しに短く: EP_SCALE=0.02 ../../.venv-ai/bin/python 20_train_compare.py
出力  : Omniverse/models/25_<手法>.pt（学習済み）、_work/26_general_summary.json（誤差・時間）、_work/26_pred_<手法>_<形>.npz（予測）
"""
import os, sys, json, time, importlib.util
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as Fn
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
from physicsnemo.models.mlp.fully_connected import FullyConnected
from physicsnemo.models.pix2pix import Pix2Pix
from physicsnemo.models.transolver import Transolver

HERE = Path(__file__).resolve().parent; OMNI = HERE.parent.parent; CAE = OMNI / 'cae_data'; WORK = OMNI / '_work'; MODELS = OMNI / 'models'
dev = 'cuda'; torch.manual_seed(0); np.random.seed(0)
SCALE = float(os.environ.get('EP_SCALE', '1'))
TIMES = np.arange(0, 601, 5); H = 0.1005; HZ0, HZ1 = 0.02525, 0.07525
spec = importlib.util.spec_from_file_location('shapes', HERE / '01_make_shapes.py'); SH = importlib.util.module_from_spec(spec); spec.loader.exec_module(SH)
TEST = list(SH.SHAPES)                     # 試験4 の4つ（学習に入れない）
TRAIN_NEW = list(SH.TRAIN_SHAPES)
Q_TEST = 15.0

# ---------------- 1. 形の情報（断面） ----------------
G = 32; L = 0.064                          # 断面のマス目：±64 mm を 32×32（4 mm 角）
gx = (np.arange(G) + 0.5) / G * 2 * L - L
NZ = 12; gz = (np.arange(NZ) + 0.5) / NZ * H
FINE = 0.0005; fx_ = np.arange(-L, L, FINE) + FINE / 2      # 表面からの距離を求める細かいマス目（0.5 mm）


def inside(parts, x, y):
    """断面の中か外か（x, y は m）。parts は 01_make_shapes.py と同じ書き方（mm）"""
    ins = np.zeros_like(x, bool)
    for op, kind, *a in parts:
        if kind == 'box':
            m = (x >= a[0] / 1e3) & (x <= (a[0] + a[2]) / 1e3) & (y >= a[1] / 1e3) & (y <= (a[1] + a[3]) / 1e3)
        elif kind == 'cyl':
            m = np.hypot(x - a[0] / 1e3, y - a[1] / 1e3) <= a[2] / 1e3
        else:                                                  # 正多角形（平らな面を +X に向けたもの）
            n, ap = (6, a[0]) if kind == 'hex' else (int(a[0]), a[1])
            m = np.all([x * np.cos(2 * np.pi * k / n) + y * np.sin(2 * np.pi * k / n) <= ap / 1e3 for k in range(n)], axis=0)
        ins = (ins | m) if op == 'add' else (ins & ~m)
    return ins


class Case:
    """1ケース分：節点・正解・形の特徴"""
    def __init__(self, name, parts, heater, Q, X, T, U, M, hflag):
        self.name, self.parts, self.Q = name, parts, Q
        self.X, self.hflag = X.astype(np.float32), hflag.astype(bool)
        self.heater = heater                                   # dict(kind='flat', xf, yc, w) / dict(kind='arc', R, half)
        self.area = heater['w'] * (HZ1 - HZ0) if heater['kind'] == 'flat' else 2 * heater['half'] * heater['R'] * (HZ1 - HZ0)
        self.q = Q / self.area / 1e3                          # 熱流束 [kW/m²]
        self.T, self.U, self.M = T.astype(np.float32), U.astype(np.float32), M.astype(np.float32)
        # 断面の「中か外か」と表面からの距離（細かいマス目で求め、粗いマス目・節点に配る）
        XX, YY = np.meshgrid(fx_, fx_, indexing='ij'); occ_f = inside(parts, XX, YY)
        sd_f = (distance_transform_edt(occ_f) - distance_transform_edt(~occ_f)) * FINE      # 中は＋、外は−
        ix = np.clip(((X[:, 0] + L) / FINE).astype(int), 0, len(fx_) - 1); iy = np.clip(((X[:, 1] + L) / FINE).astype(int), 0, len(fx_) - 1)
        self.sdf_node = np.maximum(sd_f[ix, iy], 0).astype(np.float32)
        GX, GY = np.meshgrid(gx, gx, indexing='ij'); self.occ = inside(parts, GX, GY)
        c = ((np.arange(G) + 0.5) * (len(fx_) / G)).astype(int); self.sdf = sd_f[np.ix_(c, c)].astype(np.float32)
        if heater['kind'] == 'flat':
            self.hmask = self.occ & (GX >= heater['xf'] - 0.0045) & (np.abs(GY - heater['yc']) <= heater['w'] / 2 + 1e-9)
            self.hc = np.array([heater['xf'], heater['yc'], 0.05025])
        else:
            r, th = np.hypot(GX, GY), np.arctan2(GY, GX)
            self.hmask = self.occ & (r >= heater['R'] - 0.0045) & (np.abs(th) <= heater['half'])
            self.hc = np.array([heater['R'], 0.0, 0.05025])
        self.dh = np.linalg.norm(X - self.hc, axis=1).astype(np.float32)
        # 3Dマス目の点（中にある点だけ使う）と、節点との対応
        self.gin = np.stack(np.meshgrid(np.arange(G), np.arange(G), np.arange(NZ), indexing='ij'), -1).reshape(-1, 3)
        self.gmask = self.occ[self.gin[:, 0], self.gin[:, 1]]                    # (G*G*NZ,)
        gp = np.stack([gx[self.gin[:, 0]], gx[self.gin[:, 1]], gz[self.gin[:, 2]]], 1)
        # 節点 → マス目（正解をマス目に移す）：マス目の点に近い節点4つの距離の重み付き平均
        d, j = cKDTree(X).query(gp[self.gmask], k=4); w = 1 / np.maximum(d, 1e-6); self.n2g = (j, w / w.sum(1, keepdims=True))
        # マス目 → 節点（予測を節点に戻す）：節点に近い「中の」マス目の点4つ
        d, j = cKDTree(gp[self.gmask]).query(X, k=4); w = 1 / np.maximum(d, 1e-6); self.g2n = (j, w / w.sum(1, keepdims=True))
        # 剛体の動き（平行移動3・回転3）を取り除くための行列
        Xc = X - X.mean(0); A = np.zeros((len(X) * 3, 6))
        for i in range(3): A[i::3, i] = 1
        A[0::3, 4] = Xc[:, 2]; A[0::3, 5] = -Xc[:, 1]; A[1::3, 3] = -Xc[:, 2]; A[1::3, 5] = Xc[:, 0]; A[2::3, 3] = Xc[:, 1]; A[2::3, 4] = -Xc[:, 0]
        self.A, self.Ap = A, np.linalg.pinv(A)
        self.Urel = self.remove_rigid(self.U)

    def remove_rigid(self, U):                             # U: (時刻, 節点, 3) → 全体のずれ・傾きを除いた変位
        u = U.reshape(len(U), -1).T.astype(np.float64); return (u - self.A @ (self.Ap @ u)).T.reshape(U.shape).astype(np.float32)

    def fields(self):                                      # (121, 節点, 5)：温度・変位(剛体除く)・応力
        return np.concatenate([self.T[..., None], self.Urel, self.M[..., None]], 2)

    def to_grid(self, F):                                  # (n, 節点, 5) → (n, G, G, NZ, 5)（外は 0）
        j, w = self.n2g; out = np.zeros((len(F), G * G * NZ, F.shape[2]), np.float32)
        out[:, self.gmask] = (F[:, j] * w[None, :, :, None]).sum(2); return out.reshape(len(F), G, G, NZ, -1)

    def from_grid(self, Gd):                               # (n, G, G, NZ, 5) → (n, 節点, 5)
        j, w = self.g2n; g = Gd.reshape(len(Gd), G * G * NZ, -1)[:, self.gmask]; return (g[:, j] * w[None, :, :, None]).sum(2)


def load_cases():
    cases = {}
    # 円筒6ケース（試験3 のデータ）
    Z = np.load(WORK / '24_shape_dataset.npz'); NM = Z['names']
    for k, (s, q) in {'S100_Q10': (1.0, 10), 'S100_Q20': (1.0, 20), 'S125_Q10': (1.25, 10), 'S125_Q20': (1.25, 20), 'S150_Q10': (1.5, 10), 'S150_Q20': (1.5, 20)}.items():
        X = Z[f'xyz_{k}']; F = Z['F'][NM == k]; Ro, Ri = 0.0375 * s, 0.020 * s; half = 0.050 / Ro
        r, th = np.hypot(X[:, 0], X[:, 1]), np.arctan2(X[:, 1], X[:, 0])
        hf = (np.abs(r - Ro) < 1e-6) & (np.abs(th) <= half + 1e-6) & (X[:, 2] >= HZ0 - 1e-6) & (X[:, 2] <= HZ1 + 1e-6)
        cases[k] = Case(k, [('add', 'cyl', 0, 0, Ro * 1e3), ('cut', 'cyl', 0, 0, Ri * 1e3)], dict(kind='arc', R=Ro, half=half), q,
                        X, F[..., 0], F[..., 1:4], F[..., 4], hf)
    # いろいろな形（学習 12・テスト 4）
    for n in TRAIN_NEW + TEST:
        p = CAE / f'F_{n}' / 'result.npz'
        if not p.exists():
            print('  （まだ計算中のため使わない）', n, flush=True); continue
        R = np.load(p); sp = SH.ALL_SHAPES[n]
        cases[n] = Case(n, sp['parts'], dict(kind='flat', xf=sp['heater_face_x'] / 1e3, yc=sp['heater_yc'] / 1e3, w=sp['heater_w'] / 1e3),
                        sp.get('Q', Q_TEST), R['X'], R['T'], R['U'], R['M'], R['heater'])
    return cases


def cond(c, t):                                           # 4つの数：熱量・熱流束・ON 経過・OFF 後
    return np.array([c.Q / 30, c.q / 15, min(t, 300) / 300, max(t - 300, 0) / 300], np.float32)


# ---------------- 2. 評価 ----------------
def evaluate(c, P):
    T = c.fields(); D = np.linalg.norm(T[..., 1:4], axis=2); dE = np.linalg.norm(P[..., 1:4] - T[..., 1:4], axis=2)
    pr = int(np.argmin(np.linalg.norm(c.X - c.hc, axis=1)))
    return dict(T_err_mean_K=float(np.abs(P[..., 0] - T[..., 0]).mean()), disp_rel_pct=float(100 * dE.mean() / D[D > 0].mean()),
                disp_err_mean_um=float(dE.mean()), mises_err_mean_MPa=float(np.abs(P[..., 4] - T[..., 4]).mean()),
                curves=dict(maxT_true=T[..., 0].max(1).tolist(), maxT_pred=P[..., 0].max(1).tolist(),
                            maxD_true=D.max(1).tolist(), maxD_pred=np.linalg.norm(P[..., 1:4], axis=2).max(1).tolist(),
                            maxM_true=T[..., 4].max(1).tolist(), maxM_pred=P[..., 4].max(1).tolist(),
                            probeT_true=T[:, pr, 0].tolist(), probeT_pred=P[:, pr, 0].tolist()))


# ---------------- 3. 手法 ----------------
def run_mlp(cases, tr, fm, fs):
    """全結合NN：断面のマス目（中か外か・ヒーター）＋4つの数 → 3Dマス目の値"""
    def xin(c, ts):
        s = np.concatenate([c.occ.ravel(), c.hmask.ravel()]).astype(np.float32)
        return np.stack([np.concatenate([s, cond(c, t)]) for t in ts])
    X = np.concatenate([xin(cases[k], TIMES) for k in tr]); Y = np.concatenate([((cases[k].to_grid(cases[k].fields()) - fm) / fs).reshape(len(TIMES), -1) for k in tr])
    Mk = np.concatenate([np.repeat(cases[k].gmask.reshape(G, G, NZ)[None, ..., None], 5, -1).reshape(1, -1).repeat(len(TIMES), 0) for k in tr]).astype(np.float32)
    m = FullyConnected(in_features=X.shape[1], out_features=Y.shape[1], layer_size=512, num_layers=4, activation_fn='silu').to(dev)
    X, Y, Mk = (torch.tensor(a, device=dev) for a in (X, Y, Mk))
    EP = max(1, int(3000 * SCALE)); B = 256; opt = torch.optim.Adam(m.parameters(), 1e-3); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EP)
    for _ in range(EP):
        perm = torch.randperm(len(X), device=dev)
        for i in range(0, len(X), B):
            b = perm[i:i + B]; opt.zero_grad(); ((m(X[b]) - Y[b]) ** 2 * Mk[b]).sum().div(Mk[b].sum()).backward(); opt.step()
        sch.step()
    def pred(c):
        with torch.no_grad():
            g = m(torch.tensor(xin(c, TIMES), device=dev)).cpu().numpy().reshape(len(TIMES), G, G, NZ, 5) * fs + fm
        return c.from_grid(g)
    return m, pred


def img_in(c, ts):
    """pix2pix の入力画像（9色）：中か外か・表面からの距離・ヒーター・x・y・4つの数"""
    GX, GY = np.meshgrid(gx / L, gx / L, indexing='ij')
    st = np.stack([c.occ, c.sdf / 0.02, c.hmask, GX, GY]).astype(np.float32)
    return np.stack([np.concatenate([st, np.broadcast_to(cond(c, t)[:, None, None], (4, G, G))]) for t in ts]).astype(np.float32)


def run_pix2pix(cases, tr, fm, fs):
    X = np.concatenate([img_in(cases[k], TIMES) for k in tr])
    Y = np.concatenate([((cases[k].to_grid(cases[k].fields()) - fm) / fs).transpose(0, 3, 4, 1, 2).reshape(len(TIMES), NZ * 5, G, G) for k in tr])
    Mk = np.concatenate([np.broadcast_to(cases[k].occ[None, None], (len(TIMES), NZ * 5, G, G)) for k in tr]).astype(np.float32)
    m = Pix2Pix(in_channels=9, out_channels=NZ * 5, dimension=2, conv_layer_size=64, n_downsampling=2, n_upsampling=2, n_blocks=6).to(dev)
    X, Y, Mk = (torch.tensor(np.ascontiguousarray(a), device=dev) for a in (X, Y, Mk))
    EP = max(1, int(150 * SCALE)); B = 16; steps = EP * ((len(X) + B - 1) // B)
    opt = torch.optim.Adam(m.parameters(), 2e-4); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for _ in range(EP):
        perm = torch.randperm(len(X), device=dev)
        for i in range(0, len(X), B):
            b = perm[i:i + B]; opt.zero_grad(); ((m(X[b]) - Y[b]).abs() * Mk[b]).sum().div(Mk[b].sum()).backward(); opt.step(); sch.step()
    def pred(c):
        with torch.no_grad():
            o = torch.cat([m(torch.tensor(img_in(c, TIMES[i:i + 32]), device=dev)) for i in range(0, len(TIMES), 32)]).cpu().numpy()
        g = o.reshape(len(TIMES), NZ, 5, G, G).transpose(0, 3, 4, 1, 2) * fs + fm
        return c.from_grid(g)
    return m, pred


def pt_feats(c, ts):
    """Transolver：点の位置（4つ：x・y・高さ・表面からの距離）と点ごとの特徴（6つ：ヒーターか・ヒーターからの距離・熱量・熱流束・ON 経過・OFF 後）"""
    X = c.X; pos = np.stack([X[:, 0] / 0.1, X[:, 1] / 0.1, X[:, 2] / H * 2 - 1, c.sdf_node / 0.02], 1).astype(np.float32)
    st = np.stack([c.hflag.astype(np.float32), c.dh / 0.1, np.full(len(X), c.Q / 30, np.float32), np.full(len(X), c.q / 15, np.float32)], 1)
    fx = np.stack([np.concatenate([st, np.broadcast_to(cond(c, t)[2:], (len(X), 2))], 1) for t in ts]).astype(np.float32)
    return pos, fx


def run_transolver(cases, tr, fm, fs, NS=4096):
    m = Transolver(functional_dim=6, out_dim=5, embedding_dim=4, n_layers=4, n_hidden=128, n_head=8, slice_num=32,
                   unified_pos=False, structured_shape=None, use_te=False).to(dev)
    data = {k: (pt_feats(cases[k], TIMES), (cases[k].fields() - fm) / fs) for k in tr}
    EP = max(1, int(60 * SCALE)); B = 8; items = [(k, i) for k in tr for i in range(len(TIMES))]; steps = EP * ((len(items) + B - 1) // B)
    opt = torch.optim.AdamW(m.parameters(), 1e-3); sch = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=steps)
    for _ in range(EP):
        np.random.shuffle(items)
        for i in range(0, len(items), B):
            P_, F_, Y_ = [], [], []
            for k, ti in items[i:i + B]:                   # 各ケースから点を NS 個ずつ選ぶ（点の数が形ごとに違うため）
                (pos, fx), Yk = data[k]; sel = np.random.choice(len(pos), NS, replace=len(pos) < NS)
                P_.append(pos[sel]); F_.append(fx[ti, sel]); Y_.append(Yk[ti, sel])
            opt.zero_grad(); out = m(torch.tensor(np.stack(F_), device=dev), torch.tensor(np.stack(P_), device=dev))
            Fn.mse_loss(out, torch.tensor(np.stack(Y_), device=dev)).backward(); opt.step(); sch.step()
    def pred(c):
        pos, fx = pt_feats(c, TIMES); p = torch.tensor(pos, device=dev)[None]; out = []
        with torch.no_grad():
            for i in range(0, len(TIMES), 8):
                f = torch.tensor(fx[i:i + 8], device=dev); out.append(m(f, p.expand(len(f), -1, -1)))
        return torch.cat(out).cpu().numpy() * fs + fm
    return m, pred


RUN = {'mlp': run_mlp, 'pix2pix': run_pix2pix, 'transolver': run_transolver}

if __name__ == '__main__':
    t0 = time.perf_counter(); cases = load_cases()
    tr = [k for k in cases if k not in TEST]; te = [k for k in TEST if k in cases]
    print(f'学習 {len(tr)} ケース：{tr}\n答え合わせ {len(te)} ケース：{te}（読み込み {time.perf_counter()-t0:.0f} 秒）', flush=True)
    allF = np.concatenate([cases[k].fields().reshape(-1, 5) for k in tr]); fm, fs = allF.mean(0), allF.std(0) + 1e-8
    path = WORK / ('26_general_summary.json' if SCALE == 1 else '26_general_trial.json')
    summary = json.load(open(path, encoding='utf-8')) if path.exists() else {}
    summary['_info'] = dict(train=tr, test=te, grid=f'{G}x{G}x{NZ}', note='変位は剛体の動きを除いた値で評価')
    # マス目を経由するだけで出る誤差（全結合NN・pix2pix の下限の目安）
    summary['grid_floor'] = {k: {kk: vv for kk, vv in evaluate(cases[k], cases[k].from_grid(cases[k].to_grid(cases[k].fields()))).items() if kk != 'curves'} for k in te}
    for name in (sys.argv[1:] or list(RUN)):
        torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); t1 = time.perf_counter()
        model, pred = RUN[name](cases, tr, fm, fs); torch.cuda.synchronize(); ttrain = time.perf_counter() - t1
        res = dict(train_sec=ttrain, peak_mem_GB=torch.cuda.max_memory_allocated() / 1e9, n_param=int(sum(p.numel() for p in model.parameters())))
        model.eval()
        for k in te:
            pred(cases[k]); torch.cuda.synchronize(); t2 = time.perf_counter(); P = pred(cases[k]); torch.cuda.synchronize()
            r = evaluate(cases[k], P); r['infer_ms_121'] = (time.perf_counter() - t2) * 1000; res[k] = r
            np.savez(WORK / f'26_pred_{name}_{k}.npz', P=P.astype(np.float32))
        if SCALE == 1:
            MODELS.mkdir(exist_ok=True)
            torch.save(dict(state_dict=model.state_dict(), fm=fm, fs=fs, method=name, train_cases=tr, grid=(G, NZ, L)), MODELS / f'25_{name}.pt')
        summary[name] = res; json.dump(summary, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f"{name:10s} 学習 {ttrain/60:5.1f} 分  メモリ {res['peak_mem_GB']:.2f} GB  " +
              '  '.join(f"{k}: 温度 {res[k]['T_err_mean_K']:.2f}K 変形 {res[k]['disp_rel_pct']:.0f}% 予測 {res[k]['infer_ms_121']:.0f}ms" for k in te), flush=True)
        del model; torch.cuda.empty_cache()

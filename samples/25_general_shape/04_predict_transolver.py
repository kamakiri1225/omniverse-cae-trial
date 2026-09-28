# -*- coding: utf-8 -*-
"""
【試験4-④】学習済みの Transolver（試験3 で円筒だけを学習したもの）を、まったく違う形にそのまま使って答え合わせ

  AI は一切学習し直さない。24c で保存した重み（Omniverse/models/24_transolver.pt）を読み、
  学習のときとまったく同じ前処理で入力を作り、予測する。
    点の座標 pos = (x/0.1, y/0.1, z/0.1*2-1, (r-0.0375)/0.05)   r は z 軸からの距離
    点の特徴 fx  = (Q/30, ON 経過/300, OFF 後/300, ヒーターの節点なら 1)
    出力       = 温度 ℃・変位 µm (x,y,z)・ミーゼス応力 MPa（学習データの平均・ばらつきで元に戻す）
  正解は 03 の FrontISTR の結果（result.npz）。

  推論時間は「入力を作る前処理＋予測＋GPU から結果を取り出す」まで、0〜600 秒の121時刻ぶんを測る（最初に1回空回しをしてから）。
  比べる相手：OpenFOAM（02）と FrontISTR（03）で同じ121時刻を計算した時間。

使い方: ../../.venv-ai/bin/python 04_predict_transolver.py [形の名前 ...]
出力  : _work/25_general_summary.json、_work/25_pred_transolver_<形>.npz
"""
import os, sys, json, time, re
from pathlib import Path
import numpy as np
import torch
from physicsnemo.models.transolver import Transolver

HERE = Path(__file__).resolve().parent; WORK = HERE.parent.parent / '_work'; ROOT = Path(__file__).resolve().parents[2] / 'cae_data'
SHAPES = ['square_pipe', 'hex_pipe', 'L_block', 'plate_2holes']
Q = 15.0; dev = 'cuda'

ck = torch.load(HERE.parent.parent / 'models' / '24_transolver.pt', map_location=dev, weights_only=False)
m = Transolver(functional_dim=4, out_dim=5, embedding_dim=4, n_layers=4, n_hidden=128, n_head=8, slice_num=32,
               unified_pos=False, structured_shape=None, use_te=False).to(dev)
m.load_state_dict(ck['state_dict']); m.eval()
fm, fs = ck['fm'], ck['fs']


def features(X, heater, times):
    """学習（24c の geo・cond）とまったく同じ前処理"""
    r = np.hypot(X[:, 0], X[:, 1])
    pos = np.stack([X[:, 0] / 0.1, X[:, 1] / 0.1, X[:, 2] / 0.1 * 2 - 1, (r - 0.0375) / 0.05], 1).astype(np.float32)
    c = np.array([[Q / 30.0, min(t, 300) / 300.0, max(t - 300, 0) / 300.0] for t in times], np.float32)
    fx = np.concatenate([np.broadcast_to(c[:, None, :], (len(times), len(X), 3)),
                         np.broadcast_to(heater.astype(np.float32)[None, :, None], (len(times), len(X), 1))], 2)
    return torch.tensor(pos, device=dev), torch.tensor(np.ascontiguousarray(fx), device=dev)


def predict(X, heater, times, B=8):
    pos, fx = features(X, heater, times); out = []
    with torch.no_grad():
        for i in range(0, len(times), B):
            b = fx[i:i + B]; out.append(m(b, pos[None].expand(len(b), -1, -1)))
    return torch.cat(out).cpu().numpy() * fs + fm


def of_seconds(case):
    """OpenFOAM の計算時間（log の最後の ClockTime）"""
    t = re.findall(r'ClockTime = (\d+)', (ROOT / case / 'log.chtMultiRegionFoam').read_text())
    return float(t[-1]) if t else None


summary = {}
p = WORK / '25_general_summary.json'
if p.exists():
    summary = json.load(open(p, encoding='utf-8'))
for name in (sys.argv[1:] or SHAPES):
    R = np.load(ROOT / f'F_{name}' / 'result.npz'); times = list(R['times']); X, heater = R['X'], R['heater'].astype(bool)
    T = np.concatenate([R['T'][..., None], R['U'], R['M'][..., None]], 2)       # 正解 (121, 節点, 5)
    predict(X, heater, times[:8]); torch.cuda.synchronize()                       # 空回し
    t0 = time.perf_counter(); P = predict(X, heater, times); torch.cuda.synchronize(); ti = time.perf_counter() - t0
    D = np.linalg.norm(T[..., 1:4], axis=2); dE = np.linalg.norm(P[..., 1:4] - T[..., 1:4], axis=2)
    info = json.load(open(ROOT / 'shapes' / name / 'info.json', encoding='utf-8'))
    fi = json.load(open(ROOT / f'F_{name}' / 'info.json', encoding='utf-8'))
    # ヒーター中央の点（ヒーター面の中心に最も近い節点）：温度と、面に垂直（+X）な変形
    c = np.array([info['heater_face_x_mm'], info['heater_yc_mm'], 50.25]) / 1000; probe = int(np.argmin(np.linalg.norm(X - c, axis=1)))
    res = dict(label=info['label'], n_nodes=int(len(X)), infer_ms_121=ti * 1000,
               of_sec=of_seconds(f'G_{name}'), fistr_sec=fi['fistr_sec'],
               T_err_mean_K=float(np.abs(P[..., 0] - T[..., 0]).mean()), disp_err_mean_um=float(dE.mean()),
               disp_rel_pct=float(100 * dE.mean() / D[D > 0].mean()), mises_err_mean_MPa=float(np.abs(P[..., 4] - T[..., 4]).mean()),
               maxT_err_pct=float(100 * abs(P[..., 0].max() - T[..., 0].max()) / (T[..., 0].max() - 20)),
               curves=dict(maxT_true=T[..., 0].max(1).tolist(), maxT_pred=P[..., 0].max(1).tolist(),
                           maxD_true=D.max(1).tolist(), maxD_pred=np.linalg.norm(P[..., 1:4], axis=2).max(1).tolist(),
                           maxM_true=T[..., 4].max(1).tolist(), maxM_pred=P[..., 4].max(1).tolist(),
                           probeT_true=T[:, probe, 0].tolist(), probeT_pred=P[:, probe, 0].tolist(),
                           probeUx_true=T[:, probe, 1].tolist(), probeUx_pred=P[:, probe, 1].tolist()))
    summary[name] = res
    np.savez(WORK / f'25_pred_transolver_{name}.npz', P=P.astype(np.float32))
    json.dump(summary, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{name:13s} 節点 {len(X):6d}  推論(121時刻) {ti*1000:7.1f} ms  温度誤差 {res['T_err_mean_K']:.2f} K  "
          f"変形誤差 {res['disp_rel_pct']:.1f}%  応力誤差 {res['mises_err_mean_MPa']:.3f} MPa  "
          f"計算時間 OpenFOAM {res['of_sec']} 秒 + FrontISTR {res['fistr_sec']:.0f} 秒", flush=True)

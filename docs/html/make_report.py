# -*- coding: utf-8 -*-
"""Omniverse 試行報告（会社向け）を 1ファイルの HTML にする（画像は埋め込み）
主役：「Omniverse を使うと何がうれしいか」。やったことは、その証拠として示す。
実行: cd docs/html && ../../.venv/bin/python make_report.py
出力: docs/Omniverse試行報告.html（ダブルクリックで開ける）
"""
import base64
import io
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, '..', 'img')
WORK = os.path.join(HERE, '..', '..', '_work')
LIGHT = os.environ.get('LIGHT') == '1'     # LIGHT=1：メール用の軽量版（画像を幅 1000px の JPEG、アニメを幅 640px・コマ半分）
OUT = os.path.join(HERE, '..', 'Omniverse試行報告_軽量版.html' if LIGHT else 'Omniverse試行報告.html')


def uri(name, width=1500, crop=None, fmt='PNG'):
    if LIGHT:
        width, fmt = min(width, 1000), 'JPEG'
    path = os.path.join(WORK, name[2:]) if name.startswith('w:') else os.path.join(IMG, name)
    im = Image.open(path).convert('RGB')
    if crop:
        im = im.crop(crop)
    if im.width > width:
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, fmt, **({'quality': 85} if fmt == 'JPEG' else {'optimize': True}))
    return f'data:image/{fmt.lower()};base64,' + base64.b64encode(buf.getvalue()).decode()


def gif_palette():
    """GIF 用の色の表（256色まで）：温度（turbo）・変形（viridis）のカラーマップ、灰色、手法の色、背景色。
    自動で色を選ぶと、少ない面積の色（手法の線の色）が消えるので、使う色をこちらで決める"""
    import matplotlib, numpy as np
    cols = []
    for cm, n in (('turbo', 56), ('viridis', 40)):
        cols += [tuple(int(255 * v) for v in matplotlib.colormaps[cm](i / (n - 1))[:3]) for i in range(n)]
    cols += [(g, g, g) for g in np.linspace(0, 255, 20).astype(int)]
    for hx in ('#4a525a', '#c4471d', '#6a3fa0', '#2c7a4c', '#fff3e0', '#fbe3c6', '#e8e0f0', '#dbeee2', '#f6d3c7'):
        cols.append(tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)))
    p = Image.new('P', (1, 1)); flat = [c for rgb in cols for c in rgb]; p.putpalette(flat + [0] * (768 - len(flat)))
    return p


def gif_uri(name, width=1000):
    """アニメーション GIF を動くまま埋め込む（uri() は PNG に変換するので動きが消える）。幅を縮め、色の数を決めて軽くする（1本 約2MB）"""
    from PIL import ImageSequence
    im = Image.open(os.path.join(IMG, name)); dur = im.info.get('duration', 170); pal = gif_palette()
    h = int(im.height * width / im.width)
    step = 2 if LIGHT else 1
    if LIGHT:
        width = 640; h = int(im.height * width / im.width)
    frames = [f.convert('RGB').resize((width, h), Image.LANCZOS).quantize(palette=pal, dither=Image.Dither.NONE) for f in [g.copy() for g in ImageSequence.Iterator(im)][::step]]   # copy()：1コマずつ写しを取る（取らないと全部最後のコマになる）
    buf = io.BytesIO(); frames[0].save(buf, 'GIF', save_all=True, append_images=frames[1:], duration=dur * step, loop=0, optimize=True)
    return 'data:image/gif;base64,' + base64.b64encode(buf.getvalue()).decode()


def anim(name, alt, cap, width=1000):
    if not os.path.exists(os.path.join(IMG, name)):
        return ''
    return f'<figure><img src="{gif_uri(name, width)}" alt="{alt}"><figcaption>{cap}</figcaption></figure>'


def fig(name, alt, cap, width=1500):
    return f'<figure><img src="{uri(name, width)}" alt="{alt}" loading="lazy"><figcaption>{cap}</figcaption></figure>'


CSS = r"""
:root{
  --paper:#f4f6f7; --panel:#ffffff; --ink:#17222c; --sub:#51606d; --line:#d6dde3;
  --steel:#245b85; --steelsoft:#e4eef6; --heat:#c4471d; --heatsoft:#fbeae3;
  --ok:#2c7a4c; --oksoft:#e2f1e7; --warn:#8f6400; --warnsoft:#faf0d5; --code:#edf1f4;
  color-scheme: light;
}
@media (prefers-color-scheme: dark){ :root:not([data-theme="light"]){
  --paper:#10161c; --panel:#17202a; --ink:#e3e9ee; --sub:#a3b0bc; --line:#2c3945;
  --steel:#82b4dc; --steelsoft:#1a2a38; --heat:#f07b4b; --heatsoft:#3a231a;
  --ok:#6fcf97; --oksoft:#16301f; --warn:#e3b341; --warnsoft:#33290f; --code:#1e2933; color-scheme: dark; } }
:root[data-theme="dark"]{
  --paper:#10161c; --panel:#17202a; --ink:#e3e9ee; --sub:#a3b0bc; --line:#2c3945;
  --steel:#82b4dc; --steelsoft:#1a2a38; --heat:#f07b4b; --heatsoft:#3a231a;
  --ok:#6fcf97; --oksoft:#16301f; --warn:#e3b341; --warnsoft:#33290f; --code:#1e2933; color-scheme: dark; }
*{box-sizing:border-box}
/* 日本語を文節で折り返し、行末に1〜2文字だけ残るのを避ける */
body,p,li,td,th,figcaption,h1,h2,h3,.t,.s{word-break:auto-phrase;text-wrap:pretty}
h1,h2,h3{text-wrap:balance}
.nw{white-space:nowrap}
h1 .l{display:inline-block}
html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);
  font-family:"BIZ UDPGothic","Hiragino Sans","Yu Gothic UI","Meiryo",sans-serif;
  font-size:16px;line-height:1.8;padding-inline:16px;padding-block:0 64px}
.wrap{max-width:1000px;margin:0 auto}
h1,h2,h3{font-family:"Zen Kaku Gothic New","BIZ UDPGothic","Meiryo",sans-serif;text-wrap:balance;line-height:1.35}
p,li{max-width:70ch}
a{color:var(--steel)} a:focus-visible,input:focus-visible{outline:2px solid var(--steel);outline-offset:2px}
.mono{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
header.hero{padding-block:44px 28px}
.eyebrow{font-size:.8rem;letter-spacing:.12em;color:var(--sub)}
h1{font-size:clamp(1.7rem,4.6vw,2.7rem);font-weight:900;margin:.35em 0 .35em}
h1 em{font-style:normal;color:var(--steel)}
.thesis{font-size:1.12rem;max-width:62ch}
.turbo{height:6px;border-radius:3px;margin-block:18px 6px;max-width:360px;
  background:linear-gradient(90deg,#30123b,#4662d7,#36aaf9,#1ae4b6,#72fe5e,#c8ef34,#faba39,#f66b19,#ca2a04,#7a0403)}
.meta{color:var(--sub);font-size:.88rem}
.bene{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-block:22px 8px}
.bene a{display:block;text-decoration:none;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
.bene a:hover,.bene a:focus-visible{border-color:var(--steel)}
.bene .k{font-size:.78rem;letter-spacing:.08em;color:var(--steel)}
.bene .t{font-weight:700;font-size:1.02rem;line-height:1.5;margin-top:4px}
.bene .s{font-size:.85rem;color:var(--sub);line-height:1.55;margin-top:6px}
section{padding-block:40px 12px;border-top:1px solid var(--line)}
h2{font-size:1.6rem;margin:0 0 .5em}
h2 .k{display:block;font-size:.8rem;letter-spacing:.1em;color:var(--steel);font-weight:700;margin-bottom:4px}
h3{font-size:1.12rem;margin:1.4em 0 .4em}
.ba{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:stretch;margin-block:14px 18px}
.ba>div{border-radius:8px;padding:12px 14px;font-size:.95rem;line-height:1.65}
.ba .b{background:var(--heatsoft);border:1px solid var(--heat)}
.ba .a{background:var(--steelsoft);border:1px solid var(--steel)}
.ba .lab{display:block;font-size:.75rem;letter-spacing:.1em;font-weight:700;margin-bottom:2px}
.ba .b .lab{color:var(--heat)} .ba .a .lab{color:var(--steel)}
.ba .arr{align-self:center;color:var(--steel);font-size:1.4rem;padding:0}
@media (max-width:640px){ .ba{grid-template-columns:1fr} .ba .arr{transform:rotate(90deg);justify-self:center} }
.proof{border-left:3px solid var(--ok);padding:2px 0 2px 14px;margin-block:10px 4px}
.proof .lab{font-size:.75rem;letter-spacing:.1em;font-weight:700;color:var(--ok)}
.proof p{margin:.2em 0 .4em}
.who{font-size:.9rem;color:var(--sub)}
.who b{color:var(--ink)}
figure{margin:14px 0 22px}
figure img{display:block;width:100%;max-width:100%;height:auto;border-radius:6px;border:1px solid var(--line);background:#fff}
figcaption{font-size:.85rem;color:var(--sub);margin-top:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media (max-width:760px){ .two{grid-template-columns:1fr} }
.demo{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px;margin-block:16px 22px}
.demo img{display:block;width:100%;max-width:100%;height:auto;border-radius:6px;background:#9a9a9a}
.ctrl{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin-top:12px}
.ctrl input[type=range]{flex:1 1 260px;accent-color:var(--heat)}
.ctrl .now{font-size:1.2rem;font-weight:600;min-width:6.5em}
.ctrl .state{font-size:.95rem;flex:1 1 100%}
.heater{display:inline-block;font-size:.75rem;padding:1px 8px;border-radius:999px;margin-left:8px;vertical-align:2px}
.on{background:var(--heatsoft);color:var(--heat)} .off{background:var(--code);color:var(--sub)}
.cbar{display:grid;grid-template-columns:auto 1fr auto;gap:8px;align-items:center;font-size:.78rem;color:var(--sub);margin-top:10px;max-width:420px}
.cbar i{height:8px;border-radius:4px;background:linear-gradient(90deg,#30123b,#4662d7,#36aaf9,#1ae4b6,#72fe5e,#c8ef34,#faba39,#f66b19,#ca2a04,#7a0403)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-block:12px 16px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.kpi .v{font-size:1.35rem;font-weight:600;color:var(--heat)}
.kpi .l{font-size:.8rem;color:var(--sub);line-height:1.5}
.tw{overflow-x:auto;margin-block:12px 20px}
table{border-collapse:collapse;width:100%;min-width:600px;background:var(--panel);font-size:.92rem}
th,td{border:1px solid var(--line);padding:8px 10px;vertical-align:top;text-align:left;line-height:1.6}
th{background:var(--code)}
.tag{display:inline-block;font-size:.72rem;padding:0 7px;border-radius:999px;white-space:nowrap}
.t-ok{background:var(--oksoft);color:var(--ok)} .t-part{background:var(--warnsoft);color:var(--warn)}
.steps{list-style:none;padding:0;margin:14px 0;display:grid;gap:10px}
.steps li{max-width:none;display:grid;grid-template-columns:2.2em 1fr;gap:10px;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.steps .n{font-weight:600;color:var(--steel)}
.steps .r{font-size:.88rem;color:var(--sub)}
.note{background:var(--warnsoft);border:1px solid var(--warn);border-radius:8px;padding:10px 14px;font-size:.92rem;margin-block:14px}
.key{background:#245b85;color:#fff;border-radius:10px;padding:18px 22px;margin-block:18px}
.key h3{margin:0 0 .4em;font-size:1.3rem;color:#fff}
.key p{margin:.3em 0;max-width:none}
.key ul{margin:.4em 0 0;padding-left:1.2em}
.key li{max-width:none}
.ask{background:var(--steelsoft);border:1px solid var(--steel);border-radius:8px;padding:14px 18px;margin-block:16px}
.ask h3{margin-top:0}
footer{padding-block:28px;color:var(--sub);font-size:.82rem;border-top:1px solid var(--line)}
@media (max-width:560px){ body{font-size:15px} h2{font-size:1.35rem} }
@media (prefers-reduced-motion:reduce){ html{scroll-behavior:auto} }
"""


def ba(before, after):
    return (f'<div class="ba"><div class="b"><span class="lab">今</span>{before}</div>'
            f'<div class="arr" aria-hidden="true">→</div>'
            f'<div class="a"><span class="lab">Omniverse を使うと</span>{after}</div></div>')


def make_pnemo():
    """PhysicsNeMo の節。21c の結果（_work/21_condition_surrogate_summary.json）があれば数字を自動で入れる"""
    import json
    js = os.path.join(WORK, '21_condition_surrogate_summary.json')
    R = json.load(open(js, encoding='utf-8')) if os.path.exists(js) else None
    intro = ('<h3>PhysicsNeMo：条件を変えた解析から AI 代理モデルを作ってみた</h3>'
             '<p><b>AI 代理モデル</b>は、過去の計算結果から「条件がこうなら、温度・変形・応力はこうなる」という答えの出し方を AI に覚えさせ、'
             '計算ソフトの代わりに一瞬で答えさせるものです。<b>ヒーターの強さを変えた6条件</b>を実際に計算し、4条件で学習、残り2条件（学習していない条件）で当たるかを確かめました。</p>'
             + fig("29_AI代理モデルのしくみ.png", "AI代理モデルのしくみ",
                   "上：今は条件が変わるたびに計算する。下：AI 代理モデルは、過去の結果で一度学習すれば、あとは一瞬で答える。")
             + '<h3>どういう学習をさせたか</h3>'
             + fig("30_どういう学習をさせたか.png", "どういう学習をさせたか",
                   "① 条件（ヒーター 5〜30 W）ごとに OpenFOAM（温度）→ FrontISTR（変形・応力）を実際に計算。② AI には「ヒーターの強さと経過時間 → 全節点の温度・変形・応力」を覚えさせる。③ 5・10・20・25 W で学習し、15 W（範囲の中）と 30 W（範囲の外）で答え合わせ。"))
    if R is None:
        return dict(tag='<span class="tag t-part">計算中</span>', one='ヒーターの強さを変えた6条件で学習・検証中', block=intro)
    q15, q30 = R['Q15'], R['Q30']
    settings = ('<div class="tw"><table><thead><tr><th>項目</th><th>内容</th></tr></thead><tbody>'
                '<tr><td>学習データ</td><td>ヒーター 5・10・20・25 W × 0〜600秒（5秒おき121時刻）＝ ' + f"{R['n_train']}" + ' 組。各組は OpenFOAM → FrontISTR で実際に計算した結果</td></tr>'
                '<tr><td>入力</td><td>3つの数：ヒーターの強さ、ヒーター ON の経過時間、OFF 後の経過時間</td></tr>'
                '<tr><td>出力</td><td>全 5,040 節点の温度・変位（x・y・z）・応力 ＝ 25,200 個の数</td></tr>'
                '<tr><td>手法</td><td>PhysicsNeMo の全結合ニューラルネットワーク（隠れ層 4 層 × 256、重み ' + f"{R['n_param']/1e6:.1f}" + ' 百万個）。誤差の2乗平均を小さくするよう ' + f"{R['epochs']:,}" + ' 回くり返し学習</td></tr>'
                '<tr><td>かかった時間</td><td>学習データの計算：OpenFOAM 1条件 約1時間 ＋ FrontISTR 121回（1回 約1.4秒）／AI の学習：<b>' + f"{R['train_sec']:.0f}" + ' 秒</b>（GPU：Quadro RTX 4000）／AI の予測：<b>121時刻ぶんを ' + f"{q15['infer_ms_all_121']:.1f}" + ' ms</b></td></tr>'
                '</tbody></table></div>')

    def row(name, d):
        return f"<tr><td>{name}</td><td class=\"num\">{d['T_err_mean_K']:.2f} ℃</td><td class=\"num\">{d['disp_err_mean_um']:.2f} µm（{d['disp_rel_pct']:.1f}%）</td><td class=\"num\">{d['mises_err_mean_MPa']:.3f} MPa</td></tr>"
    result = ('<h3>答え合わせ（学習していない条件）</h3>'
              + fig("31_条件違いの学習_答え合わせ.png", "条件違いで学習したAIの答え合わせ",
                    "灰色の太線＝その条件を実際に計算した正解、赤×＝ AI の予測、薄い線＝学習に使った4条件。上段 15 W（学習した範囲の中）、下段 30 W（範囲の外）。")
              + '<div class="tw"><table><thead><tr><th>条件</th><th>温度の誤差（平均）</th><th>変形の誤差（平均）</th><th>応力の誤差（平均）</th></tr></thead><tbody>'
              + row('15 W・AI', q15) + row('15 W・直線でつないだだけ（10 W と 20 W の平均）', q15['baseline'])
              + row('30 W・AI', q30) + row('30 W・直線で延ばしただけ（20 W→25 W の延長）', q30['baseline'])
              + '</tbody></table></div>'
              + '<p class="who">「直線でつないだだけ」は AI を使わない簡単なやり方で、AI の良し悪しを測るものさし。</p>')
    omni = (fig("32_条件違いのAI予測をOmniverseで比べる.png", "条件違いのAI予測と計算をOmniverseで比べる",
                "Omniverse で、学習していない条件の 300 秒（最も熱い時刻）を、計算（左）と AI の予測（右）で並べたもの。色＝温度、形＝変形（500倍）。")
            if os.path.exists(os.path.join(IMG, '32_条件違いのAI予測をOmniverseで比べる.png')) else '')
    import json as _js
    _cp = os.path.join(WORK, '23_compare_summary.json')
    CMP = _js.load(open(_cp, encoding='utf-8')) if os.path.exists(_cp) else None
    compare = ''
    if CMP:
        def crow(k, n, shape):
            c = CMP[k]; return f"<tr><td>{n}</td><td>{shape}</td><td class=\"num\">{c['train_sec']/60:.1f} 分</td><td class=\"num\">{c['peak_mem_GB']:.1f} GB</td><td class=\"num\">{c['D200']['disp_rel_pct']:.2f}%</td><td class=\"num\">{c['D500']['disp_rel_pct']:.2f}%</td></tr>"
        compare = ('<h3>同じ問題で3手法を競わせた（ON 時間を変える問題）</h3>'
                   '<p>全結合NN・pix2pix・Transolver に、同じ情報（ON 時間・時刻・部品の形とヒーターの位置）を入れ、同じ条件で学習・答え合わせをしました。pix2pix は円筒を円周×高さの画像に開いて、画像どうしの変換として学習させています（判定器は使わず誤差だけで学習）。Transolver は 5,040 節点の座標をそのまま使いました。</p>'
                   + fig('35_3手法の比較_答え合わせ.png', '3手法の答え合わせ', '灰色の太線＝正解、各印＝それぞれの AI の予測。左 ON 200 秒（学習範囲の中）、右 ON 500 秒（外）。')
                   + fig('36_3手法の比較_誤差と時間とメモリ.png', '3手法の誤差と学習時間とGPUメモリ', 'どれもこのPCの GPU（8GB）で学習できた。')
                   + '<p>温度と変形の分布を、正解と3手法で時間を追って比べたアニメーション（上：温度、中：変形の大きさ。形の変形は拡大、黒の点線＝変形前の形。下：ヒーター中央の外側の点の時間変化と、今の時刻の線）。</p>'
                   + anim('39_アニメ_duration_200秒.gif', 'ON 200秒の答え合わせアニメーション', 'ON 200 秒（学習した範囲の中）：0〜600 秒を10秒おきに再生。')
                   + anim('39_アニメ_duration_500秒.gif', 'ON 500秒の答え合わせアニメーション', 'ON 500 秒（学習した範囲の外）：Transolver は 400 秒あたりから変形を小さめに予測している。')
                   + '<div class="tw"><table><thead><tr><th>手法</th><th>データの形</th><th>学習時間</th><th>GPU メモリ</th><th>誤差 200 秒（中）</th><th>誤差 500 秒（外）</th></tr></thead><tbody>'
                   + crow('mlp', '全結合NN', '数の列') + crow('pix2pix', 'pix2pix', '画像（24×48）') + crow('transolver', 'Transolver', '点の集まり（5,040点）')
                   + '</tbody></table></div>'
                   + '<div class="note"><b>わかったこと：</b>この問題（形が1つで、条件だけ変わる）では、<b>いちばん簡単な全結合NN が最も正確で速い</b>。新しい手法ほど良いわけではない。Transolver・MeshGraphNet は形が変わる問題、U-Net・pix2pix は2次元の分布図の問題で力を発揮する。手法は問題の形で選ぶ。理論と式は連番資料 21 に解説した。</div>')
    # ---- 試験3：形（直径）も変える ----
    js3 = os.path.join(WORK, '24_shape_summary.json')
    shape = ('<h3>試験3：形（直径）も変えて学習し、全然違う形で答え合わせ</h3>'
             '<p>直径を ×1.0・×1.25・×1.5 に変えた形と、ヒーターの熱量 10・20 W の組み合わせ（6ケース）で学習し、'
             '学習していない <b>×1.25・15 W（形は範囲の中）</b>、<b>×2.0・15 W（全然違う大きさ）</b>、<b>×2.0・25 W（形も熱量も範囲の外）</b>で答え合わせをします。'
             'どのケースも CAD → メッシュ → OpenFOAM → FrontISTR で実際に計算しました。3手法（全結合NN・pix2pix・Transolver）を比べます。</p>'
             + fig('37_形を変えた条件.png', '形を変えた条件とケースの一覧', '上：上から見た形（実際の大きさの比、橙＝ヒーター）。下：計算した9ケースと、学習・答え合わせの分け方。'))
    if os.path.exists(js3):
        R3 = _js.load(open(js3, encoding='utf-8')); B3 = R3.get('baseline', {})
        def srow(k, n):
            c = R3[k]; return (f"<tr><td>{n}</td><td class=\"num\">{c['train_sec']/60:.1f} 分</td><td class=\"num\">{c['S200_Q15']['infer_ms_121']:.0f} ms</td>"
                               + ''.join(f"<td class=\"num\">{c[t]['disp_rel_pct']:.2f}%</td>" for t in ('S125_Q15', 'S200_Q15', 'S200_Q25')) + '</tr>')
        shape += ('<div class="tw"><table><thead><tr><th>手法</th><th>学習時間</th><th>予測時間（121時刻）</th><th>A ×1.25・15 W</th><th>B ×2.0・15 W</th><th>C ×2.0・25 W</th></tr></thead><tbody>'
                  + srow('mlp', '全結合NN') + srow('pix2pix', 'pix2pix') + srow('transolver', 'Transolver')
                  + '<tr><td>直線でつなぐ・延ばすだけ</td><td>―</td><td>―</td>' + ''.join(f"<td class=\"num\">{B3[t]['disp_rel_pct']:.2f}%</td>" for t in ('S125_Q15', 'S200_Q15', 'S200_Q25')) + '</tr>'
                  + '</tbody></table></div>'
                  + '<p class="who">数字は変形の誤差（全節点の平均）。予測時間は 0〜600 秒の121時刻ぶんをまとめて予測した時間。GPU メモリは全結合NN 0.4GB・pix2pix 0.45GB・Transolver 2.2GB。</p>'
                  + '<div class="note"><b>わかったこと（試験3）：</b>'
                  + f"形が同じで熱量だけ変わる A では、AI を使わず同じ形の 10 W と 20 W の平均で {B3['S125_Q15']['disp_rel_pct']:.2f}% と最も正確（AI は要らない）。"
                  + f"学習していない大きさ（直径 ×2.0）の B・C では、直線で延ばすだけだと約 {B3['S200_Q15']['disp_rel_pct']:.0f}% 外れるが、AI は約 {R3['mlp']['S200_Q15']['disp_rel_pct']:.0f}% まで改善した。"
                  + 'ただし学習の外なので誤差は大きめで、応力を大きく／小さく予測する手法もある。形の違いを学ぶ Transolver は、学習に使った形が3種類だけでは力を出せなかった。'
                  + '<b>学習の外で使うなら、その近くの形も計算して学習に入れる</b>のが近道。詳しくは連番資料 24。</div>'
                  + '<p>時間変化を正解（実際に計算した値）と比べた。灰色の太線＝正解、印＝各 AI の予測。オレンジの帯はヒーター ON の間。</p>' + ''.join(fig(f'38_形を変えた答え合わせ_{t}.png', f'形を変えた答え合わせ {t}', f'答え合わせ {t}：ヒーター中央の外側の点の温度・外向きの変形、最大変形量、最大応力の時間変化。') for t in 'ABC' if os.path.exists(os.path.join(IMG, f'38_形を変えた答え合わせ_{t}.png')))
                  + ''.join(anim(f'39_アニメ_shape_{t}.gif', f'形を変えた答え合わせ {t} のアニメーション', f'答え合わせ {t}：温度と変形の分布を、正解と3手法で時間を追って比べたもの（形の変形は拡大、黒の点線＝変形前の形）。') for t in 'ABC'))
    else:
        shape += '<p class="who">（計算中：直径 ×2.0 の解析に時間がかかっている）</p>'
    # ---- 試験4（前回）・試験5（今回）：まったく違う形 ----
    j4, j5 = os.path.join(WORK, '25_general_summary.json'), os.path.join(WORK, '26_general_summary.json')
    gen = ''
    if os.path.exists(j4) and os.path.exists(j5):
        R4, R5 = _js.load(open(j4, encoding='utf-8')), _js.load(open(j5, encoding='utf-8'))
        tags = {'square_pipe': '角パイプ', 'hex_pipe': '六角パイプ', 'L_block': 'L字ブロック', 'plate_2holes': '穴2つの厚板'}
        def avg(R, key): return sum(R[k][key] for k in tags) / len(tags)
        rows = (f"<tr><td>試験4（前回）：円筒だけで学習した Transolver</td><td class=\"num\">{avg(R4, 'T_err_mean_K'):.2f} ℃</td><td class=\"num\">{avg(R4, 'mises_err_mean_MPa'):.2f} MPa</td><td>―</td></tr>"
                + ''.join(f"<tr><td><b>試験5（今回）：{lab}</b></td><td class=\"num\">{avg(R5[m], 'T_err_mean_K'):.2f} ℃</td><td class=\"num\">{avg(R5[m], 'mises_err_mean_MPa'):.2f} MPa</td><td class=\"num\">{R5[m]['train_sec']/60:.0f} 分</td></tr>"
                          for m, lab in [('mlp', '全結合NN'), ('pix2pix', 'pix2pix'), ('transolver', 'Transolver')]))
        gen = ('<h3>試験4（前回）：円筒だけで学習した AI を、まったく違う形に使う</h3>'
               '<p>試験3 で円筒だけを学習した Transolver を、学習し直さずに角パイプ・六角パイプ・L字ブロック・穴2つの厚板に使いました（予測は1形 約1秒、計算は約1〜2時間）。'
               '<b>結果は、ヒーターの周りの温度を 4〜7 ℃ 低く予測するなど、ほぼ当たりませんでした</b>。原因は、ヒーターの面積（熱流束）を入力に入れていなかったこと、学習した形が円筒だけだったこと、変位の基準（止めた点）が形ごとに違うことでした（連番資料 25）。</p>'
               + fig('40_まったく違う形_条件.png', '試験4の条件', '学習は円筒6ケースだけ。テストは学習していない4つの形（15 W）。')
               + '<h3>試験5（今回）：いろいろな形で学習し、3手法を比べる</h3>'
               '<p>試験4 の原因に対策しました。<b>学習する形を 12 種類増やし（円筒6＋いろいろな形12＝18ケース）、入力に熱流束（熱量÷ヒーター面積）と表面からの距離を足し</b>、変位は全体のずれ・傾きを除いて学習させました。'
               '全結合NN と pix2pix は、形を断面のマス目に置き直すことで、形が違っても使えるようにしました。答え合わせは試験4 と同じ4つの形（学習には使っていない）です。</p>'
               + fig('48_試験5_学習とテストの形.png', '試験5の学習とテストの形', '灰色＝学習に使った形、黄色＝答え合わせの形（学習に使わない）、赤＝ヒーター。')
               + '<div class="tw"><table><thead><tr><th>学習していない4形での平均誤差</th><th>温度</th><th>応力</th><th>学習時間</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
               + fig('45_試験5_誤差の比較.png', '試験5の誤差の比較', '形ごとの誤差。灰色＝試験4（前回）、色＝試験5（今回）の3手法。黒い横線は、マス目を経由するだけで出る誤差（全結合NN・pix2pix の下限）。')
               + fig('46_試験5_答え合わせ_角パイプ.png', '試験5の答え合わせ 角パイプ', '角パイプの時刻歴。灰色の太線＝正解、点線＝試験4（前回）、印＝試験5 の3手法。')
               + '<div class="note"><b>わかったこと（試験4・5）：</b>円筒だけで学習した AI は、まったく違う形では当たらない（試験4）。'
               '<b>形の種類を増やし、熱流束という物理の量を入力に入れると、学習していない形でも温度の誤差が約 1/3 になった</b>（試験5）。'
               '形が変わる問題では Transolver と pix2pix が有力で、全結合NN は不安定。角に集中する応力はまだ小さめに予測する。詳しくは連番資料 27。</div>')
    methods = (compare + shape + gen + '<h3>今回の手法と、ほかの手法</h3>'
               '<p>下の表の手法は、<b>どれも今回入れた PhysicsNeMo（無料）に含まれ、プログラムから読み込めることを確認しました</b>。このうち<b>全結合NN・pix2pix・Transolver は、このPCの GPU（Quadro RTX 4000、8GB）で実際に学習・比較まで行いました</b>。ほかの手法も「すぐ使える」わけではなく、手法ごとにデータの形を合わせて自分たちのデータで学習させる必要があります。今回はどれも、PINN のように方程式を学習に組み込んではいません（データだけから学ぶ「データ駆動」型）。</p>'
               '<div class="tw"><table><thead><tr><th>手法</th><th>今回の状態</th><th>このPC（8GB）で</th><th>向いている場面</th><th>PhysicsNeMo の実装</th><th>論文</th></tr></thead><tbody>'
               '<tr><td><b>全結合NN（MLP）</b></td><td><span class="tag t-ok">学習・比較まで実施</span></td><td>◎ 十分可能（0.4GB）</td><td>形が同じで条件だけ変わる</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/mlp" target="_blank" rel="noopener">mlp</a></td><td>―</td></tr><tr><td>U-Net</td><td><span class="tag t-part">読み込みだけ確認</span></td><td>○ 2次元なら可能</td><td>2次元の分布図どうしの変換</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/unet" target="_blank" rel="noopener">unet</a></td><td><a href="https://arxiv.org/abs/1505.04597" target="_blank" rel="noopener">Ronneberger 2015</a></td></tr><tr><td><b>pix2pix</b></td><td><span class="tag t-ok">学習・比較まで実施</span></td><td>○ 可能（生成器のみで0.4GB）</td><td>形の図 → 温度・応力の分布図</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/pix2pix" target="_blank" rel="noopener">pix2pix</a></td><td><a href="https://arxiv.org/abs/1611.07004" target="_blank" rel="noopener">Isola 2017</a></td></tr><tr><td>FNO</td><td><span class="tag t-part">読み込みだけ確認</span></td><td>○〜△ 2次元・中規模まで</td><td>同じ種類の方程式を条件違いで速く解く</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/fno" target="_blank" rel="noopener">fno</a></td><td><a href="https://arxiv.org/abs/2010.08895" target="_blank" rel="noopener">Li 2021</a></td></tr><tr><td>MeshGraphNet</td><td><span class="tag t-part">読み込みだけ確認</span></td><td>○〜△ 数万節点まで</td><td>不規則なメッシュ、形が変わる問題</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/meshgraphnet" target="_blank" rel="noopener">meshgraphnet</a></td><td><a href="https://arxiv.org/abs/2010.03409" target="_blank" rel="noopener">Pfaff 2021</a></td></tr><tr><td><b>Transolver</b></td><td><span class="tag t-ok">学習・比較まで実施</span></td><td>△ 小規模なら可能（5,040点で2.3GB）</td><td>複雑な形・形状違いの比較</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/transolver" target="_blank" rel="noopener">transolver</a></td><td><a href="https://arxiv.org/abs/2402.02366" target="_blank" rel="noopener">Wu 2024</a></td></tr><tr><td>DoMINO</td><td><span class="tag t-part">読み込みだけ確認</span></td><td>×〜△ 縮小版のみ</td><td>車の空力などの大規模問題（CAE Blueprint で使用）</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/models/domino" target="_blank" rel="noopener">domino</a></td><td><a href="https://arxiv.org/abs/2501.13350" target="_blank" rel="noopener">Ranade 2025</a></td></tr><tr><td>PINN</td><td><span class="tag t-part">読み込みだけ確認</span></td><td>○ 小規模な方程式なら可能</td><td>方程式を学習に組み込み、少ないデータでも物理に沿わせる</td><td><a href="https://github.com/NVIDIA/physicsnemo/tree/main/physicsnemo/sym" target="_blank" rel="noopener">sym</a></td><td><a href="https://doi.org/10.1016/j.jcp.2018.10.045" target="_blank" rel="noopener">Raissi 2019</a></td></tr>'
               '</tbody></table></div><p class="who">「このPC（8GB）で」は一般的な目安と今回の実測。大きなモデルはクラウドの GPU（40〜80GB）を時間貸しで使う方法もある。PhysicsNeMo：<a href="https://github.com/NVIDIA/physicsnemo" target="_blank" rel="noopener">GitHub</a>・<a href="https://docs.nvidia.com/physicsnemo/latest/index.html" target="_blank" rel="noopener">公式ドキュメント</a>・<a href="https://github.com/NVIDIA/physicsnemo/tree/main/examples" target="_blank" rel="noopener">使用例</a>。PINN の道具（方程式の組み込み）は、2026年5月に PhysicsNeMo 本体へ統合された。</p>')
    first = ('<p class="who">補足：最初の試しでは1条件（15 W）の中の時刻を学習・予測に分けていたが、「条件が変わったら使えるか」の検証にならないため、上の方法でやり直した（記録は連番資料 17・19）。</p>')
    note = ('<div class="note"><b>わかったこと（試験1）：</b>'
            f"学習していない 15 W で変形の誤差 {q15['disp_rel_pct']:.1f}%、範囲の外の 30 W でも {q30['disp_rel_pct']:.1f}% と、AI はよく当たった。"
            'ただし <b>AI を使わず「隣の条件を直線でつなぐだけ」でも同じくらい当たる</b>。この問題は温度・変形がヒーターの熱量にほぼ比例する（線形）ため。'
            '<b>単純な方法で足りる問題に AI は要らない</b>、というのも大事な結果。</div>')
    # ---- 試験2：ON 時間を変える（22c の結果があれば） ----
    js2 = os.path.join(WORK, '22_duration_surrogate_summary.json')
    part2 = ('<h3>試験2：ヒーターを ON にしておく時間を変える（直線でつなぐだけでは合わない問題）</h3>'
             '<p>ヒーターの強さは 15 W のまま、ON の時間を 150〜500 秒の7通りに変えて計算しました。ON 時間が変わると「OFF になる瞬間」がずれるので、隣の条件を直線でつなぐだけでは合わないはずです。'
             'AI には「ON 時間」と「時刻」の2つだけを入れ、いつ OFF になるかは AI 自身に覚えさせました（学習：150・250・300・350・450 秒、答え合わせ：200 秒＝範囲の中、500 秒＝範囲の外）。</p>')
    if os.path.exists(js2):
        R2 = json.load(open(js2, encoding='utf-8')); a, b = R2['Q200'], R2['Q500']
        part2 += (fig("33_ON時間を変えた学習_答え合わせ.png", "ON時間を変えたAIの答え合わせ",
                      "灰色の太線＝正解（その条件を実際に計算）、赤×＝ AI の予測、薄い線＝学習に使った5条件。上段 ON 200 秒（範囲の中）、下段 ON 500 秒（範囲の外）。オレンジの帯がヒーター ON の間。")
                  + '<div class="tw"><table><thead><tr><th>条件</th><th>温度の誤差（平均）</th><th>変形の誤差（平均）</th><th>応力の誤差（平均）</th></tr></thead><tbody>'
                  + row('ON 200 秒・AI', a) + row('ON 200 秒・直線でつないだだけ（150 秒と 250 秒の平均）', a['baseline'])
                  + row('ON 500 秒・AI', b) + row('ON 500 秒・直線で延ばしただけ（350→450 秒の延長）', b['baseline'])
                  + '</tbody></table></div>'
                  + fig("34_直線でつなぐだけでは合わない理由.png", "直線でつなぐだけでは合わない理由", "ON 200 秒を、学習した 150 秒と 250 秒の平均で予測すると、OFF になる瞬間が2段階にぼやける（緑の破線）。AI は 200 秒で OFF になる形をそのまま再現した（赤×）。")
                  + f'<p class="who">試験2 の学習：5条件 {R2["n_train"]} 組、{R2["train_sec"]:.0f} 秒。入力は「ON 時間」と「時刻」の2つだけ。</p>')
        better = a['disp_rel_pct'] < a['baseline']['disp_rel_pct']
        part2 += ('<div class="note"><b>わかったこと（試験2）：</b>'
                  + (f"範囲の中（200 秒）では AI の誤差 {a['disp_rel_pct']:.1f}% に対し、直線でつなぐだけでは {a['baseline']['disp_rel_pct']:.1f}%。" )
                  + ('<b>状況が切り替わる（OFF になる）問題では、AI の方が正確</b>。' if better else 'この条件でも直線でつなぐやり方に AI は勝てなかった。')
                  + f"範囲の外（500 秒）では AI {b['disp_rel_pct']:.1f}%、直線の延長 {b['baseline']['disp_rel_pct']:.1f}%。"
                  + 'AI を使うかどうかは、問題の性質と、学習した範囲の内か外かで判断する。</div>')
        one2 = f"。ON 時間を変えた試験では AI {a['disp_rel_pct']:.1f}%（直線つなぎ {a['baseline']['disp_rel_pct']:.1f}%）"
    else:
        part2 += '<p class="who">（計算中）</p>'; one2 = ''
    one = f"ヒーターの強さを変えた6条件で学習・検証。学習していない 15 W で変形の誤差 {q15['disp_rel_pct']:.1f}%、範囲外の 30 W で {q30['disp_rel_pct']:.1f}%（直線でつなぐだけでも同程度）" + one2
    _j5 = os.path.join(WORK, '26_general_summary.json')
    if os.path.exists(_j5):
        _R5 = json.load(open(_j5, encoding='utf-8')); _t = ['square_pipe', 'hex_pipe', 'L_block', 'plate_2holes']
        _m = {m: sum(_R5[m][k]['T_err_mean_K'] for k in _t) / 4 for m in ('pix2pix', 'transolver')}
        one += f"。いろいろな形（18ケース）で学習すると、学習していない形でも温度の誤差 {min(_m.values()):.2f}〜{max(_m.values()):.2f} ℃（pix2pix・Transolver、予測は1形 約1秒）"
    return dict(tag='<span class="tag t-ok">動いた</span>', one=one, block=intro + settings + result + omni + note + part2 + methods + first)


PNEMO = make_pnemo()

def build():
    # 時間スライダー用の6コマ（Omniverse が自動保存した画面。1コマ=30秒）
    frames = [(0, '加熱前。全体が20℃'), (2, 'ヒーター側から温まり始める'), (4, '熱が広がる'),
              (10, '最も熱い（最高25.8℃）。応力も最大。ここでヒーターOFF'),
              (14, '温度がならされ、応力が消えていく'), (20, 'ほぼ均一（約23.6℃）。膨らんだ形だけ残る')]
    fr_uris = [uri(f'w:18_omniverse_f{f:02d}.png', 1100, crop=(160, 40, 1760, 1030), fmt='JPEG') for f, _ in frames]
    js_frames = ',\n'.join(f'{{t:{f*30},src:"{u}",s:"{s}"}}' for (f, s), u in zip(frames, fr_uris))

    S = []
    S.append(f'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Omniverse試行報告</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=BIZ+UDPGothic:wght@400;700&family=Zen+Kaku+Gothic+New:wght@700;900&family=IBM+Plex+Mono:wght@400;600&display=swap" media="print" onload="this.media='all'">  <!-- ネットにつながらない PC でも待たされないよう、読み込みを後回しに（読めなければメイリオ等で表示） -->
<style>{CSS}</style></head><body><div class="wrap">''')

    S.append('''<header class="hero">
<div class="eyebrow">CAE 基盤調査 ／ 試行報告（途中経過）</div>
<h1><span class="l">Omniverse で</span><span class="l">うれしくなること</span><br><em><span class="l">設計・解析・製造の3Dを、</span><span class="l">1つの画面で</span></em></h1>
<p class="thesis">Omniverse は、CAD や解析ソフトを置き換える道具ではありません。<b>別々のソフトで作った形と結果を、同じ座標・同じ時間の1つの3D画面に集めて、みんなで同じものを見ながら「作る前に」確かめる</b>ための土台です。手持ちの解析データで実際に試しました。</p>
<div class="key">
<h3>今のソフトと競合しない。シームレスにつないで共存する</h3>
<p>CATIA・3DEXPERIENCE・解析ソフト・自作ソルバは<b>そのまま使い続けます</b>。Omniverse は置き換えではなく、それらの結果をつなぐ役です。</p>
<ul>
<li>買い替え・データ移行・操作の覚え直しが要らない</li>
<li>これまでのライセンス・ノウハウ・過去の解析データをそのまま活かせる</li>
<li>部門ごとに「ツールを乗り換えるか」を決める必要がない。小さく始めて、つなぐ範囲を広げていける</li>
</ul></div>
<div class="turbo" aria-hidden="true"></div>
<p class="meta"><span class="nw">2026-09-26〜28</span> ／ <span class="nw">RTX GPU 搭載PC 1台で試行</span> ／ <span class="nw">練習用サンプル（OpenFOAM・FrontISTR・CAD）</span> ／ <span class="nw">ソフト費用 0円</span></p>
<nav class="bene" aria-label="目次">
<a href="#aim"><div class="k">目指す仕組み</div><div class="t">AI が読める形でデータをそろえる</div><div class="s">人向けの画面やバイナリではなく</div></a>
<a href="#3da"><div class="k">3DA との関係</div><div class="t">3Dに製品情報を結び、設計・製造・検査で活用</div><div class="s">2D図面の要否・正本・版管理は運用で決める</div></a>
<a href="#align"><div class="k">なぜ今</div><div class="t">会社・Omniverse・他社の狙いは同じ方向</div><div class="s">人を増やさず、作る前に確かめる</div></a>
<a href="#productivity"><div class="k">生産性</div><div class="t">1人＋複数PC＋AIで仕事量を増やす</div><div class="s">人を増やすより安い</div></a>
<a href="#more"><div class="k">Omniverse の中身</div><div class="t">解析の即時予測・写真から3D・ロボットも</div><div class="s">入っている道具と、もっとできること</div></a>
<a href="#b1"><div class="k">うれしいこと 1</div><div class="t">別々のソフトの結果が1つの画面で見られる</div><div class="s">資料に貼って会議、が要らなくなる</div></a>
<a href="#b2"><div class="k">うれしいこと 2</div><div class="t">原因と結果が1つの物体でわかる</div><div class="s">熱 → 変形が、時間つきで一目で</div></a>
<a href="#b3"><div class="k">うれしいこと 3</div><div class="t">CADと解析が位置合わせなしで重なる</div><div class="s">単位・向き・版の確認作業が減る</div></a>
<a href="#b4"><div class="k">うれしいこと 4</div><div class="t">確認・報告を AI に任せられる</div><div class="s">データがそろうので自動化できる</div></a>
<a href="#b5"><div class="k">うれしいこと 5（これから）</div><div class="t">作る前に仮想で確かめる</div><div class="s">工場・設備・ロボットまで広げる</div></a>
<a href="#start"><div class="k">費用</div><div class="t">ソフトは無料。PC 1台から試せる</div><div class="s">費用と確認するべき事項</div></a>
<a href="#done"><div class="k">試したこと</div><div class="t">PC 1台・1日で、ここまで試した</div><div class="s">結果と手順</div></a>
</nav>
</header>''')

    S.append(f'''<section id="overview"><h2><span class="k">ひとことで</span>今とどう変わるか</h2>
{fig("17_今とOmniverseで何が変わるか.png","今とOmniverseを使った場合の比較図","今は、部署ごとに別のソフトの画面をスクショして資料にまとめ、会議で頭の中で重ねている。Omniverse では、形・温度・変形・設備を1つの3D画面に集めて、同じものを見て話せる。")}
</section>''')



    S.append('''<section id="aim"><h2><span class="k">目指す仕組み</span>AI が読める形でデータをそろえ、AI が設計・解析を回す</h2>
<p class="lead">AI 駆動で開発するには、データが <b>AI にとって読みやすい形</b>である必要があります。人が見るための画面（GUI）や、CAD の中身の見えないファイル（バイナリ）は、AI にとってはむしろ壁になります。<b>Omniverse の土台である共通形式（OpenUSD）は、その「AI が読める統一形式」を提供するもの</b>です。目指すのは、この形式でデータをそろえ、AI が読んで比較・判定・報告し、人は判断と確認に集中する仕組みです。</p>
<div class="tw"><table><thead><tr><th></th><th>人が読むためのもの（今）</th><th>AI が読むためのもの（目指す形）</th></tr></thead><tbody>
<tr><td>形・解析結果</td><td>CAD・解析ソフトの画面、スクショ、独自形式のファイル</td><td>共通形式（USD）。テキストでも保存でき、部品の名前（住所）・単位・時間が書いてある</td></tr>
<tr><td>読み方</td><td>ソフトを起動して、人がマウスで操作する</td><td>プログラム（Python）から直接読む。ソフトの起動も画面も要らない</td></tr>
<tr><td>文書・ノウハウ</td><td>Word・PowerPoint</td><td>Markdown などのテキスト</td></tr>
<tr><td>表・測定値</td><td>Excel の見た目</td><td>CSV・JSON などの素直な表</td></tr>
<tr><td>版・承認</td><td>フォルダ名・メール</td><td>PLM（3DEXPERIENCE・Aras など）</td></tr>
</tbody></table></div>
<p>今回の試行も、変換・重ね合わせ・検算・レポート・画像の保存は、AI がテキストの USD とプログラムだけで行いました。<b>Omniverse の画面は、人が結果を確かめ、共有するための窓</b>として使っています。</p>
</section>''')


    S.append(f'''<section id="3da"><h2><span class="k">3DA との関係</span>3Dに製品情報を結び、設計・製造・検査で活用する</h2>
<h3>3DA とは</h3>
<p class="lead"><b>3DA（注記付き3Dモデル）</b>は、3D形状に寸法・幾何公差・基準（データム）などの製品情報を結びつけて定義する考え方です。注記を画面に表示するだけでなく、「どの形体に、どの意味の情報が適用されるか」という関連を持たせます。例えば平面度は対象面、位置度は穴やピンなどの形体とデータム系に関係します。公差すべてが単純に一つの面だけに付くわけではなく、対象形体と基準の組み合わせも含めて定義します。</p>
{fig("25_3DAの例_公差を3Dの面に付ける.png","寸法・幾何公差・データムを3D形状に関連づけた説明用モデル","FreeCADで作成した説明用部品をOmniverseで表示した図。引出線は公差・データムが対象とする面や形体を示す。平面度はベース上面、直角度は立ち壁などの対象面、位置度はピンの軸とデータム系D・E・Fとの関係の例。図は関連づけの考え方を示すもので、標準準拠のPMI交換や機械読取りを実証した結果ではない。")}
<div class="tw"><table><thead><tr><th></th><th>2D図面</th><th>3DA</th></tr></thead><tbody>
<tr><td>形</td><td>3D CAD にある</td><td>3D CAD にある</td></tr>
<tr><td>寸法・公差</td><td>図面上に定義。製品・顧客・工程に応じて3Dと併用できる</td><td>3D形状や形体との関連を含めて定義できる</td></tr>
<tr><td>機械利用</td><td>形式・連携機能に応じて利用可能</td><td>対応するCAD/CAM/CMM、交換形式、PMI実装が揃う場合に利用できる</td></tr>
<tr><td>併用・管理</td><td>必要な図面を残し、正本・発行版・変更管理を定める</td><td>3Dを正本とする運用も可能。2Dとの版・承認・変更同期を決める</td></tr>
<tr><td>規格</td><td>JIS の製図</td><td>JIS B 0060 ／ ISO 16792 ／ ASME Y14.41、受け渡しは STEP AP242</td></tr>
</tbody></table></div>
<p>2D図面を一律に廃止することが目的ではありません。2D図面にも契約・検査・現場指示などの役割があります。製品、顧客、工程、契約に応じて必要な2D図面を残し、どのデータを正本とするか、発行版・承認・変更をどう同期するかを決めます。図24は「3Dを正本とする場合」の構成案であり、すべての業務に当てはめるルールではありません。</p>
<h3>公差情報から測定計画を作る構想</h3>
<p>対応するPMIを検査ソフトが解釈でき、測定機・プローブ・治具・検査ルールなどの条件が揃えば、公差の対象形体やデータムを使って測定点やプローブ経路を計画するワークフローを構成できます。公差情報だけから唯一の測定計画が自動で決まるわけではなく、実機で使うには干渉・接近方向・測定戦略・不確かさなどの検証も必要です。</p>
{fig("26_3DAから測定を自動化.png","測定点とプローブ経路を生成する構想の概念図","概念図：黄色は公差対象ごとに設定した測定点（計24点）、緑はプローブの接近・測定・退避を想定した経路。図の「測定機が自動で測る」は目標とする後工程のイメージで、今回の試行で実機CMMを接続・運転したことを示すものではない。")}
<div class="proof"><span class="lab">やってみた</span>
<p>説明用モデルに、公差の種類・値・基準を<b>この試作独自の属性としてUSDに格納</b>し、プログラムから読み出して測定点一覧と表示用の経路を生成できることを確認しました。人が図面を見ずに一覧を作る処理は試しましたが、標準化されたSemantic PMIを読み込んだわけではなく、実機CMMによる自動計測・測定プログラムの実行や検証も行っていません。</p></div>
<div class="tw"><table><thead><tr><th>面</th><th>公差</th><th>値</th><th>基準</th><th>自動で決めた測定点</th></tr></thead><tbody>
<tr><td>ベース上面</td><td>平面度</td><td class="num">0.02 mm</td><td>（これが基準 D）</td><td class="num">6点</td></tr>
<tr><td>立ち壁の前面</td><td>直角度</td><td class="num">0.03 mm</td><td>D（これが基準 E）</td><td class="num">6点</td></tr>
<tr><td>右の側面</td><td>直角度</td><td class="num">0.03 mm</td><td>D・E（これが基準 F）</td><td class="num">4点</td></tr>
<tr><td>ピン1・ピン2</td><td>位置度（φ12 ±0.05）</td><td class="num">φ0.1 mm</td><td>D・E・F</td><td class="num">各4点</td></tr>
</tbody></table></div>
<p class="who">注：今回のUSD属性（例：<code>pmi:type</code>、<code>pmi:tolerance_mm</code>）は試作プログラム用に独自定義したものです。実務でSTEP AP242などのPMIを交換する場合は、対応システム間で意味・対象形状との関連・データム系が保持されるかを項目ごとに確認します。両者は別の連携方法です。</p>
<h3>Omniverse・3DEXPERIENCE・CATIA は 3DA に対応しているか</h3>
<div class="tw"><table><thead><tr><th>ツール</th><th>3DA を作れるか</th><th>公差（PMI）の受け渡し</th><th>役割</th><th>出典</th></tr></thead><tbody>
<tr><td><b>CATIA V5</b></td><td>○ FTA／FT&amp;A機能で3D形状に関連づいた寸法・公差注記を作成できる（製品・ライセンスによる）</td><td>STEP AP242でPMIを交換できる。意味表現になるかは注記の有効性、出力設定、対応項目に依存し、図形表示のみとなる注記や非対応項目もある</td><td>3D製品定義を作成する側</td><td><a href="https://3dswym.3dexperience.3ds.com/wiki/catia-user-community/catia-3d-functional-tolerancing-and-annotations-2-fta_g6WGTlSlT1ii20jkZdd6sQ" target="_blank" rel="noopener">Dassault: CATIA FTA</a>、<a href="https://www.technia.com/en/training/catia-3dexperience-3d-tolerancing-annotation-3dta/" target="_blank" rel="noopener">TECHNIA</a></td></tr>
<tr><td><b>3DEXPERIENCE（CATIA）</b></td><td>○ 3D Tolerancing &amp; Annotationなどのアプリで3D注記を作成・確認し、ENOVIA等のPLMと連携できる（構成・ライセンスによる）</td><td>STEP AP242等で受け渡せるが、形式・リリース・注記ごとに相互運用性を検証する。3DXMLとAP242は別形式</td><td>3D製品定義を作成・構成管理する側</td><td><a href="https://3dswym.3dexperience.3ds.com/wiki/catia-user-community/catia-3d-functional-tolerancing-and-annotations-2-fta_g6WGTlSlT1ii20jkZdd6sQ" target="_blank" rel="noopener">Dassault: FTA・ENOVIA連携</a>、<a href="https://www.technia.com/en/training/catia-3dexperience-3d-tolerancing-annotation-3dta/" target="_blank" rel="noopener">TECHNIA</a></td></tr>
<tr><td><b>Omniverse</b></td><td>3Dシーン統合・可視化が中心。CATIAのFTAのような製品定義作成・承認の代替とは位置づけない</td><td>CAD変換器はCATIA V5・3DXML・STEP等を扱い、PMI/メタデータ変換機能もある。ただしSemantic PMIの意味・形状リンクがすべて保持・解釈される保証ではない。実データで確認が必要</td><td>形状・解析・工場等の統合表示。変換した属性の検証後に活用</td><td><a href="https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.hoops_core/511.4.0/SKILL.html" target="_blank" rel="noopener">NVIDIA: HOOPS Core Converter（PMI/metadata、対応形式）</a></td></tr>
</tbody></table></div>
<p><b>まとめ</b>：CATIA／3DEXPERIENCEは3D製品定義の作成・管理に使える製品群です。対応する交換形式・PMI実装が揃えば、STEP AP242などで他システムと連携できます。OmniverseはCADを変換してシーンへ統合し、PMI/メタデータを扱える場合もありますが、意味や形状リンクが保持されるかは個別確認が必要です。今回の試行はCAD由来のSemantic PMIを取り込んだものではなく、独自属性をUSDへ格納して一覧・表示を生成した段階です。</p>
<h3>全体の中での位置づけ</h3>
{fig("24_3DAを正にしてAIと製造が同じ情報を読む.png","3DAを正本とする運用案の構成図","3DAを製品定義の正本とする一つの運用案。図中では必要な2D図面を3DAから作成・配布する流れを示すが、2D図面を一律に廃止したり、単なる閲覧用に限定したりする趣旨ではない。製品・顧客・工程・契約に応じて2D文書を残し、正本・版・承認・変更同期のルールを別途定める。")}
<div class="tw"><table><thead><tr><th>論点</th><th>事実</th><th>出典</th></tr></thead><tbody>
<tr><td>規格</td><td>3Dモデルだけで製品を定義する方式と、3D＋2D の方式の両方が正式に認められている。2Dを義務づけも禁止もしていない</td><td><a href="https://techfactory.itmedia.co.jp/tf/articles/1808/21/news006.html" target="_blank" rel="noopener">ITmedia（JIS B 0060 解説）</a>、<a href="https://www.jama.or.jp/operation/it/dg_egr/3d_drawing.html" target="_blank" rel="noopener">JAMA</a></td></tr>
<tr><td>日本の現状</td><td>3Dデータだけで設計している企業は17.0%、協力企業への指示を3Dだけで完結は15.7%（2019年調査）</td><td><a href="https://www.meti.go.jp/report/whitepaper/mono/2020/honbun_html/honbun/101031_2.html" target="_blank" rel="noopener">ものづくり白書2020</a></td></tr>
<tr><td>効果（査読付き実験）</td><td>図面だけ → 3Dモデル併用で製造・検査の時間が28〜30%短縮。さらに公差付き3Dモデル単独で5〜9%短縮（実際の5軸加工機・測定機で計測）</td><td><a href="https://doi.org/10.1017/pds.2022.66" target="_blank" rel="noopener">Uski et al. 2022</a></td></tr>
<tr><td>詰まりやすい所</td><td>3DA を作っても、加工機・測定機の側が公差を読めないと結局図面を起こすことになる。取引先の受け入れ体制も課題</td><td><a href="https://mfg.dentsusoken.com/blog/detail/001837.php" target="_blank" rel="noopener">電通総研</a></td></tr>
</tbody></table></div>
<ul>
<li><b>製品定義の正本</b>：3DAを正本とする場合は、CATIA・3DEXPERIENCE等のCAD/PLMで形状・寸法・公差を管理し、交換時はSTEP AP242等の対応範囲を相手先と確認する。</li>
<li><b>共通の3D環境（USD）</b>：形状・解析・実験・工場データを重ねて確認する。PMIを取り込む場合は、属性の意味、対象形状とのリンク、版が保たれたかを検証する。</li>
<li><b>AI・CAM・検査</b>：PMIを利用した自動判定や測定計画には、対象ソフトの対応と工程ルールが必要。今回の試行はその接続・実機検証までは行っていない。</li>
<li><b>2D図面</b>：顧客・契約・工程・規制・現場の要件に応じて残す。2Dと3Dの正本、承認状態、版・変更同期を決め、二重管理を避ける。</li>
</ul>
</section>''')

    S.append(f'''<section id="align"><h2><span class="k">なぜ今 Omniverse か</span>会社の狙い × Omniverse の狙い × 他社の意図</h2>
<p class="lead">3つを並べると、同じ方向を向いています。<b>人を増やさずに、作る前に仮想で確かめ、手戻りとすり合わせを減らす</b>。</p>
<div class="tw"><table><thead><tr><th>観点</th><th>会社の狙い（想定）</th><th>Omniverse（NVIDIA）の狙い</th><th>他社が導入した意図</th><th>今回の試行</th></tr></thead><tbody>
<tr><td>背景</td><td>人が減る中で、1人あたり2〜3倍の仕事をこなす</td><td>現実で作る前に、仮想世界で設計・検証・運用・AI訓練まで済ませる</td><td>人手不足、ライン変更のコスト、立ち上げ期間の短縮</td><td>1人＋AIで、1日でここまで作れた</td></tr>
<tr><td>手段</td><td>情報の一元化、データ保管の統一</td><td>共通の3D形式（OpenUSD）で、全ソフトのデータを1つの世界へ</td><td>工場・設備・ロボットを1つの仮想空間に集約（BMW、Foxconn）</td><td><span class="tag t-ok">実証</span>流体＋構造＋CADを1画面に</td></tr>
<tr><td>効果</td><td>すり合わせが減り、工数が減る</td><td>部署や会社をまたいで同じ画面を見る</td><td>サプライヤーとの調整作業が50%減（メルセデス・ベンツ）、問題の約90%を事前発見（Siemens×PepsiCo）</td><td>ルールをそろえたら位置合わせゼロ</td></tr>
<tr><td>AI</td><td>AIで1人の仕事量を増やす</td><td>ロボットが仮想で練習（フィジカルAI）、AIで解析を高速化</td><td>ロボット教示を実機停止なしで（トヨタ、FANUC、オムロン）</td><td><span class="tag t-part">一部</span>AIが変換・比較・報告・検算</td></tr>
</tbody></table></div>
<h3>一元化で、なくなるすり合わせと残るすり合わせ</h3>
<div class="tw"><table><thead><tr><th>なくなる（データがそろえば不要）</th><th>残る（人の判断が要る）</th></tr></thead><tbody>
<tr><td>どれが最新のファイル？</td><td>何を優先する？（コスト・性能・納期）</td></tr>
<tr><td>単位は mm？ m？</td><td>この結果で OK と言ってよい？（責任）</td></tr>
<tr><td>そのファイル、うちのソフトで開けない</td><td>部署をまたぐ方針、取引先との合意</td></tr>
<tr><td>流体と構造を比べる資料を作って会議</td><td>なぜこの形にしたか（設計の意図）</td></tr>
</tbody></table></div>
{fig("06_今日の位置とOmniverseの目指す世界.png","今の到達点とOmniverseが目指す世界","Omniverse が目指す世界を5段にすると、今回は1〜2段目まで。上の段は、下の段（データをそろえて集める）ができて初めて始められる。")}
</section>''')

    S.append(f'''<section id="cases"><h2><span class="k">他社事例</span>何に困っていて、どう変わったか</h2>
<p>数値は各社・NVIDIA の公表値です。</p>
<div class="tw"><table><thead><tr><th>会社</th><th>困っていたこと</th><th>どう変わったか</th></tr></thead><tbody>
<tr><td>BMW（自動車）</td><td>世界の工場のライン変更を、止めずに計画したい</td><td>全工場を仮想で計画・検証。計画コスト約30%減（<a href="https://www.nvidia.com/en-us/case-studies/bmw-group-develop/" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td>メルセデス・ベンツ（自動車）</td><td>新しい車台の生産ラインを、サプライヤーと調整しながら立ち上げたい</td><td>工場全体を仮想で作り、<b>サプライヤーとの調整作業が50%減</b>、組立ホールの改造・建設が2倍速（<a href="https://blogs.nvidia.com/blog/mercedes-benz-ev-nvidia-omniverse-generative-ai/" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td>トヨタ（自動車）</td><td>ロボットの教示のために実機を止めたくない</td><td>鍛造ラインの教示を仮想で作って確認（<a href="https://www.scsk.jp/sp/itpnavi/article/2024/02/tmc_omniverse.html" target="_blank" rel="noopener">SCSK</a>）</td></tr>
<tr><td>オムロン（FA）</td><td>機械を組む前に制御プログラムを確かめたい</td><td>制御ソフトと物理シミュレーションを直結して確認（<a href="https://blogs.nvidia.co.jp/blog/omnivese-digitaltwin-casestudies-omron/" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td>FANUC（ロボット）</td><td>ロボット導入の手間を減らしたい</td><td>ロボットシミュレータを Omniverse 系と連携（2026年3月、<a href="https://www.fanucamerica.com/news-resources/fanuc-america-press-releases/2026/03/16/fanuc-accelerates-physical-ai-in-industrial-robotics-leveraging-nvidia-technologies" target="_blank" rel="noopener">FANUC</a>）</td></tr>
<tr><td>Siemens×PepsiCo（工場）</td><td>設備投資の前に問題をつぶしたい</td><td>問題の約90%を事前に発見、処理量+20%（<a href="https://press.siemens.com/global/en/pressrelease/siemens-unveils-technologies-accelerate-industrial-ai-revolution-ces-2026" target="_blank" rel="noopener">Siemens</a>）</td></tr>
<tr><td>DMG森精機（工作機械）</td><td>機械が届く前に加工を確かめたい</td><td>機械の仮想コピーで立ち上げ最大40%短縮（Siemens の仕組み。Omniverse ではない。<a href="https://press.siemens.com/global/en/pressrelease/dmg-mori-offers-first-end-end-digital-twin-machine-tool-siemens-xcelerator-marketplace" target="_blank" rel="noopener">Siemens</a>）</td></tr>
</tbody></table></div>
<p><b>共通する狙い</b>：人を増やさずに、<b>作る前に確かめて手戻りとすり合わせを減らす</b>。会社が目指している「情報の一元化で1人あたりの仕事量を増やす」と同じ方向です。</p>
</section>''')

    S.append(f'''<section id="server"><h2><span class="k">よくある疑問</span>データを共有サーバーに置けばいいのでは？</h2>
<p class="lead">CAD・CAE・実験結果などのデータを、共有サーバーに置くだけではだめか。</p>
<p>置くだけでは足りません。サーバーに置くと<b>「どこにあるか」</b>はわかりますが、CAD は CAD ソフト、解析結果は解析ソフト、実験結果は Excel や CSV と、<b>形式も単位も座標もバラバラ</b>なので、AI も人も中身を並べて比べられません。</p>
{fig("11_サーバーに置くだけ_USD_Omniverseの違い.png","サーバーに置くだけ・共通形式・Omniverseの違い","A：置くだけ（場所はわかるが中身を比べられない）。B：共通形式（USD）にそろえて置く（AI が横断して比較・報告できる）。C：さらに Omniverse で見せる・現場とつなぐ。")}
<div class="tw"><table><thead><tr><th>置き方</th><th>できること</th></tr></thead><tbody>
<tr><td>A. サーバーに置くだけ</td><td>ファイルを探せる。中身の比較は人が各ソフトで開いて行う</td></tr>
<tr><td>B. 共通形式（USD）にそろえて置く</td><td>CAD の形・解析結果・実験の測定点を同じ座標で重ね、AI が比較・判定・報告できる</td></tr>
<tr><td>C. B＋Omniverse</td><td>それを3D画面で共有し、設備・ロボットともつなぐ</td></tr>
</tbody></table></div>
<p>AI に任せるだけなら <b>B から始められます</b>（無料、NVIDIA 製品も不要）。今回の自動レポートも B の段階で動いています。Omniverse は、人に見せる・現場とつなぐ段階で加えます。</p>
</section>''')

    S.append(f'''<section id="productivity"><h2><span class="k">生産性</span>1人あたりの仕事量は増えるのか</h2>
<h3>人を増やすより、PC と AI を増やす</h3>
<p>1人が PC 1台で作業を順番にこなすより、<b>1人＋複数台の PC＋AI</b> で進めた方が、作業はかなり速くなります。AI が各 PC で変換・比較・報告を並行して進め、人は判断に集中します。</p>
{fig("18_人を増やすよりPCとAIを増やす.png","1人＋PC1台と、1人＋PC3台＋AIの作業の流れの比較","同じ時間で、1人＋PC1台は1件、1人＋PC3台＋AIは3件。時間の長さはイメージ。")}
<p>そして、<b>人を1人増やすより、AI と PC を増やす方が安い</b>。</p>
<div class="tw"><table><thead><tr><th>増やすもの</th><th>費用の目安</th><th>性質</th></tr></thead><tbody>
<tr><td>人を1人</td><td>人件費：年に数百万円〜（採用・教育の時間も必要）</td><td>毎年かかる</td></tr>
<tr><td>AI エージェント</td><td>1人あたり月に数千円〜数万円（サブスクリプション）</td><td>すぐ使える・やめられる</td></tr>
<tr><td>RTX GPU 搭載 PC</td><td>1台 数十万円（数年使える）</td><td>一度買えば使い続けられる</td></tr>
</tbody></table></div>
<p class="who">金額は一般的な目安。社内の実際の人件費・PC 価格で置き換えて比べる。</p>

<h3>何倍になるか</h3>
{fig("16_生産性は何倍になるか.png","AIに任せる割合と生産性の関係","仕事の何割を AI に任せられるかで、1人あたりの生産性が決まる（考え方を示す計算）。",1100)}
<p>1人あたりの仕事量を2〜3倍にするには、仕事の7〜8割を AI に任せられる状態が必要です。そのために、<b>データをそろえて一元化し、人どうしのすり合わせを減らす</b>ことが前提になります。</p>
<div class="note"><b>注意：</b>これは Omniverse の画面ではなく「そろったデータ＋AIエージェント」の効果。AI エージェントを業務で使える環境があって初めて効く。AI も間違えるので、検算を仕組みに入れる。</div>
</section>''')


    S.append(f'''<section id="more"><h2><span class="k">Omniverse の中身</span>入っている道具と、もっとできること</h2>
<p class="lead">Omniverse には、形や結果を「集める・見せる」道具のほかに、解析を AI で即時に予測する、AI の学習用画像を作る、センサの値を取り込む、ロボットを仮想で動かす、といった道具がそろっています。今回はそのうち、<b>予測する・学ぶ（PhysicsNeMo・Replicator）と現実を取り込む（センサ値）も実際に試しました</b>。</p>
{fig("19_Omniverseに入っている道具.png","Omniverseに入っている道具の一覧","● 使った、◐ 小型に再現、× このPC（GPU 8GB）では動かない、○ まだ使っていない。全部が共通の3D形式（OpenUSD）の上でつながる。")}
<h3>設計・解析・製造で、もっとできること</h3>
<div class="tw"><table><thead><tr><th>できること</th><th>使う道具</th><th>会社での使い方の例</th><th>他社・NVIDIA の実例</th></tr></thead><tbody>
<tr><td><b>形を変えたら、数秒で解析結果が出る</b></td><td>PhysicsNeMo（オープンソース）＋ CAE Blueprint</td><td>過去の解析結果を AI に学習させ、会議中に寸法や条件を変えながら温度・流れをその場で確認する</td><td>車の空力をリアルタイムに予測する仮想風洞（Luminary Cloud）。Ansys が Fluent に採用（<a href="https://nvidianews.nvidia.com/news/nvidia-announces-omniverse-real-time-physics-digital-twins-with-industry-software-leaders" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td><b>実験値・センサ値を、解析と同じ画面で比べる</b></td><td>OpenUSD ＋ kit-cae</td><td>熱電対などの測定点を同じ座標に置き、解析とのずれを時間つきで見る。解析の合わせ込み（データ同化）にもつながる</td><td>NVIDIA は CAD・シミュレーション・実測データを1つの世界にまとめることを掲げている（<a href="https://blogs.nvidia.com/blog/gtc-2026-virtual-worlds-physical-ai/" target="_blank" rel="noopener">GTC 2026</a>）</td></tr>
<tr><td><b>今ある工場・設備を、写真から3Dにする</b></td><td>NuRec（3D ガウシアン・スプラッティング）</td><td>既存ラインを撮影して3D化し、新しい設備や解析結果を置いて干渉や配置を確かめる</td><td>Isaac Sim や自動運転シミュレータ CARLA に組み込み済み（<a href="https://nvidianews.nvidia.com/news/nvidia-opens-portals-to-world-of-robotics-with-new-omniverse-libraries-cosmos-physical-ai-models-and-ai-computing-infrastructure" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td><b>ロボット・搬送の動きを、作る前に試す</b></td><td>Isaac Sim、Mega Blueprint</td><td>ロボットセルや搬送車（AGV）の配置・動作・渋滞を仮想で確認し、教示も先に済ませる</td><td>KION・GXO の倉庫、Foxconn の新工場（<a href="https://blogs.nvidia.com/blog/mega-omniverse-blueprint-industrial-digital-twins/" target="_blank" rel="noopener">NVIDIA</a>）、トヨタ、FANUC</td></tr>
<tr><td><b>外観検査 AI の学習画像を、仮想で作る</b></td><td>Replicator、Cosmos</td><td>不良品の写真が集まらない検査でも、CAD に傷や汚れを付けた画像を大量に作って学習させる</td><td>Siemens：検査 AI の立ち上げが約5倍速く（数か月→数日）（<a href="https://blogs.nvidia.com/blog/siemens-omniverse-replicator-aws-synthetic-data-generation/" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
<tr><td><b>どこからでも同じ3Dを見る</b></td><td>Kit App Streaming、XR</td><td>客先や現場とブラウザで同じ3D画面を見る。重い3DもサーバーのGPUで描いて配信する</td><td>Apple Vision Pro への配信（<a href="https://blogs.nvidia.com/blog/omniverse-apple-vision-pro/" target="_blank" rel="noopener">NVIDIA</a>）</td></tr>
</tbody></table></div>
<h3>実際に使ってみた（予測する・学ぶ／現実を取り込む）</h3>
<div class="tw"><table><thead><tr><th>道具</th><th>結果</th><th>一言でいうと</th></tr></thead><tbody>
<tr><td>Replicator</td><td><span class="tag t-ok">動いた</span></td><td>CAD に疑似の傷を付けた検査 AI 用の画像16枚＋ラベルを約1分で自動作成</td></tr>
<tr><td>センサ・実験値</td><td><span class="tag t-ok">動いた</span></td><td>熱電対4点を解析結果の上に置き、時間ごとのずれ（残差）を自動計算</td></tr>
<tr><td>PhysicsNeMo</td><td>{{PNEMO_TAG}}</td><td>{{PNEMO_ONE}}</td></tr>
<tr><td>CAE Blueprint</td><td><span class="tag t-part">公式版は不可</span></td><td>公式の参照例は GPU メモリ 16GB 以上が必要（このPCは 8GB）。中身（AI 代理モデル＋Omniverse 表示）を自前データで小さく再現</td></tr>
<tr><td>Cosmos</td><td><span class="tag t-part">このPCでは不可</span></td><td>最小のモデルでも動画生成に GPU メモリ約 32.5GB が必要（<a href="https://huggingface.co/nvidia/Cosmos-Predict2.5-2B" target="_blank" rel="noopener">Hugging Face</a>）</td></tr>
</tbody></table></div>
{fig("22_Replicatorで検査AI用の画像を生成.png","Replicatorで検査AI用の画像を自動生成","Replicator：カメラ位置・照明をランダムに変え、表面の違う場所に疑似の傷を置いて撮影。製品と傷の位置（枠）と領域のラベルも自動で保存。不良品の写真が集まらない検査でも、学習用の画像を用意できる。")}
{fig("23_センサ値を同じ世界で比べる.png","センサ値を解析と同じ世界で比べる","センサ・実験値：熱電対（白い輪の球）を解析結果の上に置き、球の色＝測った温度。下のグラフは解析との差（残差）。実験値が無いため、解析値にノイズ0.1℃を加えたものを実測の代わりにした（データ同化の双子実験と同じ考え方）。実データなら CSV を差し替えるだけ。")}
{{PNEMO_BLOCK}}
<div class="note"><b>必要な環境：</b>「解析を数秒で予測」の公式デモ（流体）は、GPU メモリ 16GB 以上（軽量版）〜 80GB 級（AI を動かす版）が必要。今回の PC（8GB）では動かない。AI の学習には過去の解析結果（数十〜数百ケース）も要る。</div>
</section>''')

    S.append(f'''<section id="b1"><h2><span class="k">うれしいこと 1</span>別々のソフトの結果が、1つの画面で見られる</h2>
{ba("設計は CAD、流体は OpenFOAM、構造は FrontISTR。それぞれの画面をスクショして資料に貼り、会議で見比べる。",
    "CAD の形・温度・変形が <b>1つの3D画面</b>に並ぶ。資料を作らずに、その画面を開いて回したり時間を動かしたりしながら話せる。")}
<div class="proof"><span class="lab">やってみた</span>
<p>CAD（試験体とヒーター）、OpenFOAM の温度、FrontISTR の変形を、Omniverse の1つの画面にまとめました。下のスライダーを動かすと、0〜600秒の変化が見られます（Omniverse の画面をそのまま保存したもの）。</p></div>
<div class="demo" id="demo">
<img id="demoImg" src="{fr_uris[3]}" alt="Omniverseの画面：左がCAD、右が温度と変形の結果">
<div class="ctrl">
<label for="t" class="mono now" id="now">300 秒</label>
<input type="range" id="t" min="0" max="{len(frames)-1}" step="1" value="3">
<div class="state" id="state"></div>
</div>
<div class="cbar"><span class="mono">20.0℃</span><i aria-hidden="true"></i><span class="mono">25.8℃</span></div>
<p class="who" style="margin:.6em 0 0">左＝CAD（灰色の試験体、橙のヒーター）。右＝解析結果（色＝温度、形＝変形を500倍に拡大）。ヒーター15Wは0〜300秒だけON。</p>
</div>
<p class="who">うれしい人：<b>設計・解析・上司</b>（同じ画面で話せる）、<b>解析担当</b>（会議資料づくりが減る）</p>
</section>''')

    S.append(f'''<section id="b2"><h2><span class="k">うれしいこと 2</span>原因と結果が、1つの物体でわかる</h2>
{ba("温度分布は流体の画面、変形は構造の画面。「ここが熱いから、こう曲がる」は担当者の頭の中でつなぐしかない。",
    "<b>色＝温度、形＝変形</b>を同じ物体に重ねる。原因（熱）と結果（変形・応力）の関係が、専門外の人にも一目で伝わる。")}
<div class="proof"><span class="lab">やってみた</span>
<p>OpenFOAM の温度を FrontISTR の形に載せ、1つの物体にしました。そこから次のことが読み取れます。</p></div>
<div class="kpis">
<div class="kpi"><div class="v mono">25.8℃</div><div class="l">最高温度（300秒）</div></div>
<div class="kpi"><div class="v mono">6.5 µm</div><div class="l">最大変位（髪の毛の約1/10）</div></div>
<div class="kpi"><div class="v mono">1.72 MPa</div><div class="l">最大応力。ヒーターOFF後はほぼ0</div></div>
<div class="kpi"><div class="v mono">0.03℃</div><div class="l">載せた温度の誤差（最大）。正しく重なっている</div></div>
</div>
<div class="two">
{fig("13_変形の断面.png","ヒーター側の外面の変形","ヒーター側だけ熱い間は円筒が反る。温度が均一になると反りは消え、一様に膨らんだまま。")}
{fig("14_熱と変形と応力の時間変化.png","温度・変位・応力の時間変化","温度差がある間だけ応力が出る。温度差が消えると応力も消える。")}
</div>
<p class="who">うれしい人：<b>設計</b>（なぜ変形するかがわかる）、<b>上司・他部署</b>（専門外でも結果が読める）</p>
</section>''')

    S.append(f'''<section id="b3"><h2><span class="k">うれしいこと 3</span>CADと解析結果が、位置合わせなしで重なる</h2>
{ba("「単位は mm？ m？」「原点はどこ？」「どれが最新の形？」を、担当者どうしで口頭やメールで確認する（すり合わせ）。",
    "全部を <b>共通の3D形式（USD）</b>にそろえて持つ。単位・位置・時間がファイルに書いてあるので、読み込むだけで重なる。")}
<div class="proof"><span class="lab">やってみた</span>
<p>CAD（STEP）を共通形式に変換して、解析結果と同じ画面に置きました。<b>位置合わせは一切不要</b>で、変換した形の体積は設計値と一致（317,703 mm³）。CATIA・3DEXPERIENCE の形状も NVIDIA 公式の変換で同じように取り込めます。</p></div>
{fig("10_ツールは今のままUSDで1か所に集める.png","ツールは今のまま、結果だけ共通形式で集める図","設計は CATIA、解析は OpenFOAM などのまま。結果だけを共通形式にして1か所に集める。")}
<h3>ツールは切り離してよい：たとえば主系統は MODSIM、研究開発は OpenFOAM・自作ソルバ</h3>
<p>左側のツールは、部門や目的ごとに自由に選べます。統一するのは <b>「共通形式（USD）で出す」と「ルール（単位・座標・時間・名前・版）」</b>だけです。</p>
{fig("20_ツールは自由_ルールでつなぐ.png","ツールは自由に選び、共通形式とルールでつなぐ構成図","① ツールは自由に選ぶ ② 出口の約束だけ統一 ③ 1つの世界に重なる ④ Omniverse・AI・PLM で使う。")}
<div class="tw"><table><thead><tr><th>部門・目的</th><th>ツール（例）</th><th>共通形式への出し方</th></tr></thead><tbody>
<tr><td>設計・量産の主系統</td><td>3DEXPERIENCE（MODSIM：CATIA＋SIMULIA）</td><td>形状は NVIDIA 公式の変換（.3dxml／.CATPart）。解析結果は Abaqus 形式で書き出してから変換（公式の直接変換は未確認）</td></tr>
<tr><td>研究開発</td><td>OpenFOAM・FrontISTR・自作ソルバ</td><td>変換プログラムで出力（今回実証）。自作ソルバは出力部分に USD 書き出しを足す</td></tr>
<tr><td>実験・計測</td><td>熱電対・ひずみゲージ・画像（CSV・Excel）</td><td>測定点の座標と時刻をつけて USD に置く</td></tr>
<tr><td>工場・設備</td><td>設備 CAD・ロボット・写真スキャン</td><td>CAD 変換、ロボットのモデル、写真からの3D化（NuRec）</td></tr>
</tbody></table></div>
<p>MODSIM は「ダッソー製品の中」で設計と解析を1つにまとめる仕組み、共通形式（USD）は「会社・ソフトをまたいで」まとめる仕組みです。両方を組み合わせれば、<b>主系統は MODSIM で固めつつ、研究開発は速くて自由なツールで進め、結果は同じ世界で比べる</b>ことができます。</p>
<div class="note"><b>逆に言うと</b>、ルールがそろっていないと重ならない。今回も、単位の違いで大きさが1000倍になる、時間の刻みの違いで時刻がずれる、を経験した。<b>導入でいちばん手間がかかるのは、この「データのルールづくり」</b>。</div>
<p class="who">うれしい人：<b>全員</b>（確認のやりとり＝すり合わせが減る）</p>
</section>''')

    S.append(f'''<section id="b4"><h2><span class="k">うれしいこと 4</span>確認・報告を AI に任せられる</h2>
{ba("結果を開いて、最大値を探して、許容値と比べて、報告書に転記する。ソフトごとに形式が違うので、自動化しにくい。",
    "データが共通形式でそろうので、<b>AI やプログラムがまとめて読める</b>。比較・判定・報告書・検算を自動で回せる。")}
<div class="proof"><span class="lab">やってみた</span>
<p>共通形式にした結果から、合否判定つきのレポートを <b>0.65秒</b>で自動作成しました。温度を重ねたときの誤差（最大0.03℃）の検算も自動です。</p></div>
{fig("w:13_auto_report.png","熱・構造の自動判定レポート","自動作成したレポート。画像内の「手作業30〜60分」は見積もりで、実測ではない。",1100)}
<p class="who">うれしい人：<b>解析担当</b>（繰り返し作業が減る）、<b>管理職</b>（人を増やさずに仕事量を増やせる）</p>
</section>''')

    S.append(f'''<section id="b5"><h2><span class="k">うれしいこと 5（これから）</span>作る前に、仮想で確かめる</h2>
{ba("設備やラインは、実物を作ってから問題に気づき、止めて直す。ロボットの動きは実機を止めて教える。",
    "工場・設備・ロボットも同じ3D画面に置き、<b>作る前・止める前に仮想で試す</b>。これが Omniverse の本来の目的。")}
<p>今回はここまで進んでいません。他社はこの段階で使っています（<a href="#cases">他社事例</a>）。</p>
</section>''')

    S.append('''<section id="start"><h2><span class="k">費用と確認事項</span>費用と、確認するべき事項</h2>
<div class="tw"><table><thead><tr><th>項目</th><th>内容</th></tr></thead><tbody>
<tr><td>ソフト</td><td><b>0円</b>。2026年5月から商用・本番利用も無料</td></tr>
<tr><td>保証つきサポート</td><td>必要なときだけ有料（NVIDIA AI Enterprise、約4,500ドル／GPU／年・参考価格）</td></tr>
<tr><td>必要なもの</td><td>RTX GPU 搭載の Windows PC、担当者の時間、データのルールづくり</td></tr>
<tr><td><b>今のツール</b></td><td><b>そのまま使う。競合せず、シームレスにつないで共存する</b>（CATIA・3DEXPERIENCE・解析ソフト・自作ソルバ）</td></tr>
</tbody></table></div>
<div class="ask">
<h3>確認するべき事項</h3>
<ol><li>目的：1人あたりの仕事量を2〜3倍にすることか</li>
<li>一元化の範囲：図面・部品表／解析結果／工場・設備のどこまでか</li>
<li>AI エージェント：業務で使える環境（ツール・データへの権限・社内ルール）があるか</li>
<li>効果の測り方：今の作業時間を把握しているか（比べる基準）</li>
<li>試行の規模：RTX GPU 搭載 PC 1台・社外秘でないモデル1件で足りるか</li></ol>
</div>
</section>''')

    S.append(f'''<section id="done"><h2><span class="k">試したこと</span>RTX GPU 搭載 PC 1台での試行（1日）</h2>
<h3>試した結果</h3>
<ul>
<li><b>できた：</b>流体（OpenFOAM の温度）・構造（FrontISTR の変形）・CAD を、Omniverse の1つの画面にまとめた。「温まる → 反る → 均一に膨らむ」が1つの物体で0〜600秒動く。</li>
<li><b>見るだけなら今のツールで十分：</b>表示だけなら ParaView でもきれいに見える。Omniverse の価値は、集める・重ねる・現場とつなぐところにある。</li>
<li><b>生産性を上げる本体：</b>共通形式でそろえたデータと AI エージェントの組み合わせ。Omniverse は、その結果を人に見せ、現場とつなぐ道具。</li>
<li><b>一番手間がかかるのは：</b>費用ではなく、データのルールづくり（単位・時間・名前）。</li>
</ul>
<h3>試した手順</h3>
<ol class="steps">
<li><span class="n mono">1</span><div>解析結果（OpenFOAM・FrontISTR）を共通の3D形式（USD）に変換<div class="r"><span class="tag t-ok">成功</span> 変換プログラムを作成。単位の落とし穴（1000倍）を発見して対策</div></div></li>
<li><span class="n mono">2</span><div>結果から合否レポートを自動作成<div class="r"><span class="tag t-ok">成功</span> 0.65秒</div></div></li>
<li><span class="n mono">3</span><div>GPU ドライバを更新し、GPU 計算を試す<div class="r"><span class="tag t-ok">成功</span> 簡単な熱計算で CPU の約109倍（条件つき。解析ソフトがそのまま速くなるわけではない）</div></div></li>
<li><span class="n mono">4</span><div>Omniverse（NVIDIA 公開の CAE 向けアプリ kit-cae）をビルドして起動<div class="r"><span class="tag t-part">WSLでは表示不可</span> → <span class="tag t-ok">Windowsで成功</span> RTX で表示（30〜95FPS）</div></div></li>
<li><span class="n mono">5</span><div>Omniverse で温度分布を時間で動かす<div class="r"><span class="tag t-ok">成功</span> 黒画面・一色・時刻ずれ、の3つを解決</div></div></li>
<li><span class="n mono">6</span><div>温度を構造の形に重ね、CAD も同じ画面へ<div class="r"><span class="tag t-ok">成功</span> 温度の誤差は最大0.03℃、CAD の体積は設計値と一致</div></div></li>
<li><span class="n mono">7</span><div>水槽の昇温解析（ParaView で断面を見ていたもの）を Omniverse で立体表示<div class="r"><span class="tag t-ok">成功</span> 縦と床の断面・配管を同時に斜め上から。時刻ごとに三角形の並びが変わる落とし穴を解決</div></div></li>
<li><span class="n mono">8</span><div>Replicator で外観検査 AI 用の画像を自動生成<div class="r"><span class="tag t-ok">成功</span> 疑似の傷つき画像16枚＋ラベルを約1分</div></div></li>
<li><span class="n mono">9</span><div>熱電対（センサ）の値を解析と同じ3D世界に置いて比べる<div class="r"><span class="tag t-ok">成功</span> 4点の残差を時間ごとに自動計算（実測の代わりに解析値＋ノイズ）</div></div></li>
<li><span class="n mono">10</span><div>PhysicsNeMo で AI 代理モデル：条件を変えた解析（ヒーターの強さ6条件、ON 時間7条件）を実際に回して学習し、学習していない条件で答え合わせ<div class="r"><span class="tag t-ok">成功</span> 強さを変える問題は直線でつなぐだけでも当たる（AI 不要）。ON 時間を変える問題では AI 0.2%、直線つなぎ 4.6% で AI が優位</div></div></li>
<li><span class="n mono">11</span><div>3DA：部品の面に公差をデータとして付け、測定点と経路を自動作成<div class="r"><span class="tag t-ok">成功</span> 公差一覧をプログラムが自動で読み出し、24点の測定計画を作成</div></div></li>
<li><span class="n mono">12</span><div>他社事例・費用・ほかのツール（CATIA・3DEXPERIENCE）との関係を調査<div class="r">本資料と連番資料（00〜15）にまとめた</div></div></li>
</ol>
{fig("08_Omniverseで温度分布を見る.png","Omniverseで温度分布を表示","手順5：Omniverse で温度を時間で動かした画面。")}
{fig("21_Omniverseで水槽内部の水温.png","Omniverseで水槽内部の水温を立体表示","同じ水槽の昇温解析（OpenFOAM）を Omniverse で表示。縦の断面と床近くの断面を同時に、配管と一緒に斜め上から見られる。ParaView では断面を1枚ずつ真正面から見ていた。")}
</section>''')

    S.append(f'''<footer>作成 2026-09-26・更新 2026-09-28 ／ 詳しい記録：D:\\work\\002_CAE\\Omniverse\\docs（連番資料 00〜27）／ 再作成：docs/html/make_report.py</footer>
</div>
<script>
(function(){{
  var F=[{js_frames}];
  var r=document.getElementById('t'),im=document.getElementById('demoImg'),now=document.getElementById('now'),st=document.getElementById('state');
  function show(i){{var f=F[i];im.src=f.src;now.textContent=f.t+' 秒';
    st.innerHTML=f.s+(f.t<300?'<span class="heater on">ヒーターON</span>':'<span class="heater off">ヒーターOFF</span>');}}
  r.addEventListener('input',function(){{show(+r.value)}});show(+r.value);
}})();
</script>
</body></html>''')
    html = '\n'.join(S).replace('{PNEMO_TAG}', PNEMO['tag']).replace('{PNEMO_ONE}', PNEMO['one']).replace('{PNEMO_BLOCK}', PNEMO['block'])
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f'saved {OUT}  {os.path.getsize(OUT)/1e6:.1f} MB')


if __name__ == '__main__':
    build()

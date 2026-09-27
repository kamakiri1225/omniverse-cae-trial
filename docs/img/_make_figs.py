# -*- coding: utf-8 -*-
"""docs/img の説明図（06・07・09）を作り直すスクリプト
実行: cd docs/img && ../../.venv/bin/python _make_figs.py
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageDraw, ImageFont

FP = '/mnt/c/Windows/Fonts/meiryo.ttc'
fm.fontManager.addfont(FP)
plt.rcParams['font.family'] = fm.FontProperties(fname=FP).get_name()


def fig06():
    steps = [('Lv1 共通の言葉にする', 'CAE結果をUSDに変換\n（OpenFOAM・FrontISTR）', '● できた', '#2e7d32'),
             ('Lv2 1つの世界に集める', '流体＋構造＋CADを\n同じ座標・同じ時間で1つに', '● ほぼできた\n（熱→変形＋CAD）', '#558b2f'),
             ('Lv3 その場で回す', 'AIの代理モデルで解析を秒単位に\n見ながら設計を変える', '○ これから\n（CAE Blueprint）', '#f9a825'),
             ('Lv4 現実とつなぐ', '工場・設備・センサと同期\n＝デジタルツイン', '○ これから\n（BMW・Foxconn・Siemens）', '#ef6c00'),
             ('Lv5 AIが仮想世界で練習', 'ロボット教示・自律化を\n仮想空間で先に済ませる', '○ これから\n（FANUC・トヨタ・オムロン）', '#c62828')]
    fig, ax = plt.subplots(figsize=(15, 7.2)); ax.set_xlim(0, 15); ax.set_ylim(0, 7.6); ax.axis('off')
    for i, (t, d, s, c) in enumerate(steps):
        x = 0.3 + i * 2.9; y = 0.4 + i * 1.15
        ax.add_patch(FancyBboxPatch((x, y), 2.7, 1.05, boxstyle='round,pad=0.02', fc=c, ec='none'))
        ax.text(x + 1.35, y + 0.52, t, ha='center', va='center', color='white', fontsize=13)
        ax.text(x + 1.35, y + 1.55, d, ha='center', va='center', fontsize=11)
        ax.text(x + 1.35, y - 0.05, s, ha='center', va='top', fontsize=10.5, color=c)
    ax.text(0.3, 7.25, '今の到達点と、Omniverseが目指す世界', fontsize=19)
    ax.text(0.3, 6.75, 'NVIDIAが掲げる方向：「現実で作る前に、仮想世界で設計・検証・運用・AI訓練まで済ませる」（OpenUSDが共通言語）', fontsize=11.5, color='#444')
    ax.text(1.0, 3.6, '今はこの\n1〜2段目', fontsize=14, color='#2e7d32')
    fig.savefig('06_今日の位置とOmniverseの目指す世界.png', dpi=130, bbox_inches='tight'); plt.close()


def fig07():
    cases = [('BMW（自動車・工場計画）', '紙・個別ツールで\n工場ラインを計画', '全工場を仮想で計画・検証\n計画コスト 約30%減（NVIDIA発表）'),
             ('トヨタ（自動車・鍛造ロボ）', '実機を止めて\nロボットを教示', '仮想空間で教示・検証\n（SCSK事例）'),
             ('オムロン（FA・制御）', '実機を組んでから\n制御を確認', '制御ソフトと物理シミュを直結\n60FPSで挙動確認（GTC2025）'),
             ('FANUC（産業ロボット）', 'ROBOGUIDEで\n単体シミュレーション', 'Isaac Sim/Omniverseと連携\nフィジカルAIへ（2026年3月）'),
             ('DMG森精機（工作機械）', '機械が届いてから\nプログラムを試す', '機械の仮想コピーで先に確認\n立ち上げ最大40%短縮 ※Siemens基盤'),
             ('Siemens×PepsiCo（工場）', '現場で問題が\n見つかる', '導入前に問題の約90%を発見\n処理量+20%（CES2026発表）'),
             ('CAE各社（Ansys等）', '解析は数時間\n→結果を後で見る', 'AI代理モデル＋Omniverseで\n対話的に結果を見る（CAE Blueprint）')]
    fig, ax = plt.subplots(figsize=(15, 9.6)); ax.set_xlim(0, 15); ax.set_ylim(0, len(cases) * 1.3 + 1.2); ax.axis('off')
    Y = len(cases) * 1.3 + 0.6
    ax.text(0.2, Y + 0.15, '他社で「何がどう変わったか」— Before → After', fontsize=19)
    ax.text(4.6, Y - 0.45, 'Before（従来）', fontsize=13, color='#777', ha='center')
    ax.text(11.2, Y - 0.45, 'After（仮想で先に確かめる）', fontsize=13, color='#1565c0', ha='center')
    for i, (n, b, a) in enumerate(cases):
        y = Y - 1.6 - i * 1.3
        ax.text(0.2, y + 0.5, n, fontsize=12.5, va='center')
        ax.add_patch(FancyBboxPatch((3.2, y), 2.9, 1.0, boxstyle='round,pad=0.02', fc='#eeeeee', ec='none'))
        ax.text(4.65, y + 0.5, b, ha='center', va='center', fontsize=11)
        ax.annotate('', xy=(8.4, y + 0.5), xytext=(6.3, y + 0.5), arrowprops=dict(arrowstyle='-|>', lw=2.5, color='#1565c0'))
        ax.add_patch(FancyBboxPatch((8.6, y), 5.3, 1.0, boxstyle='round,pad=0.02', fc='#e3f2fd', ec='none'))
        ax.text(11.25, y + 0.5, a, ha='center', va='center', fontsize=11)
    ax.text(0.2, 0.05, '※数値は各社・NVIDIAの公表値（自社検証ではない）。工作機械メーカー（DMG森精機・マザック）は自社/Siemensの仕組みで、Omniverse利用の公開事例は未確認。',
            fontsize=10, color='#a00')
    fig.savefig('07_他社事例_何がどう変わったか.png', dpi=130, bbox_inches='tight'); plt.close()


def wrap(d, text, font, width):
    """日本語の折り返し（行頭に句読点が来ないようにする）"""
    import re
    lines, line = [], ''
    for ch in re.findall(r'[A-Za-z0-9.%]+|.', text):   # 英単語は途中で切らない
        if d.textlength(line + ch, font=font) > width:
            if ch in '。、）」':
                line += ch; lines.append(line); line = '　'; continue
            lines.append(line); line = '　'
        line += ch
    lines.append(line)
    return lines


def fig09():
    F = lambda s, b=False: ImageFont.truetype('/mnt/c/Windows/Fonts/' + ('meiryob.ttc' if b else 'meiryo.ttc'), s)
    W, pad = 1800, 60
    out = Image.new('RGB', (W, 6000), 'white'); d = ImageDraw.Draw(out)
    d.rectangle((0, 0, W, 150), fill='#1565c0')
    d.text((pad, 28), 'NVIDIA Omniverse 試行報告（1枚版）', font=F(56, True), fill='white')
    d.text((pad, 100), '2026-09-26 個人PCで試行／練習用のCAEサンプル（OpenFOAM・FrontISTR・CAD）を使用', font=F(28), fill='#e3f2fd')
    y = 180
    d.text((pad, y), '結論', font=F(40, True), fill='#1565c0'); y += 60
    for s in ['① 流体（温度）・構造（変形）・CAD を、Omniverse の1つの画面にまとめられた。「温まる → 反る → 均一に膨らむ」が1つの物体で動いて見える。',
              '② ただし「見るだけ」なら今の ParaView で十分。価値は、CAD・設備と同じ世界に置く／AIで解析を速くする／工場とつなぐ、の先にある。',
              '③ AIに使わせるだけなら、まず「データを共通形式（USD）にする」だけで始められる（無料・NVIDIA製品も不要）。Omniverse は人に見せる段階で足す。',
              '④ ソフト代は 0円（2026年5月から商用も無料。保証付きサポートだけ有料）。一番の壁は費用ではなくデータ整理（単位・時間・名前のルール）。']:
        for ln in wrap(d, s, F(30), W - 2 * pad - 20):
            d.text((pad + 10, y), ln, font=F(30), fill='black'); y += 44
        y += 14

    def put(path, title, y):
        d.text((pad, y), title, font=F(40, True), fill='#1565c0'); y += 62
        im = Image.open(path).convert('RGB'); w = W - 2 * pad; im = im.resize((w, int(im.height * w / im.width)))
        out.paste(im, (pad, y)); return y + im.height + 40
    y = put('12_CADと熱変形を1つのシーンで.png', '実際の画面（Omniverse）：左＝CAD、右＝解析結果（色＝温度、形＝変形×500）', y)
    y = put('06_今日の位置とOmniverseの目指す世界.png', '今どこにいるか（Omniverseが目指す世界の1〜2段目）', y)
    y = put('07_他社事例_何がどう変わったか.png', '他社事例（自動車・FA・ロボット・工作機械）', y)
    d.rectangle((pad, y, W - pad, y + 290), fill='#fff8e1', outline='#f9a825', width=3)
    d.text((pad + 30, y + 20), '確認するべき事項', font=F(38, True), fill='#e65100')
    for i, s in enumerate(['・目的：1人あたりの仕事量を2〜3倍にすることか　・一元化の範囲：図面・部品表／解析結果／工場',
                           '・AIエージェントを業務で使える環境があるか　・効果の測り方：今の作業時間を把握しているか',
                           '・試行の規模：RTX GPU 搭載 PC 1台・社外秘でないモデル1件で足りるか']):
        d.text((pad + 30, y + 85 + i * 60), s, font=F(30), fill='black')
    y += 330
    out.crop((0, 0, W, y)).save('09_上司説明用_1枚版.png')


if __name__ == '__main__':
    fig06(); fig07(); fig09(); print('done')

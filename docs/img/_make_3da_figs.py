# -*- coding: utf-8 -*-
"""3DA の説明図（25・26）：Omniverse で描いた部品の画像に、幾何公差の枠を重ねる
前提：samples/20_3da_part_to_usd.py → Omniverse で _work/20_3da_part_f00.png / 20_3da_measure_f00.png を撮影
実行：cd docs/img && ../../.venv/bin/python _make_3da_figs.py"""
import json, numpy as np
from PIL import Image, ImageDraw, ImageFont
W_ = '../../_work/'
J = json.load(open(W_ + '20_3da_anchor.json', encoding='utf-8'))
F = lambda s, b=False: ImageFont.truetype('/mnt/c/Windows/Fonts/' + ('meiryob.ttc' if b else 'meiryo.ttc'), s)
BLUE = (27, 63, 145)
eye, tgt = np.array(J['eye']), np.array(J['target']); up = np.array([0, 0, 1.])
fw = (tgt - eye) / np.linalg.norm(tgt - eye); rt = np.cross(fw, up); rt /= np.linalg.norm(rt); uu = np.cross(rt, fw)


def proj(p, W, H, ox, oy):
    v = np.array(p) - eye; x, y, z = v @ rt, v @ uu, v @ fw
    k = J['focal'] / (J['haperture'] / 2)
    return (ox + (k * x / z + 1) / 2 * W, oy + (1 - k * y / z * (W / H)) / 2 * H)


def sym(d, kind, x, y, h):
    """公差記号を線で描く（フォントに無い記号も正しく出すため）"""
    cx, cy = x + h / 2, y + h / 2; r = h * 0.3
    if kind == '⌖':
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=BLUE, width=3)
        d.line((cx - r * 1.5, cy, cx + r * 1.5, cy), fill=BLUE, width=3); d.line((cx, cy - r * 1.5, cx, cy + r * 1.5), fill=BLUE, width=3)
    elif kind == '⊥':
        d.line((cx - r * 1.2, cy + r, cx + r * 1.2, cy + r), fill=BLUE, width=3); d.line((cx, cy - r * 1.2, cx, cy + r), fill=BLUE, width=3)
    elif kind == '▱':
        d.polygon([(cx - r * 1.3, cy + r * 0.7), (cx + r * 0.6, cy + r * 0.7), (cx + r * 1.3, cy - r * 0.7), (cx - r * 0.6, cy - r * 0.7)], outline=BLUE, width=3)


def frame(d, x, y, kind, cells, fs=30):
    h = 52; d.rectangle((x, y, x + h, y + h), fill='white', outline=BLUE, width=3); sym(d, kind, x, y, h); x0 = x + h
    for c in cells:
        w = int(d.textlength(c, font=F(fs))) + 28
        d.rectangle((x0, y, x0 + w, y + h), fill='white', outline=BLUE, width=3)
        d.text((x0 + w / 2, y + h / 2), c, font=F(fs), fill=BLUE, anchor='mm'); x0 += w
    return x0, y + h


def leader(d, a, b):
    d.line((a, b), fill=BLUE, width=3); d.ellipse((b[0] - 8, b[1] - 8, b[0] + 8, b[1] + 8), fill=BLUE)


def datum(d, letter, p, box_xy):
    x, y = box_xy; s = 52
    d.line(((x + s / 2, y + s), p), fill=BLUE, width=3)
    d.polygon([(p[0] - 14, p[1] + 2), (p[0] + 14, p[1] + 2), (p[0], p[1] - 22)], fill=BLUE)
    d.rectangle((x, y, x + s, y + s), fill='white', outline=BLUE, width=3); d.text((x + s / 2, y + s / 2), letter, font=F(32), fill=BLUE, anchor='mm')


# ===== 25：3DA の例 =====
img = Image.open(W_ + '20_3da_part_f00.png').convert('RGB'); W, H = img.size
PADL, PADR, PADT, PADB = 520, 620, 170, 330
can = Image.new('RGB', (W + PADL + PADR, H + PADT + PADB), 'white'); can.paste(img, (PADL, PADT)); d = ImageDraw.Draw(can)
A = {k: proj(v, W, H, PADL, PADT) for k, v in J['anchor'].items()}; D = {k: proj(v, W, H, PADL, PADT) for k, v in J['datum'].items()}
x1, y1 = frame(d, 60, 640, '▱', ['0.02']); leader(d, (x1, 666), A['Face_BaseTop']); datum(d, 'D', D['D'], (150, 1020))
x1, y1 = frame(d, 2380, 260, '⊥', ['0.03', 'D']); leader(d, (2380, 286), A['Face_WallFront']); datum(d, 'E', D['E'], (2480, 420))
d.text((440, 280), '2X  φ12 ±0.05', font=F(32), fill=BLUE)
x1, y1 = frame(d, 440, 330, '⌖', ['φ0.1', 'D', 'E', 'F']); leader(d, (560, 382), A['Face_Pin1']); leader(d, (700, 382), A['Face_Pin2'])
x1, y1 = frame(d, 2380, 900, '⊥', ['0.03', 'D', 'E']); leader(d, (2380, 926), A['Face_RightSide']); datum(d, 'F', D['F'], (2480, 1110))
d.text((40, 20), '3DA の例：寸法と幾何公差を、3Dモデルの「面」に直接付ける', font=F(46, True), fill=(23, 34, 44))
d.text((40, 84), 'Omniverse で表示した部品（FreeCAD で作成・説明用）に、各面に結びついた公差を表示', font=F(28), fill=(81, 96, 109))
y = H + PADT + 40
for s in ['平面度 0.02 ／ 基準D：ベース上面の凹凸を 0.02 mm 以内に。この面を基準「D」にする',
          '直角度 0.03（Dに対して）／ 基準E：立ち壁の前面を D に対して直角に（ずれ 0.03 mm 以内）。基準「E」にする',
          '位置度 φ0.1（D・E・F 基準）：ピン2本の中心を、D・E・F から測って直径 0.1 mm の範囲内に（ピン径 φ12 ±0.05）',
          '● の面に公差が結びついている → 機械が「どの面に何の公差か」をそのまま読める（Semantic PMI）']:
    d.text((60, y), s, font=F(30), fill=(23, 34, 44)); y += 58
can.save('25_3DAの例_公差を3Dの面に付ける.png'); print('25', can.size)

# ===== 26：公差 → 測定点・経路の自動作成 =====
img = Image.open(W_ + '20_3da_measure_f00.png').convert('RGB')
can = Image.new('RGB', (W + 900, H + 220), 'white'); can.paste(img, (0, 140)); d = ImageDraw.Draw(can)
d.text((30, 20), '3DA の使い道：公差から「どこを・どの順に測るか」を自動で作り、測定機が自動で測る', font=F(44, True), fill=(23, 34, 44))
d.text((30, 82), '黄色＝公差ごとに自動で決めた測定点（24点）、緑＝プローブの動き（面の外から近づいて触り、離れる）', font=F(28), fill=(81, 96, 109))
flow = [('① 3DA', '公差とデータムが面に\n結びついた3Dモデル', BLUE), ('② 測定計画を自動作成', '公差ごとの測定点と\n触る順番（緑の線）', (44, 154, 85)),
        ('③ 測定機が自動で測る', '人が図面を読んで\nプログラムを作らない', (106, 63, 160)), ('④ 結果を戻す', '合否を 3DA・共通の\n3D世界（USD）へ', (196, 71, 29))]
for i, (t, s, c) in enumerate(flow):
    x0, y0 = W + 60, 180 + i * 250
    d.rounded_rectangle((x0, y0, x0 + 780, y0 + 200), 18, fill='white', outline=c, width=4)
    d.text((x0 + 390, y0 + 50), t, font=F(36, True), fill=c, anchor='mm'); d.multiline_text((x0 + 390, y0 + 132), s, font=F(28), fill=(23, 34, 44), anchor='mm', align='center')
    if i < 3:
        d.polygon([(x0 + 370, y0 + 212), (x0 + 410, y0 + 212), (x0 + 390, y0 + 240)], fill=(150, 150, 150))
can.save('26_3DAから測定を自動化.png'); print('26', can.size)

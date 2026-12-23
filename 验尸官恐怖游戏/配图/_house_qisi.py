"""《起死回生之夜》老宅平面图：一层、二层、地下室。

画法参照建筑平面图：定位轴线、尺寸标注（毫米）、墙体涂黑、门画开启线、窗画四条线、楼梯标上下。
格局参照维多利亚式两层老宅：客厅带凸窗和壁炉，中间一条长走廊，楼梯间，后面单层的厨房翼。

坐标单位是米，(0, 0) 在厨房翼的左后角；x 往右，y 往下（下方是房子正面，朝南）。
数字都是“轴线”位置，墙厚由程序自动处理。改完运行：

    python3 _house_qisi.py

会在同一个文件夹里生成 地图-起死回生之夜.svg 和 .png（PNG 用本机 Chrome 截图）。
"""
import math
import os
import pathlib
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "地图-起死回生之夜"
CHROME = os.environ.get("CHROME") or next(
    (p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 r"C:\Program Files\Google\Chrome\Application\chrome.exe") if os.path.exists(p)),
    "chrome")

S = 30                      # 1 米 = 30 像素（图上大约 1:100）
W, H = 1200, 1320
O1 = (150, 175)             # 一层的 (0, 0) 画在哪个像素
O2 = (750, 175)             # 二层
O3 = (150, 763)             # 地下室

FONT = "PingFang SC, Microsoft YaHei, Noto Sans SC, sans-serif"
INK, SUB, RED, WALLC, AXIS = "#1f1f1f", "#6b6b6b", "#c0392b", "#262626", "#9a9a9a"
LINE = "#333333"
IN_T = 0.10                 # 房间净面离轴线 0.10 米（内墙 0.20 厚）
EXT_T = 0.15                # 外墙外皮离轴线 0.15 米（外墙 0.25 厚）
BASE_T = 0.25               # 地下室外墙外皮（石墙 0.35 厚）

out = []


# ================================================================== 基本图形
def P(o, x, y):
    return o[0] + x * S, o[1] + y * S


def poly(o, pts, fill, stroke="none", sw=1.0, dash=None, closed=True, op=1.0):
    p = " ".join("%.1f,%.1f" % P(o, x, y) for x, y in pts)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    tag = "polygon" if closed else "polyline"
    out.append(f'<{tag} points="{p}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"{d}/>')


def rect(o, x, y, w, h, fill="#fff", stroke=LINE, sw=0.9, rx=0, dash=None):
    X, Y = P(o, x, y)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<rect x="{X:.1f}" y="{Y:.1f}" width="{w * S:.1f}" height="{h * S:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')


def circle(o, x, y, r, fill="#fff", stroke=LINE, sw=0.9):
    X, Y = P(o, x, y)
    out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def ellipse(o, x, y, rx, ry, fill="#fff", stroke=LINE, sw=0.9):
    X, Y = P(o, x, y)
    out.append(f'<ellipse cx="{X:.1f}" cy="{Y:.1f}" rx="{rx * S:.1f}" ry="{ry * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def line(o, x1, y1, x2, y2, color=LINE, sw=0.9, dash=None):
    (X1, Y1), (X2, Y2) = P(o, x1, y1), P(o, x2, y2)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<line x1="{X1:.1f}" y1="{Y1:.1f}" x2="{X2:.1f}" y2="{Y2:.1f}" stroke="{color}" stroke-width="{sw}"{d}/>')


def tpx(X, Y, s, size=12, color=INK, weight="normal", anchor="middle", rotate=0):
    r = f' transform="rotate({rotate} {X:.1f} {Y:.1f})"' if rotate else ""
    out.append(f'<text x="{X:.1f}" y="{Y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
               f'dominant-baseline="central" font-weight="{weight}" font-family="{FONT}"{r}>{s}</text>')


def t(o, x, y, s, size=12, color=INK, weight="normal", anchor="middle", rotate=0):
    tpx(*P(o, x, y), s, size, color, weight, anchor, rotate)


def rect_pts(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def offset(pts, d):
    """直角多边形整体往里缩 d 米（d 为负就往外扩）。"""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    lines_ = []
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        nx, ny = (-dy / L, dx / L) if area > 0 else (dy / L, -dx / L)
        lines_.append(("h", y1 + ny * d) if abs(dy) < 1e-9 else ("v", x1 + nx * d))
    res = []
    for i in range(n):
        a, b = lines_[i - 1], lines_[i]
        xs = a[1] if a[0] == "v" else b[1]
        ys = a[1] if a[0] == "h" else b[1]
        res.append((xs, ys))
    return res


# ================================================================== 墙、门、窗
def footprint(o, pts, outer=EXT_T):
    """整栋楼先涂成墙色，房间再在上面“挖”出来。"""
    poly(o, offset(pts, -outer), WALLC)


def floor(o, pts, kind="plain"):
    fill = {"plain": "#ffffff", "tile": "url(#tile)", "base": "#f4f3f0"}[kind]
    poly(o, offset(pts, IN_T), fill)


def _frame(ax, ay, bx, by):
    L = math.hypot(bx - ax, by - ay)
    u = ((bx - ax) / L, (by - ay) / L)
    return L, u, (-u[1], u[0])


def gap(o, ax, ay, bx, by, th=0.17, fill="#ffffff"):
    L, u, n = _frame(ax, ay, bx, by)
    poly(o, [(ax + n[0] * th, ay + n[1] * th), (bx + n[0] * th, by + n[1] * th),
             (bx - n[0] * th, by - n[1] * th), (ax - n[0] * th, ay - n[1] * th)], fill)


def door(o, ax, ay, bx, by, side=1, locked=False, th=0.17):
    """门：铰链在 A，门扇关上时从 A 到 B；side=±1 决定往墙的哪一侧开。"""
    gap(o, ax, ay, bx, by, th)
    L, u, n = _frame(ax, ay, bx, by)
    n = (n[0] * side, n[1] * side)
    c = RED if locked else LINE
    arc = [(ax + L * (math.cos(a) * n[0] + math.sin(a) * u[0]),
            ay + L * (math.cos(a) * n[1] + math.sin(a) * u[1])) for a in [i * math.pi / 32 for i in range(17)]]
    poly(o, arc, "none", c, 0.8, closed=False)
    line(o, ax, ay, ax + n[0] * L, ay + n[1] * L, c, 2.2 if locked else 1.6)


def window(o, ax, ay, bx, by, th=0.17):
    gap(o, ax, ay, bx, by, th)
    L, u, n = _frame(ax, ay, bx, by)
    for k in (-th, -th / 3, th / 3, th):
        line(o, ax + n[0] * k, ay + n[1] * k, bx + n[0] * k, by + n[1] * k, LINE, 0.8)
    for x, y in ((ax, ay), (bx, by)):
        line(o, x - n[0] * th, y - n[1] * th, x + n[0] * th, y + n[1] * th, LINE, 0.8)


def bay(o, pts, kind="plain"):
    """凸窗：pts 是外墙上的四个轴线点（两个在墙上，两个在外面）。"""
    a, b, c, d = pts
    poly(o, [(a[0], a[1]), (b[0], b[1]), (c[0], c[1]), (d[0], d[1])], "#ffffff")
    poly(o, pts, "none", WALLC, 0.25 * S, closed=False)
    for p, q in ((a, b), (b, c), (c, d)):
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        hx, hy = (q[0] - p[0]) * 0.32, (q[1] - p[1]) * 0.32
        window(o, mx - hx, my - hy, mx + hx, my + hy, 0.13)


def chimney(o, x, y, w, h):
    rect(o, x, y, w, h, WALLC, WALLC, 0.5)


# ================================================================== 家具（细线，白底）
def sofa(o, x, y, w, h, back="e", seats=3):
    rect(o, x, y, w, h, "#fff", LINE, 0.9, 3)
    tb = 0.2
    b = {"e": (x + w - tb, y, tb, h), "w": (x, y, tb, h), "n": (x, y, w, tb), "s": (x, y + h - tb, w, tb)}[back]
    rect(o, *b, "#ececec", LINE, 0.8, 2)
    for i in range(1, seats):
        if back in "ew":
            yy = y + h * i / seats
            line(o, x + (0 if back == "e" else tb), yy, x + w - (tb if back == "e" else 0), yy, LINE, 0.6)
        else:
            xx = x + w * i / seats
            line(o, xx, y + (0 if back == "s" else tb), xx, y + h - (tb if back == "s" else 0), LINE, 0.6)


def chair(o, x, y, s=0.4):
    rect(o, x, y, s, s, "#fff", LINE, 0.8, 2)


def bed(o, x, y, w, h, pillows=2):
    """床头朝北。"""
    rect(o, x, y, w, h, "#fff", LINE, 0.9, 2)
    pw = (w - 0.16) / pillows
    for i in range(pillows):
        rect(o, x + 0.08 + i * pw + 0.03, y + 0.08, pw - 0.06, 0.34, "#fff", LINE, 0.7, 3)
    line(o, x, y + h * 0.33, x + w, y + h * 0.33, LINE, 0.8)
    line(o, x, y + h * 0.33, x + w * 0.45, y + h * 0.5, LINE, 0.6)


def toilet(o, cx, cy, facing="e"):
    if facing == "e":      # 水箱靠西墙
        rect(o, cx - 0.36, cy - 0.24, 0.18, 0.48)
        ellipse(o, cx + 0.05, cy, 0.25, 0.19)
    elif facing == "w":    # 水箱靠东墙
        rect(o, cx + 0.18, cy - 0.24, 0.18, 0.48)
        ellipse(o, cx - 0.05, cy, 0.25, 0.19)
    elif facing == "n":    # 水箱靠南墙
        rect(o, cx - 0.24, cy + 0.18, 0.48, 0.18)
        ellipse(o, cx, cy - 0.05, 0.19, 0.25)
    else:                  # 朝南，水箱靠北墙
        rect(o, cx - 0.24, cy - 0.36, 0.48, 0.18)
        ellipse(o, cx, cy + 0.05, 0.19, 0.25)


def tub(o, x, y, w, h):
    rect(o, x, y, w, h, "#fff", LINE, 0.9, 4)
    rect(o, x + 0.08, y + 0.08, w - 0.16, h - 0.16, "#fff", LINE, 0.6, 8)


def sink(o, x, y, w, h):
    rect(o, x, y, w, h)
    ellipse(o, x + w / 2, y + h / 2, w * 0.3, h * 0.3)


def shelf(o, x, y, w, h):
    rect(o, x, y, w, h)
    if w > h:
        line(o, x, y + h / 2, x + w, y + h / 2, LINE, 0.5)
    else:
        line(o, x + w / 2, y, x + w / 2, y + h, LINE, 0.5)


def crate(o, x, y, s):
    rect(o, x, y, s, s)
    line(o, x, y, x + s, y + s, LINE, 0.5)
    line(o, x + s, y, x, y + s, LINE, 0.5)


def flight(o, x1, x2, y1, y2, step=0.28, upto=None):
    """沿 x 方向的一跑楼梯；upto 给了就只画到那里（一层被剖切的上行梯段）。"""
    end = upto if upto is not None else x2
    rect(o, x1, y1, end - x1, y2 - y1, "#fff", LINE, 0.8)
    k = x1 + step
    while k < end - 0.01:
        line(o, k, y1, k, y2, LINE, 0.7)
        k += step


def stair_arrow(o, x1, x2, y, s):
    (X1, Y), (X2, _) = P(o, x1, y), P(o, x2, y)
    out.append(f'<line x1="{X1:.1f}" y1="{Y:.1f}" x2="{X2:.1f}" y2="{Y:.1f}" stroke="{INK}" stroke-width="1" marker-end="url(#arr)"/>')
    out.append(f'<circle cx="{X1:.1f}" cy="{Y:.1f}" r="2" fill="{INK}"/>')
    tpx(X1 + (-9 if X2 > X1 else 9), Y, s, 11, INK, "bold")


def break_line(o, x, y1, y2):
    m = (y1 + y2) / 2
    poly(o, [(x - 0.25, y1 - 0.1), (x - 0.05, m - 0.08), (x + 0.12, m + 0.1), (x + 0.3, y2 + 0.1)], "none", LINE, 0.9, closed=False)


def wall_item(o, x, y, w, h):
    rect(o, x, y, w, h, "#fff", LINE, 0.8)


def marker(o, x, y, n):
    X, Y = P(o, x, y)
    out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="8.5" fill="{RED}" stroke="#fff" stroke-width="1.2"/>')
    tpx(X, Y + 0.5, n, 10.5, "#fff", "bold")


def label(o, x, y, name, area=None, note=None, size=13):
    t(o, x, y, name, size, INK, "bold")
    k = y + 0.42
    if area:
        t(o, x, k, area, 10.5, SUB)
        k += 0.38
    if note:
        t(o, x, k, note, 10.5, RED)


def vlabel(o, x, y, s, size=13):
    for i, ch in enumerate(s):
        t(o, x, y + i * 0.55, ch, size, INK, "bold")


def elevation(o, x, y, s):
    X, Y = P(o, x, y)
    out.append(f'<polygon points="{X - 5:.1f},{Y - 7:.1f} {X + 5:.1f},{Y - 7:.1f} {X:.1f},{Y:.1f}" fill="none" stroke="{INK}" stroke-width="0.8"/>')
    out.append(f'<line x1="{X - 5:.1f}" y1="{Y - 7:.1f}" x2="{X + 34:.1f}" y2="{Y - 7:.1f}" stroke="{INK}" stroke-width="0.8"/>')
    tpx(X + 2, Y - 14, s, 10, INK, "normal", "start")


# ================================================================== 轴线和尺寸
def axes(o, xs, ys, x_lo, x_hi, y_lo, y_hi, bub_y, bub_x):
    """xs: [(编号, x)]  ys: [(编号, y)]。轴线画成细点划线，端头画圆圈编号。"""
    for name, x in xs:
        line(o, x, y_lo, x, bub_y - 0.35, AXIS, 0.6, "10,3,2,3")
        X, Y = P(o, x, bub_y)
        out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="10" fill="#fff" stroke="{INK}" stroke-width="0.9"/>')
        tpx(X, Y + 0.5, name, 11, INK)
    for name, y in ys:
        line(o, bub_x + 0.35, y, x_hi, y, AXIS, 0.6, "10,3,2,3")
        X, Y = P(o, bub_x, y)
        out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="10" fill="#fff" stroke="{INK}" stroke-width="0.9"/>')
        tpx(X, Y + 0.5, name, 11, INK)


def tick(o, x, y):
    X, Y = P(o, x, y)
    out.append(f'<line x1="{X - 4:.1f}" y1="{Y + 4:.1f}" x2="{X + 4:.1f}" y2="{Y - 4:.1f}" stroke="{INK}" stroke-width="1.2"/>')


def hdim(o, xs, y):
    line(o, xs[0] - 0.2, y, xs[-1] + 0.2, y, INK, 0.7)
    for x in xs:
        line(o, x, y - 0.25, x, y + 0.25, INK, 0.7)
        tick(o, x, y)
    for a, b in zip(xs, xs[1:]):
        t(o, (a + b) / 2, y - 0.28, str(round((b - a) * 1000)), 10, INK)


def vdim(o, ys, x):
    line(o, x, ys[0] - 0.2, x, ys[-1] + 0.2, INK, 0.7)
    for y in ys:
        line(o, x - 0.25, y, x + 0.25, y, INK, 0.7)
        tick(o, x, y)
    for a, b in zip(ys, ys[1:]):
        t(o, x - 0.28, (a + b) / 2, str(round((b - a) * 1000)), 10, INK, rotate=-90)


def title(o, x, y, name, scale="1:100"):
    X, Y = P(o, x, y)
    tpx(X, Y, name, 17, INK, "bold", "start")
    tpx(X + 112, Y + 2, scale, 12, INK, "normal", "start")
    out.append(f'<line x1="{X:.1f}" y1="{Y + 14:.1f}" x2="{X + 160:.1f}" y2="{Y + 14:.1f}" stroke="{INK}" stroke-width="2.2"/>')
    out.append(f'<line x1="{X:.1f}" y1="{Y + 18:.1f}" x2="{X + 160:.1f}" y2="{Y + 18:.1f}" stroke="{INK}" stroke-width="0.7"/>')


XS = [("1", 0), ("2", 6.0), ("3", 7.8), ("4", 13.2)]
DIM_Y1, DIM_Y2, BUB_Y, TITLE_Y = 16.0, 16.8, 17.8, 18.9
DIM_X1, DIM_X2, BUB_X = -1.4, -2.2, -3.2

# 轴线（米）：竖向 1=0  2=6.0  3=7.8  4=13.2；横向 A=13（正面外墙） B=8.6  C=3.6  D=0（厨房翼后墙）
MAIN = [(0, 3.6), (13.2, 3.6), (13.2, 13), (0, 13)]
GROUND = [(0, 3.6), (3, 3.6), (3, 0), (9.6, 0), (9.6, 3.6), (13.2, 3.6), (13.2, 13), (0, 13)]
L_WEST = [(0, 3.6), (6, 3.6), (6, 6.2), (4.2, 6.2), (4.2, 8.6), (0, 8.6)]      # 书房 / 侧卧（L 形）
STAIR1 = [(7.8, 3.6), (13.2, 3.6), (13.2, 6.2), (10.8, 6.2), (10.8, 8.6), (7.8, 8.6)]
BAY_S = [(0.6, 13), (1.5, 13.9), (2.7, 13.9), (3.6, 13)]                         # 客厅 / 主卧的凸窗
BAY_E = [(13.2, 9.6), (14.1, 10.5), (14.1, 11.1), (13.2, 12.0)]                  # 餐厅 / 客房的凸窗


# ================================================================== 一层
def ground():
    o = O1
    axes(o, XS, [("A", 13), ("B", 8.6), ("C", 3.6), ("D", 0)], -0.7, 14.6, -1.2, 15.6, BUB_Y, BUB_X)
    # 门廊、后门台阶
    rect(o, 3.4, 13.15, 4.4, 1.65, "#fff", LINE, 0.9)
    for k in range(1, 3):
        line(o, 3.8, 14.8 + k * 0.28, 5.0, 14.8 + k * 0.28, LINE, 0.7)
    rect(o, 3.8, 14.8, 1.2, 0.56, "none", LINE, 0.8)
    for x in (3.45, 7.55):
        rect(o, x, 14.55, 0.2, 0.2, WALLC, WALLC, 0.5)
    t(o, 6.4, 14.1, "门廊", 11, SUB)
    rect(o, 7.4, -0.85, 1.5, 0.7, "#fff", LINE, 0.8)
    line(o, 7.4, -0.5, 8.9, -0.5, LINE, 0.6)

    footprint(o, GROUND)
    chimney(o, -0.7, 10.1, 0.6, 1.2)
    rooms = {
        "客厅": (rect_pts(0, 8.6, 6, 4.4), "plain"),
        "长廊": (rect_pts(6, 3.6, 1.8, 9.4), "plain"),
        "书房": (L_WEST, "plain"),
        "卫生间": (rect_pts(4.2, 6.2, 1.8, 2.4), "tile"),
        "餐厅": (rect_pts(7.8, 8.6, 5.4, 4.4), "plain"),
        "楼梯间": (STAIR1, "plain"),
        "储物间": (rect_pts(10.8, 6.2, 2.4, 2.4), "plain"),
        "厨房": (rect_pts(3, 0, 6.6, 3.6), "tile"),
    }
    for pts, kind in rooms.values():
        floor(o, pts, kind)
    bay(o, BAY_S)
    bay(o, BAY_E)

    # ---- 客厅
    rect(o, 0.1, 9.9, 0.5, 1.6, "#fff", LINE, 0.9)                 # 壁炉
    rect(o, 0.1, 10.25, 0.32, 0.9, "#d9d9d9", LINE, 0.6)
    rect(o, 0.8, 9.0, 3.4, 3.4, "none", SUB, 0.6, dash="4,3")      # 地毯
    sofa(o, 3.1, 9.6, 0.9, 2.2, "e")
    sofa(o, 0.9, 9.1, 0.7, 0.7, "n", 1)
    sofa(o, 0.9, 11.6, 0.7, 0.7, "s", 1)
    rect(o, 1.8, 10.2, 0.9, 1.0, "#fff", LINE, 0.9, 2)              # 茶几
    circle(o, 5.0, 11.45, 0.5)                                      # 圆桌
    rect(o, 4.8, 11.2, 0.4, 0.1, "#fff", LINE, 0.8)                 # 立牌
    rect(o, 3.8, 8.72, 1.6, 0.45)                                   # 柜子（两个抽屉）
    line(o, 4.6, 8.72, 4.6, 9.17, LINE, 0.6)
    circle(o, 2.4, 8.78, 0.13)                                      # 挂钟
    wall_item(o, 1.2, 8.72, 0.7, 0.08)                              # 剪报
    rect(o, 5.25, 12.2, 0.55, 0.55)                                 # 边桌
    rect(o, 5.37, 12.32, 0.3, 0.22, "#d9d9d9", LINE, 0.6)           # 座机
    circle(o, 3.5, 11.35, 0.05, "#e0b43a", "#8a6d1f", 0.8)          # 耳环
    rect(o, 1.9, 13.25, 0.6, 0.45, "#fff", LINE, 0.8, 2)            # 凸窗里的小凳

    # ---- 长廊
    rect(o, 6.55, 4.0, 0.7, 8.6, "none", SUB, 0.6, dash="4,3")     # 长地毯
    for x, y in ((6.25, 5.85), (7.55, 8.1), (6.25, 11.0), (7.55, 12.5)):
        circle(o, x, y, 0.14)                                       # 花瓶
    wall_item(o, 6.1, 10.8, 0.07, 1.0)                              # 挂画
    wall_item(o, 7.63, 11.0, 0.07, 1.0)

    # ---- 书房
    rect(o, 0.25, 3.75, 1.4, 0.65)                                  # 书桌
    chair(o, 0.75, 4.5)
    shelf(o, 0.1, 4.9, 0.4, 3.55)                                   # 书架
    shelf(o, 2.4, 3.7, 2.2, 0.35)
    rect(o, 3.4, 7.75, 0.65, 0.7)                                   # 文件柜（病历）
    sofa(o, 2.2, 7.6, 0.7, 0.7, "s", 1)

    # ---- 卫生间
    toilet(o, 4.66, 6.75, "e")
    tub(o, 4.35, 7.75, 1.5, 0.7)

    # ---- 餐厅
    rect(o, 9.0, 8.72, 2.5, 0.42)                                   # 餐边柜
    rect(o, 9.2, 10.0, 2.6, 1.4, "#fff", LINE, 0.9, 2)              # 长餐桌
    for x in (9.4, 10.3, 11.2):
        chair(o, x, 9.55)
        chair(o, x, 11.45)
        circle(o, x + 0.2, 10.25, 0.11)
        circle(o, x + 0.2, 11.15, 0.11)
    chair(o, 8.75, 10.5)
    chair(o, 11.85, 10.5)

    # ---- 楼梯间：上二楼（被剖切）、下地下室（门锁着）
    flight(o, 8.6, 12.0, 3.75, 4.9, upto=10.7)
    break_line(o, 10.7, 3.75, 4.9)
    flight(o, 8.6, 12.0, 5.0, 6.05)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)                       # 栏杆
    stair_arrow(o, 8.85, 10.4, 4.32, "上")
    stair_arrow(o, 8.85, 11.7, 5.52, "下")
    line(o, 8.6, 5.0, 8.6, 6.05, RED, 3)                            # 下地下室的铁门
    t(o, 9.4, 6.4, "铁门（锁）", 10, RED)
    # ---- 储物间
    shelf(o, 12.7, 6.3, 0.4, 2.2)

    # ---- 厨房
    rect(o, 3.1, 0.1, 4.3, 0.6, "#fff", LINE, 0.9)                  # 台面
    rect(o, 3.1, 0.7, 0.6, 2.3, "#fff", LINE, 0.9)
    sink(o, 4.6, 0.15, 0.8, 0.5)
    for dx, dy in ((0.15, 0.15), (0.45, 0.15), (0.15, 0.5), (0.45, 0.5)):
        circle(o, 3.1 + dx, 1.6 + dy, 0.1)                           # 灶
    rect(o, 8.85, 0.15, 0.65, 0.7)                                  # 冰柜
    line(o, 8.85, 0.15, 9.5, 0.85, LINE, 0.5)
    rect(o, 5.0, 1.6, 1.4, 1.0, "#fff", LINE, 0.9, 2)
    chair(o, 4.5, 1.9)
    chair(o, 6.5, 1.9)
    wall_item(o, 6.3, 0.15, 0.5, 0.15)                              # 刀架

    # ---- 门、门洞、窗
    door(o, 3.9, 13, 4.8, 13, side=-1)                     # 大门
    door(o, 6, 10.2, 6, 9.2, side=1, locked=True)          # 客厅→长廊 密码门
    door(o, 6, 5.2, 6, 4.3, side=-1)                       # 书房
    door(o, 6, 7.2, 6, 6.4, side=-1)                       # 卫生间
    door(o, 7.8, 9.2, 7.8, 10.1, side=-1)                  # 餐厅
    gap(o, 7.8, 5.0, 7.8, 7.6, 0.12)                       # 长廊→楼梯间 门洞
    door(o, 10.8, 6.7, 10.8, 7.5, side=-1)                 # 储物间
    door(o, 6.3, 3.6, 7.3, 3.6, side=-1)                   # 长廊→厨房
    door(o, 7.7, 0, 8.6, 0, side=1, locked=True)           # 厨房后门
    for a in ((5.2, 13, 5.85, 13), (6.5, 13, 7.3, 13), (8.8, 13, 10.4, 13), (11.4, 13, 12.6, 13),
              (0, 5.5, 0, 6.7), (0, 7.4, 0, 8.2), (0, 9.0, 0, 9.7), (0, 11.8, 0, 12.6),
              (0.8, 3.6, 2.2, 3.6), (13.2, 4.0, 13.2, 5.0), (13.2, 6.8, 13.2, 7.8),
              (3, 1.4, 3, 2.6), (4.9, 0, 6.0, 0), (9.6, 1.2, 9.6, 2.4)):
        window(o, *a)

    # ---- 房间名
    label(o, 4.9, 9.85, "客厅", "26.4㎡")
    label(o, 2.6, 6.05, "书房", "25.7㎡")
    t(o, 5.0, 7.38, "卫生间", 11, INK, "bold")
    label(o, 10.5, 12.25, "餐厅", "23.8㎡")
    label(o, 9.3, 7.25, "楼梯间")
    t(o, 11.75, 7.75, "储物间", 11, INK, "bold")
    label(o, 7.9, 2.1, "厨房", "23.8㎡")
    vlabel(o, 6.9, 7.6, "长廊")
    elevation(o, 6.6, 12.2, "±0.000")
    for n, (x, y) in enumerate(((5.55, 10.95), (3.95, 9.45), (2.4, 9.25), (1.55, 9.25), (5.05, 12.45), (2.95, 11.7)), 1):
        marker(o, x, y, str(n))

    hdim(o, [0, 6.0, 7.8, 13.2], DIM_Y1)
    hdim(o, [0, 13.2], DIM_Y2)
    vdim(o, [0, 3.6, 8.6, 13], DIM_X1)
    vdim(o, [0, 13], DIM_X2)
    title(o, 3.4, TITLE_Y, "一层平面图")


# ================================================================== 二层
def upper():
    o = O2
    axes(o, XS, [("A", 13), ("B", 8.6), ("C", 3.6)], -0.7, 14.6, 2.6, 15.6, BUB_Y, BUB_X)
    # 下面一层的屋顶（虚线）
    poly(o, rect_pts(3, 0, 6.6, 3.6), "url(#roof)", SUB, 0.8, dash="5,4")
    t(o, 6.3, 1.7, "厨房屋顶（一层）", 11, SUB)
    poly(o, rect_pts(3.4, 13.15, 4.4, 1.65), "url(#roof)", SUB, 0.8, dash="5,4")
    t(o, 5.6, 14.35, "门廊屋顶", 11, SUB)

    footprint(o, MAIN)
    chimney(o, -0.7, 10.1, 0.6, 1.2)
    rooms = {
        "主卧": (rect_pts(0, 8.6, 6, 4.4), "plain"),
        "走廊": (rect_pts(6, 3.6, 1.8, 9.4), "plain"),
        "侧卧": (L_WEST, "plain"),
        "主卫": (rect_pts(4.2, 6.2, 1.8, 2.4), "tile"),
        "客房": (rect_pts(7.8, 8.6, 5.4, 4.4), "plain"),
        "楼梯间": (rect_pts(7.8, 3.6, 5.4, 2.6), "plain"),
        "储藏室": (rect_pts(7.8, 6.2, 3.0, 2.4), "plain"),
        "卫生间": (rect_pts(10.8, 6.2, 2.4, 2.4), "tile"),
    }
    for pts, kind in rooms.values():
        floor(o, pts, kind)
    bay(o, BAY_S)
    bay(o, BAY_E)

    # ---- 主卧（凶手生病后住这里）
    rect(o, 0.1, 9.9, 0.5, 1.6, "#fff", LINE, 0.9)                 # 壁炉
    bed(o, 1.6, 8.7, 1.8, 2.1)
    rect(o, 1.1, 8.72, 0.42, 0.42)
    rect(o, 3.48, 8.72, 0.42, 0.42)
    circle(o, 4.0, 9.9, 0.12)                                       # 吊瓶架
    line(o, 4.0, 9.9, 3.6, 9.6, LINE, 0.7)
    rect(o, 4.25, 8.75, 0.7, 0.5)                                   # 药品推车
    rect(o, 5.4, 10.6, 0.5, 2.0)                                    # 衣柜
    sofa(o, 1.85, 13.2, 0.7, 0.55, "s", 1)
    # ---- 主卫
    tub(o, 4.35, 6.35, 1.5, 0.7)
    toilet(o, 5.5, 7.45, "w")
    # ---- 侧卧
    bed(o, 0.8, 3.72, 1.2, 2.0, 1)
    rect(o, 2.95, 3.72, 1.6, 0.55)                                  # 衣柜
    rect(o, 0.12, 6.6, 0.55, 1.2)                                   # 书桌
    chair(o, 0.8, 7.0)
    # ---- 客房
    bed(o, 10.2, 8.72, 1.4, 2.0)
    rect(o, 11.68, 8.72, 0.42, 0.42)
    rect(o, 7.92, 11.0, 0.5, 1.6)                                   # 衣柜
    # ---- 储藏室
    shelf(o, 7.92, 6.32, 2.75, 0.4)
    crate(o, 9.6, 7.6, 0.6)
    crate(o, 8.9, 7.8, 0.5)
    # ---- 卫生间
    tub(o, 12.35, 6.35, 0.7, 1.65)
    toilet(o, 11.4, 7.95, "n")
    # ---- 楼梯间：一层上来的梯段 + 平台 + 过道
    flight(o, 8.6, 12.0, 3.75, 4.9)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)
    stair_arrow(o, 11.7, 8.9, 4.32, "下")

    door(o, 6, 10.0, 6, 9.2, side=-1)                      # 主卧
    door(o, 5.4, 8.6, 4.6, 8.6, side=1)                    # 主卧→主卫
    door(o, 6, 5.4, 6, 4.6, side=-1)                       # 侧卧
    door(o, 7.8, 9.2, 7.8, 10.0, side=-1)                  # 客房
    door(o, 7.8, 6.8, 7.8, 7.6, side=-1)                   # 储藏室
    door(o, 11.1, 6.2, 11.9, 6.2, side=1)                  # 卫生间
    gap(o, 7.8, 5.0, 7.8, 6.1, 0.12)                       # 走廊→楼梯间
    for a in ((5.2, 13, 5.85, 13), (6.5, 13, 7.3, 13), (8.8, 13, 10.4, 13), (11.4, 13, 12.6, 13),
              (0, 5.0, 0, 6.2), (0, 9.0, 0, 9.7), (0, 11.8, 0, 12.6),
              (1.0, 3.6, 2.4, 3.6), (4.6, 3.6, 5.6, 3.6), (9.6, 3.6, 11.4, 3.6),
              (13.2, 4.0, 13.2, 5.2), (13.2, 6.9, 13.2, 7.7)):
        window(o, *a)

    label(o, 2.5, 11.55, "主卧", "26.4㎡", "病床、吊瓶")
    t(o, 4.8, 7.45, "主卫", 11, INK, "bold")
    label(o, 2.6, 6.75, "侧卧", "25.7㎡")
    label(o, 10.4, 11.75, "客房", "23.8㎡")
    t(o, 9.35, 6.95, "储藏室", 11, INK, "bold")
    t(o, 11.85, 7.35, "卫生间", 11, INK, "bold")
    t(o, 10.2, 5.55, "楼梯间", 12, INK, "bold")
    vlabel(o, 6.9, 7.6, "走廊")
    elevation(o, 6.6, 12.2, "3.300")

    hdim(o, [0, 6.0, 7.8, 13.2], DIM_Y1)
    hdim(o, [0, 13.2], DIM_Y2)
    vdim(o, [3.6, 8.6, 13], DIM_X1)
    vdim(o, [3.6, 13], DIM_X2)
    title(o, 3.4, TITLE_Y, "二层平面图")


# ================================================================== 地下室
def basement():
    o = O3
    by, tby = 15.8, 16.9
    axes(o, XS, [("A", 13), ("B", 8.6), ("C", 3.6)], -0.7, 14.0, 2.6, 14.6, by, BUB_X)
    footprint(o, MAIN, BASE_T)
    trap = [(0, 3.6), (7.8, 3.6), (7.8, 13), (2.8, 13), (2.8, 10.4), (0, 10.4)]
    rooms = {
        "机关房": (trap, "base"),
        "杂物间": (rect_pts(0, 10.4, 2.8, 2.6), "base"),
        "前室": (rect_pts(7.8, 3.6, 5.4, 2.6), "base"),
        "监控室": (rect_pts(7.8, 6.2, 5.4, 3.2), "base"),
        "锅炉房": (rect_pts(7.8, 9.4, 5.4, 3.6), "base"),
    }
    for pts, kind in rooms.values():
        floor(o, pts, kind)

    rect(o, 1.6, 5.4, 4.8, 4.3, "none", SUB, 0.9, dash="6,4")
    t(o, 4.0, 7.55, "机关待设计", 12, SUB)
    shelf(o, 0.12, 11.65, 0.4, 1.2)
    crate(o, 0.75, 12.15, 0.65)
    crate(o, 1.5, 12.25, 0.55)
    crate(o, 2.1, 12.4, 0.45)
    flight(o, 8.6, 12.0, 5.0, 6.05)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)
    stair_arrow(o, 11.7, 8.9, 5.52, "上")
    rect(o, 7.92, 6.7, 0.6, 2.0)                                    # 监控台
    for y in (6.85, 7.45, 8.05):
        rect(o, 7.98, y, 0.18, 0.45, "#555", LINE, 0.6)
    chair(o, 8.75, 7.5)
    circle(o, 9.4, 11.2, 0.8)                                       # 锅炉
    circle(o, 9.4, 11.2, 0.45)
    line(o, 10.2, 11.2, 12.9, 11.2, LINE, 2)
    rect(o, 11.6, 12.0, 1.4, 0.8)                                   # 油罐

    door(o, 7.8, 4.8, 7.8, 3.9, side=-1)                   # 前室→机关房
    door(o, 13.0, 6.2, 12.2, 6.2, side=-1)                 # 前室→监控室
    door(o, 11.8, 9.4, 12.6, 9.4, side=1)                  # 监控室→锅炉房
    gap(o, 2.8, 11.2, 2.8, 12.4, 0.12)                     # 机关房→杂物间
    window(o, 7.8, 6.9, 7.8, 8.6, 0.12)                    # 单向玻璃
    for a in ((4.0, 13, 5.4, 13), (0, 6.0, 0, 7.0), (13.2, 10.6, 13.2, 11.6)):
        window(o, *a, th=0.27)

    label(o, 4.0, 4.3, "最后的机关房", None, "第一轮结尾：小哥死在这里")
    label(o, 1.55, 11.0, "杂物间", None, "女人躲在这里", 12)
    label(o, 10.3, 4.25, "前室")
    label(o, 10.9, 7.55, "监控室", None, "单向玻璃看着机关房")
    label(o, 11.2, 10.65, "锅炉房")
    elevation(o, 5.6, 12.3, "-3.000")

    hdim(o, [0, 6.0, 7.8, 13.2], 14.0)
    hdim(o, [0, 13.2], 14.8)
    vdim(o, [3.6, 8.6, 13], DIM_X1)
    vdim(o, [3.6, 13], DIM_X2)
    title(o, 3.4, tby, "地下室平面图")


# ================================================================== 图例和说明
def legend():
    x0, y = 700, 880
    tpx(x0, y, "图例", 14, INK, "bold", "start")
    y += 44
    o = (x0, y)
    door(o, 0, 0, 0.9, 0, side=-1)
    tpx(x0 + 36, y - 8, "门", 12, INK, "normal", "start")
    o = (x0 + 80, y)
    door(o, 0, 0, 0.9, 0, side=-1, locked=True)
    tpx(x0 + 116, y - 8, "锁着的门", 12, INK, "normal", "start")
    o = (x0 + 200, y - 8)
    window(o, 0, 0, 1.1, 0)
    tpx(x0 + 242, y - 8, "窗", 12, INK, "normal", "start")
    out.append(f'<rect x="{x0 + 280}" y="{y - 14}" width="30" height="10" fill="{WALLC}"/>')
    tpx(x0 + 318, y - 8, "墙", 12, INK, "normal", "start")
    y += 26
    tpx(x0, y, "客厅里的线索", 13, INK, "bold", "start")
    y += 24
    for n, s in (("1", "圆桌：放蛋糕，“外卖放这”立牌，桌面下是压力板"),
                 ("2", "柜子：两个抽屉（空药瓶／住院手环）"),
                 ("3", "挂钟"), ("4", "剪报"), ("5", "座机：线被剪断"), ("6", "沙发缝里的耳环")):
        out.append(f'<circle cx="{x0 + 9}" cy="{y}" r="8.5" fill="{RED}" stroke="#fff" stroke-width="1.2"/>')
        tpx(x0 + 9, y + 0.5, n, 10.5, "#fff", "bold")
        tpx(x0 + 26, y, s, 12, INK, "normal", "start")
        y += 22
    y += 10
    for s, c in (("已定：客厅（第一关）、长廊、卫生间、厨房、书房、主卧、侧卧、地下室", INK),
                 ("暂定：餐厅、楼梯间的位置、二层的客房和储藏室、", SUB),
                 ("　　　地下室里的机关房、监控室、锅炉房、杂物间", SUB),
                 ("尺寸单位：毫米；标高单位：米。示意图，可随时改。", SUB),
                 ("改图：改 _house_qisi.py 里的数字（米），再运行它", SUB)):
        tpx(x0, y, s, 12, c, "normal", "start")
        y += 21


def compass(X, Y):
    out.append(f'<circle cx="{X}" cy="{Y}" r="15" fill="#fff" stroke="{INK}" stroke-width="0.9"/>')
    out.append(f'<polygon points="{X},{Y - 15} {X - 4},{Y + 15} {X + 4},{Y + 15}" fill="{INK}"/>')
    tpx(X, Y - 26, "北", 13, INK, "bold")


def build():
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            '<defs>'
            '<pattern id="tile" width="9" height="9" patternUnits="userSpaceOnUse">'
            '<rect width="9" height="9" fill="#fff"/><path d="M9 0V9H0" fill="none" stroke="#d2d2d2" stroke-width="0.6"/></pattern>'
            '<pattern id="roof" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<rect width="8" height="8" fill="#fff"/><line x1="0" y1="0" x2="0" y2="8" stroke="#dcdcdc" stroke-width="1"/></pattern>'
            f'<marker id="arr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" fill="{INK}"/></marker>'
            '</defs>'
            '<rect width="100%" height="100%" fill="#ffffff"/>')
    head += (f'<text x="40" y="44" font-size="24" fill="{INK}" font-weight="bold" font-family="{FONT}" letter-spacing="1">《起死回生之夜》老宅平面图（草案）</text>'
             f'<text x="40" y="74" font-size="13" fill="{SUB}" font-family="{FONT}">两层加地下室的独栋老宅（格局参照维多利亚式住宅），地上建筑面积约 270 ㎡。一层客厅带凸窗和壁炉，中间一条长廊通到底，后面是单层的厨房翼。</text>')
    ground()
    upper()
    basement()
    legend()
    compass(615, 205)
    return head + "".join(out) + "</svg>"


if __name__ == "__main__":
    svg = os.path.join(HERE, NAME + ".svg")
    png = os.path.join(HERE, NAME + ".png")
    with open(svg, "w", encoding="utf-8") as f:
        f.write(build())
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={W},{H}", "--force-device-scale-factor=2",
                    f"--screenshot={png}", pathlib.Path(svg).as_uri()],
                   check=True, capture_output=True)
    print("ok", png)

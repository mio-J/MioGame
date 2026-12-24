"""《起死回生之夜》老宅平面图：一层一张，共三张（一层、二层、地下室）。

画法参照建筑平面图：墙体涂黑、门画开启线、窗画四条线、外面标尺寸（毫米）。
家具和线索的名字直接写在图上：黑字是家具，红字是锁着的门和线索，灰字是说明。
格局参照维多利亚式两层老宅：客厅带凸窗和壁炉，中间一条长走廊，楼梯间，后面单层的厨房翼。

坐标单位是米，(0, 0) 在厨房翼的左后角；x 往右，y 往下（下方是房子正面，朝南）。
三层用同一套坐标，上下能对齐。墙厚由程序自动处理。改完运行：

    python3 _house_qisi.py

会在同一个文件夹里生成三组 .svg 和 .png（PNG 用本机 Chrome 截图）：
    地图-起死回生之夜-一层 / 地图-起死回生之夜-二层 / 地图-起死回生之夜-地下室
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

S = 64                      # 1 米 = 64 像素
K = 1.7                     # 线条粗细的整体倍数
X_LO, X_HI = -2.6, 14.7     # 画布左右边界（米）
HEAD = 120                  # 顶部标题占的高度（像素）

FONT = "PingFang SC, Microsoft YaHei, Noto Sans SC, sans-serif"
INK, SUB, RED, WALLC = "#1f1f1f", "#6b6b6b", "#c0392b", "#262626"
LINE = "#333333"
F, F_S, F_ROOM, F_ROOM_S = 16, 12.5, 27, 19     # 字号：家具、挤的地方、大房间名、小房间名
IN_T = 0.10                 # 房间净面离轴线 0.10 米（内墙 0.20 厚）
EXT_T = 0.15                # 外墙外皮离轴线 0.15 米（外墙 0.25 厚）
BASE_T = 0.25               # 地下室外墙外皮（石墙 0.35 厚）
BASE_FLOOR = "#f4f3f0"      # 地下室地面

HALO = "#ffffff"            # 字的描边颜色，跟着地面走
out = []


# ================================================================== 基本图形
def P(o, x, y):
    return o[0] + x * S, o[1] + y * S


def _dash(dash):
    return ' stroke-dasharray="%s"' % ",".join("%.1f" % (float(v) * K) for v in dash.split(",")) if dash else ""


def poly(o, pts, fill, stroke="none", sw=1.0, dash=None, closed=True, op=1.0):
    p = " ".join("%.1f,%.1f" % P(o, x, y) for x, y in pts)
    d = _dash(dash)
    tag = "polygon" if closed else "polyline"
    out.append(f'<{tag} points="{p}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw * K:.1f}" stroke-linejoin="round"{d}/>')


def rect(o, x, y, w, h, fill="#fff", stroke=LINE, sw=0.9, rx=0, dash=None):
    X, Y = P(o, x, y)
    d = _dash(dash)
    out.append(f'<rect x="{X:.1f}" y="{Y:.1f}" width="{w * S:.1f}" height="{h * S:.1f}" rx="{rx * K:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw * K:.1f}"{d}/>')


def circle(o, x, y, r, fill="#fff", stroke=LINE, sw=0.9):
    X, Y = P(o, x, y)
    out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw * K:.1f}"/>')


def ellipse(o, x, y, rx, ry, fill="#fff", stroke=LINE, sw=0.9):
    X, Y = P(o, x, y)
    out.append(f'<ellipse cx="{X:.1f}" cy="{Y:.1f}" rx="{rx * S:.1f}" ry="{ry * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw * K:.1f}"/>')


def line(o, x1, y1, x2, y2, color=LINE, sw=0.9, dash=None):
    (X1, Y1), (X2, Y2) = P(o, x1, y1), P(o, x2, y2)
    d = _dash(dash)
    out.append(f'<line x1="{X1:.1f}" y1="{Y1:.1f}" x2="{X2:.1f}" y2="{Y2:.1f}" stroke="{color}" stroke-width="{sw * K:.1f}"{d}/>')


def tpx(X, Y, s, size=F, color=INK, weight="normal", anchor="middle", rotate=0, halo=False):
    r = f' transform="rotate({rotate} {X:.1f} {Y:.1f})"' if rotate else ""
    h = f' stroke="{HALO}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"' if halo else ""
    out.append(f'<text x="{X:.1f}" y="{Y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
               f'dominant-baseline="central" font-weight="{weight}" font-family="{FONT}"{h}{r}>{s}</text>')


def t(o, x, y, s, size=F, color=INK, weight="normal", v=False, halo=True, anchor="middle"):
    """写字，(x, y) 是整块字的中心。v=True 竖着写；s 里的换行会分行。"""
    rows = list(s) if v else s.split("\n")
    step = size * (1.12 if v else 1.2)
    X, Y = P(o, x, y)
    for i, row in enumerate(rows):
        tpx(X, Y + (i - (len(rows) - 1) / 2) * step, row, size, color, weight, anchor, halo=halo)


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


def door(o, ax, ay, bx, by, side=1, locked=False, th=0.17, fill="#ffffff"):
    """门：铰链在 A，门扇关上时从 A 到 B；side=±1 决定往墙的哪一侧开。"""
    gap(o, ax, ay, bx, by, th, fill)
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


def bay(o, pts):
    """凸窗：pts 是外墙上的四个轴线点（两个在墙上，两个在外面）。"""
    a, b, c, d = pts
    e = 0.04
    gap(o, a[0] + (d[0] - a[0]) * e, a[1] + (d[1] - a[1]) * e, d[0] - (d[0] - a[0]) * e, d[1] - (d[1] - a[1]) * e)
    poly(o, [(a[0], a[1]), (b[0], b[1]), (c[0], c[1]), (d[0], d[1])], "#ffffff")
    poly(o, pts, "none", WALLC, 0.25 * S / K, closed=False)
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


def crate(o, x, y, s):
    rect(o, x, y, s, s)
    line(o, x, y, x + s, y + s, LINE, 0.5)
    line(o, x + s, y, x, y + s, LINE, 0.5)


def flight(o, x1, x2, y1, y2, step=0.2834, upto=None):
    """沿 x 方向的一跑楼梯；upto 给了就只画到那里（一层被剖切的上行梯段）。"""
    end = upto if upto is not None else x2
    rect(o, x1, y1, end - x1, y2 - y1, "#fff", LINE, 0.8)
    k = x1 + step
    while k < end - 0.01:
        line(o, k, y1, k, y2, LINE, 0.7)
        k += step


def stair_arrow(o, x1, x2, y):
    (X1, Y), (X2, _) = P(o, x1, y), P(o, x2, y)
    out.append(f'<line x1="{X1:.1f}" y1="{Y:.1f}" x2="{X2:.1f}" y2="{Y:.1f}" stroke="{INK}" stroke-width="1.8" marker-end="url(#arr)"/>')
    out.append(f'<circle cx="{X1:.1f}" cy="{Y:.1f}" r="3.5" fill="{INK}"/>')


def break_line(o, x, y1, y2):
    m = (y1 + y2) / 2
    poly(o, [(x - 0.22, y1), (x - 0.04, m - 0.08), (x + 0.1, m + 0.1), (x + 0.26, y2)], "none", LINE, 0.9, closed=False)


def wall_item(o, x, y, w, h):
    rect(o, x, y, w, h, "#fff", LINE, 0.8)


def room(o, x, y, name, area=None, note=None, size=F_ROOM):
    """房间名（粗体大字），下面可以带面积和一句红字说明。"""
    t(o, x, y, name, size, INK, "bold")
    k = y + 0.42
    if area:
        t(o, x, k, area, 15, SUB)
        k += 0.36
    if note:
        t(o, x, k, note, F, RED)


# ================================================================== 尺寸标注
def tick(o, x, y):
    X, Y = P(o, x, y)
    out.append(f'<line x1="{X - 6:.1f}" y1="{Y + 6:.1f}" x2="{X + 6:.1f}" y2="{Y - 6:.1f}" stroke="{INK}" stroke-width="2"/>')


def hdim(o, xs, y):
    line(o, xs[0] - 0.2, y, xs[-1] + 0.2, y, INK, 0.7)
    for x in xs:
        line(o, x, y - 0.15, x, y + 0.15, INK, 0.7)
        tick(o, x, y)
    for a, b in zip(xs, xs[1:]):
        tpx(*P(o, (a + b) / 2, y - 0.18), str(round((b - a) * 1000)), 14)


def vdim(o, ys, x):
    line(o, x, ys[0] - 0.2, x, ys[-1] + 0.2, INK, 0.7)
    for y in ys:
        line(o, x - 0.15, y, x + 0.15, y, INK, 0.7)
        tick(o, x, y)
    for a, b in zip(ys, ys[1:]):
        tpx(*P(o, x - 0.18, (a + b) / 2), str(round((b - a) * 1000)), 14, rotate=-90)


# 轴线（米）：竖向 0 / 6.0 / 7.8 / 13.2；横向 13=正面外墙  8.6  3.6  0=厨房翼后墙
XS = [0, 6.0, 7.8, 13.2]
DIM_X1, DIM_X2 = -1.25, -1.95
MAIN = [(0, 3.6), (13.2, 3.6), (13.2, 13), (0, 13)]
GROUND = [(0, 3.6), (3, 3.6), (3, 0), (9.6, 0), (9.6, 3.6), (13.2, 3.6), (13.2, 13), (0, 13)]
L_WEST = [(0, 3.6), (6, 3.6), (6, 6.2), (4.2, 6.2), (4.2, 8.6), (0, 8.6)]      # 书房 / 侧卧（L 形）
STAIR1 = [(7.8, 3.6), (13.2, 3.6), (13.2, 6.2), (10.8, 6.2), (10.8, 8.6), (7.8, 8.6)]
BAY_S = [(0.6, 13), (1.5, 13.9), (2.7, 13.9), (3.6, 13)]                         # 客厅 / 主卧的凸窗
BAY_E = [(13.2, 9.6), (14.1, 10.5), (14.1, 11.1), (13.2, 12.0)]                  # 餐厅 / 客房的凸窗


# ================================================================== 带名字的家具
def box(o, x, y, w, h, s, size=F, color=INK, v=False, fill="#fff", rx=1):
    """方形家具，名字写在里面。"""
    rect(o, x, y, w, h, fill, LINE, 0.9, rx)
    t(o, x + w / 2, y + h / 2, s, size, color, v=v, halo=False)


def armchair(o, x, y, back):
    sofa(o, x, y, 0.85, 0.85, back, 1)
    dx, dy = {"e": (-0.1, 0), "w": (0.1, 0), "n": (0, 0.1), "s": (0, -0.1)}[back]
    t(o, x + 0.425 + dx, y + 0.425 + dy, "单人\n沙发", F_S, halo=False)


def washbasin(o, x, y):
    box(o, x, y, 0.42, 0.72, "洗手台", F_S, v=True, rx=3)


# ================================================================== 一层
def ground(o):
    # 门廊、台阶
    rect(o, 3.4, 13.15, 4.4, 1.65)
    rect(o, 3.75, 14.8, 1.2, 0.56)
    line(o, 3.75, 15.08, 4.95, 15.08)
    for x in (3.45, 7.55):
        rect(o, x, 14.55, 0.2, 0.2, WALLC, WALLC, 0.5)
    t(o, 6.6, 14.2, "门廊", F, SUB)
    rect(o, 7.4, -0.85, 1.5, 0.7)
    line(o, 7.4, -0.5, 8.9, -0.5)

    footprint(o, GROUND)
    chimney(o, -0.7, 10.1, 0.6, 1.2)
    t(o, -0.4, 10.7, "烟囱", F, "#fff", v=True, halo=False)
    for pts, kind in ((rect_pts(0, 8.6, 6, 4.4), "plain"),          # 客厅
                      (rect_pts(6, 3.6, 1.8, 9.4), "plain"),        # 长廊
                      (L_WEST, "plain"),                            # 书房
                      (rect_pts(4.2, 6.2, 1.8, 2.4), "tile"),       # 卫生间
                      (rect_pts(7.8, 8.6, 5.4, 4.4), "plain"),      # 餐厅
                      (STAIR1, "plain"),                            # 楼梯间
                      (rect_pts(10.8, 6.2, 2.4, 2.4), "plain"),     # 储物间
                      (rect_pts(3, 0, 6.6, 3.6), "tile")):          # 厨房
        floor(o, pts, kind)
    bay(o, BAY_S)
    bay(o, BAY_E)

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
              (0, 5.5, 0, 6.7), (0, 7.4, 0, 8.0), (0, 9.0, 0, 9.7), (0, 11.8, 0, 12.6),
              (0.8, 3.6, 2.2, 3.6), (13.2, 4.0, 13.2, 5.0), (13.2, 6.8, 13.2, 7.8),
              (3, 1.4, 3, 2.6), (4.9, 0, 6.0, 0), (9.6, 1.2, 9.6, 2.4)):
        window(o, *a)
    t(o, 5.35, 13.45, "大门（放下蛋糕后锁死）", F, RED)
    t(o, 5.68, 9.7, "密码门", F, RED, v=True)

    # ---- 客厅
    rect(o, 0.95, 9.75, 3.15, 2.95, "none", SUB, 0.6, dash="4,3")   # 地毯
    t(o, 1.3, 12.45, "地毯", F, SUB)
    box(o, 0.1, 9.85, 0.5, 1.7, "壁炉", v=True, fill="#e6e6e6")
    wall_item(o, 0.75, 8.72, 0.8, 0.1)
    t(o, 1.15, 9.02, "剪报", F, RED)
    circle(o, 2.45, 8.87, 0.15)
    line(o, 2.45, 8.87, 2.45, 8.77)
    line(o, 2.45, 8.87, 2.53, 8.9)
    t(o, 2.45, 9.2, "挂钟", F, RED)
    box(o, 3.4, 8.72, 1.1, 0.5, "空药瓶", F, RED)                    # 柜子：左抽屉
    box(o, 4.5, 8.72, 1.1, 0.5, "住院手环", F, RED)                  # 柜子：右抽屉
    t(o, 4.5, 9.4, "柜子（两个抽屉）")
    sofa(o, 3.0, 9.9, 0.9, 2.1, "e")
    t(o, 3.35, 10.6, "沙发", v=True)
    circle(o, 3.35, 11.3, 0.06, "#e0b43a", "#8a6d1f", 0.8)
    t(o, 3.35, 11.6, "耳环", F, RED, halo=False)
    armchair(o, 1.75, 9.45, "n")
    armchair(o, 1.75, 11.75, "s")
    box(o, 1.75, 10.5, 0.85, 1.05, "茶几", rx=2)
    circle(o, 4.95, 11.2, 0.62)
    box(o, 4.45, 10.72, 1.0, 0.27, "外卖放这", 14, RED)              # 立牌
    circle(o, 4.95, 11.36, 0.29)
    t(o, 4.95, 11.36, "蛋糕", 14, RED, halo=False)
    t(o, 4.98, 11.97, "圆桌（压力板）", halo=False)
    box(o, 5.2, 12.25, 0.65, 0.6, "座机", F, RED)
    t(o, 2.1, 13.35, "凸窗", F, SUB)
    room(o, 4.75, 9.9, "客厅", "26.4㎡")

    # ---- 长廊
    rect(o, 6.68, 3.9, 0.44, 8.85, "none", SUB, 0.6, dash="4,3")
    for x, y in ((6.38, 5.65), (7.42, 8.1), (6.38, 12.25)):
        circle(o, x, y, 0.15)
        circle(o, x, y, 0.07)
        t(o, x, y + 0.32, "花瓶", halo=False)
    for x, tx in ((6.1, 6.38), (7.62, 7.42)):
        wall_item(o, x, 10.7, 0.08, 1.0)
        t(o, tx, 11.2, "挂画", v=True)
    t(o, 6.9, 7.6, "长廊", F_ROOM, INK, "bold", v=True)

    # ---- 书房
    box(o, 0.5, 3.75, 1.9, 0.7, "书桌")
    box(o, 1.2, 4.55, 0.48, 0.45, "椅子", F_S, rx=2)
    box(o, 2.75, 3.72, 2.3, 0.42, "书架")
    box(o, 0.25, 8.08, 2.6, 0.42, "书架")
    box(o, 3.1, 7.85, 0.95, 0.65, "文件柜")
    armchair(o, 0.45, 6.6, "w")
    room(o, 2.7, 5.9, "书房", "25.7㎡")

    # ---- 卫生间
    toilet(o, 4.68, 6.6, "e")
    t(o, 5.2, 6.48, "马桶", F_S, RED)                                # 里面有张照片
    washbasin(o, 4.32, 6.95)
    tub(o, 4.35, 7.8, 1.5, 0.68)
    t(o, 5.1, 8.14, "浴缸", halo=False)
    t(o, 5.33, 7.5, "卫生间", F_ROOM_S, INK, "bold")

    # ---- 餐厅
    box(o, 9.2, 8.72, 2.6, 0.45, "餐边柜")
    for x in (9.55, 10.4, 11.25):
        chair(o, x, 9.68, 0.45)
        chair(o, x, 11.42, 0.45)
    chair(o, 8.8, 10.55, 0.45)
    chair(o, 11.98, 10.55, 0.45)
    box(o, 9.3, 10.15, 2.65, 1.25, "长餐桌", rx=2)
    t(o, 13.5, 10.8, "凸窗", F, SUB, v=True)
    room(o, 10.6, 12.2, "餐厅", "23.8㎡")

    # ---- 楼梯间
    flight(o, 8.6, 12.0, 3.75, 4.9, upto=10.7)
    break_line(o, 10.7, 3.75, 4.9)
    flight(o, 8.6, 12.0, 5.0, 6.05)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)
    stair_arrow(o, 8.75, 9.45, 4.58)
    t(o, 9.1, 4.15, "上二楼")
    poly(o, [(9.83, 3.8), (10.4, 3.92), (10.17, 4.86), (9.6, 4.74)], "#fff", RED, 1.4)   # 倒下的柜子，卡在楼梯上
    t(o, 10.0, 4.33, "柜子", F, RED, v=True, halo=False)
    stair_arrow(o, 8.85, 11.75, 5.75)
    t(o, 10.3, 5.33, "下地下室")
    line(o, 8.6, 5.0, 8.6, 6.05, RED, 3)
    t(o, 9.05, 6.3, "铁门（锁）", F, RED)
    room(o, 9.3, 7.35, "楼梯间")

    # ---- 储物间
    box(o, 10.95, 8.05, 2.1, 0.42, "置物架")
    t(o, 12.35, 7.3, "储物间", F_ROOM_S, INK, "bold")

    # ---- 厨房
    rect(o, 3.1, 0.1, 4.3, 0.6)
    rect(o, 3.1, 0.7, 0.6, 2.6)
    t(o, 4.2, 0.4, "操作台", halo=False)
    box(o, 5.05, 0.17, 0.8, 0.46, "水槽", rx=4)
    box(o, 6.45, 0.17, 0.7, 0.3, "刀架", 14)
    rect(o, 3.13, 1.55, 0.54, 0.9)
    for dx in (0.15, 0.4):
        for dy in (0.22, 0.65):
            circle(o, 3.13 + dx, 1.55 + dy, 0.1)
    t(o, 4.0, 2.0, "灶台")
    chair(o, 5.15, 1.15, 0.45)
    chair(o, 5.15, 2.5, 0.45)
    box(o, 4.7, 1.55, 1.35, 1.0, "备餐桌", rx=2)
    box(o, 8.75, 0.15, 0.75, 0.75, "冰柜")
    t(o, 8.05, 1.12, "后门（锁）", F, RED)
    room(o, 8.2, 2.1, "厨房", "23.8㎡")

    hdim(o, XS, 15.95)
    hdim(o, [0, 13.2], 16.6)
    vdim(o, [0, 3.6, 8.6, 13], DIM_X1)
    vdim(o, [0, 13], DIM_X2)


# ================================================================== 二层
def upper(o):
    # 下面一层的屋顶（虚线）
    poly(o, rect_pts(3, 0, 6.6, 3.6), "url(#roof)", SUB, 0.8, dash="5,4")
    t(o, 6.3, 1.8, "厨房的屋顶", F, SUB)
    poly(o, rect_pts(3.4, 13.15, 4.4, 1.65), "url(#roof)", SUB, 0.8, dash="5,4")
    t(o, 5.6, 14.0, "门廊的屋顶", F, SUB)

    footprint(o, MAIN)
    chimney(o, -0.7, 10.1, 0.6, 1.2)
    t(o, -0.4, 10.7, "烟囱", F, "#fff", v=True, halo=False)
    for pts, kind in ((rect_pts(0, 8.6, 6, 4.4), "plain"),          # 主卧
                      (rect_pts(6, 3.6, 1.8, 9.4), "plain"),        # 走廊
                      (L_WEST, "plain"),                            # 侧卧
                      (rect_pts(4.2, 6.2, 1.8, 2.4), "tile"),       # 主卫
                      (rect_pts(7.8, 8.6, 5.4, 4.4), "plain"),      # 客房
                      (rect_pts(7.8, 3.6, 5.4, 2.6), "plain"),      # 楼梯间
                      (rect_pts(7.8, 6.2, 3.0, 2.4), "plain"),      # 储藏室
                      (rect_pts(10.8, 6.2, 2.4, 2.4), "tile")):     # 卫生间
        floor(o, pts, kind)
    bay(o, BAY_S)
    bay(o, BAY_E)

    door(o, 6, 10.0, 6, 9.2, side=-1)                      # 主卧
    door(o, 5.4, 8.6, 4.6, 8.6, side=1)                    # 主卧→主卫
    door(o, 6, 5.4, 6, 4.6, side=-1)                       # 侧卧
    door(o, 7.8, 9.2, 7.8, 10.0, side=-1)                  # 客房
    door(o, 7.8, 6.8, 7.8, 7.6, side=-1)                   # 储藏室
    door(o, 11.1, 6.2, 11.9, 6.2, side=1)                  # 卫生间
    gap(o, 7.8, 5.0, 7.8, 6.1, 0.12)                       # 走廊→楼梯间
    for a in ((5.2, 13, 5.85, 13), (6.5, 13, 7.3, 13), (8.8, 13, 10.4, 13), (11.4, 13, 12.6, 13),
              (0, 5.0, 0, 6.2), (0, 9.0, 0, 9.7), (0, 11.8, 0, 12.6),
              (0.75, 3.6, 2.15, 3.6), (4.6, 3.6, 5.6, 3.6), (9.6, 3.6, 11.4, 3.6),
              (13.2, 4.0, 13.2, 5.2), (13.2, 6.9, 13.2, 7.7)):
        window(o, *a)

    # ---- 主卧（凶手生病后住这里）
    box(o, 0.1, 9.85, 0.5, 1.7, "壁炉", v=True, fill="#e6e6e6")
    bed(o, 1.6, 8.75, 1.9, 2.15)
    t(o, 2.55, 10.25, "病床")
    box(o, 0.92, 8.75, 0.63, 0.5, "床头柜", F_S)
    box(o, 3.55, 8.75, 0.63, 0.5, "床头柜", F_S)
    circle(o, 3.8, 9.62, 0.12)
    line(o, 3.8, 9.62, 3.45, 9.45)
    t(o, 4.35, 9.62, "吊瓶架")
    box(o, 3.7, 9.95, 0.95, 0.5, "药品车")
    box(o, 5.35, 10.6, 0.5, 2.0, "衣柜", v=True)
    armchair(o, 1.68, 12.85, "s")
    room(o, 2.6, 11.6, "主卧", "26.4㎡")

    # ---- 主卫
    tub(o, 4.35, 6.33, 1.5, 0.66)
    t(o, 5.1, 6.66, "浴缸", halo=False)
    washbasin(o, 4.32, 7.06)
    toilet(o, 5.5, 7.28, "w")
    t(o, 4.98, 7.2, "马桶", F_S)
    t(o, 5.12, 7.66, "主卫", F_ROOM_S, INK, "bold", halo=False)

    # ---- 侧卧
    bed(o, 0.8, 3.75, 1.3, 2.0, 1)
    t(o, 1.45, 5.2, "单人床")
    box(o, 2.65, 3.72, 1.7, 0.55, "衣柜")
    box(o, 0.12, 6.6, 0.6, 1.4, "书桌", v=True)
    box(o, 0.8, 7.07, 0.48, 0.45, "椅子", F_S, rx=2)
    room(o, 2.8, 6.5, "侧卧", "25.7㎡")

    # ---- 客房
    bed(o, 10.2, 8.75, 1.5, 2.0)
    t(o, 10.95, 10.2, "双人床")
    box(o, 11.76, 8.75, 0.63, 0.5, "床头柜", F_S)
    box(o, 7.92, 11.0, 0.5, 1.6, "衣柜", v=True)
    t(o, 13.5, 10.8, "凸窗", F, SUB, v=True)
    room(o, 10.6, 11.8, "客房", "23.8㎡")

    # ---- 储藏室
    box(o, 7.95, 6.32, 2.7, 0.42, "置物架")
    crate(o, 9.95, 7.7, 0.72)
    t(o, 10.31, 8.06, "木箱")
    crate(o, 9.15, 7.8, 0.62)
    t(o, 9.46, 8.11, "木箱")
    t(o, 9.55, 7.25, "储藏室", F_ROOM_S, INK, "bold")

    # ---- 卫生间
    tub(o, 12.4, 6.35, 0.68, 1.65)
    t(o, 12.74, 7.17, "浴缸", v=True, halo=False)
    washbasin(o, 10.92, 7.08)
    toilet(o, 11.5, 8.08, "n")
    t(o, 12.02, 8.15, "马桶", F_S)
    t(o, 11.88, 7.35, "卫生间", F_ROOM_S, INK, "bold")

    # ---- 楼梯间、走廊
    flight(o, 8.6, 12.0, 3.75, 4.9)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)
    stair_arrow(o, 11.75, 8.85, 4.58)
    t(o, 10.3, 4.15, "下一楼")
    box(o, 12.5, 5.24, 0.55, 0.82, "柜子", F, RED, v=True)           # 第二轮被女人推下楼梯
    room(o, 10.3, 5.55, "楼梯间")
    rect(o, 6.68, 3.9, 0.44, 8.85, "none", SUB, 0.6, dash="4,3")
    t(o, 6.9, 7.9, "走廊", F_ROOM, INK, "bold", v=True)

    hdim(o, XS, 15.45)
    hdim(o, [0, 13.2], 16.1)
    vdim(o, [3.6, 8.6, 13], DIM_X1)
    vdim(o, [3.6, 13], DIM_X2)


# ================================================================== 地下室
def basement(o):
    footprint(o, MAIN, BASE_T)
    for pts in ([(0, 3.6), (7.8, 3.6), (7.8, 13), (2.8, 13), (2.8, 10.4), (0, 10.4)],   # 机关房
                rect_pts(0, 10.4, 2.8, 2.6),                        # 杂物间
                rect_pts(7.8, 3.6, 5.4, 2.6),                       # 前室
                rect_pts(7.8, 6.2, 5.4, 3.2),                       # 监控室
                rect_pts(7.8, 9.4, 5.4, 3.6)):                      # 锅炉房
        floor(o, pts, "base")

    door(o, 7.8, 4.8, 7.8, 3.9, side=-1, th=0.12, fill=BASE_FLOOR)      # 前室→机关房
    door(o, 13.0, 6.2, 12.2, 6.2, side=-1, th=0.12, fill=BASE_FLOOR)    # 前室→监控室
    door(o, 11.8, 9.4, 12.6, 9.4, side=1, th=0.12, fill=BASE_FLOOR)     # 监控室→锅炉房
    gap(o, 2.8, 11.2, 2.8, 12.4, 0.12, BASE_FLOOR)                      # 机关房→杂物间
    window(o, 7.8, 6.9, 7.8, 8.6, 0.12)                                 # 单向玻璃
    for a in ((4.0, 13, 5.4, 13), (0, 6.0, 0, 7.0), (13.2, 9.9, 13.2, 10.8)):
        window(o, *a, th=0.27)
    t(o, 7.42, 7.75, "单向玻璃", F, RED, v=True, halo=False)
    t(o, 4.7, 13.45, "采光窗", F, SUB, halo=False)

    # ---- 机关房、杂物间
    rect(o, 1.4, 5.6, 5.4, 4.0, "none", SUB, 0.9, dash="6,4")
    t(o, 4.1, 7.6, "机关还没设计", F, SUB, halo=False)
    room(o, 4.1, 4.3, "最后的机关房", None, "第一轮结尾：小哥死在这里")
    box(o, 0.12, 11.55, 0.42, 1.3, "货架", v=True)
    for x, y, d in ((0.8, 12.15, 0.72), (1.65, 12.25, 0.62)):
        crate(o, x, y, d)
        t(o, x + d / 2, y + d / 2, "木箱")
    room(o, 1.45, 10.85, "杂物间", None, "女人躲在这里", F_ROOM_S)

    # ---- 前室
    flight(o, 8.6, 12.0, 5.0, 6.05)
    line(o, 8.6, 4.95, 12.0, 4.95, LINE, 1.4)
    stair_arrow(o, 11.75, 8.85, 5.75)
    t(o, 10.3, 5.33, "上一楼")
    room(o, 10.4, 4.3, "前室")

    # ---- 监控室
    box(o, 7.92, 6.75, 0.8, 2.0, "", rx=1)
    for y in (6.88, 7.5, 8.12):
        rect(o, 7.98, y, 0.2, 0.5, "#555", LINE, 0.6)
    t(o, 8.46, 7.75, "监控台", v=True, halo=False)
    box(o, 8.85, 7.52, 0.48, 0.45, "椅子", F_S, rx=2)
    room(o, 11.0, 7.6, "监控室")

    # ---- 锅炉房
    line(o, 10.2, 11.4, 12.95, 11.4, LINE, 2.4)
    t(o, 11.6, 11.15, "管道", halo=False)
    circle(o, 9.4, 11.4, 0.85)
    circle(o, 9.4, 11.4, 0.55)
    t(o, 9.4, 11.4, "锅炉", halo=False)
    box(o, 11.4, 11.95, 1.6, 0.85, "油罐", rx=8)
    room(o, 10.4, 10.2, "锅炉房")

    hdim(o, XS, 14.1)
    hdim(o, [0, 13.2], 14.75)
    vdim(o, [3.6, 8.6, 13], DIM_X1)
    vdim(o, [3.6, 13], DIM_X2)


# ================================================================== 出图
def compass(X, Y):
    out.append(f'<circle cx="{X}" cy="{Y}" r="20" fill="#fff" stroke="{INK}" stroke-width="1.5"/>')
    out.append(f'<polygon points="{X},{Y - 20} {X - 5.5},{Y + 19} {X + 5.5},{Y + 19}" fill="{INK}"/>')
    tpx(X, Y - 34, "北", 17, INK, "bold")


# 楼层名、画图函数、画布上下边界（米）、标高、红字的意思、图下面的一行说明
FLOORS = [
    ("一层", ground, -1.1, 17.0, "±0.000", "红字是锁着的门、线索和堵路的柜子（第一轮的样子）。", "已定：客厅、长廊、卫生间、厨房、书房。暂定：餐厅、楼梯间的位置、储物间。"),
    ("二层", upper, -0.2, 16.5, "3.300", "红字的柜子原来立在这里，后来被推下楼梯。", "已定：主卧、侧卧。暂定：主卫、客房、储藏室、卫生间。"),
    ("地下室", basement, 3.1, 15.15, "-3.000", "红字是剧情提示。", "已定：要有地下室。里面的房间都是暂定。"),
]


def build(name, draw, y_lo, y_hi, level, red, note):
    global HALO
    HALO = BASE_FLOOR if draw is basement else "#ffffff"
    out.clear()
    w = round((X_HI - X_LO) * S)
    h = round(HEAD + (y_hi - y_lo) * S + 50)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            '<defs>'
            '<pattern id="tile" width="20" height="20" patternUnits="userSpaceOnUse">'
            '<rect width="20" height="20" fill="#fff"/><path d="M20 0V20H0" fill="none" stroke="#e2e2e2" stroke-width="1"/></pattern>'
            '<pattern id="roof" width="16" height="16" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<rect width="16" height="16" fill="#fff"/><line x1="0" y1="0" x2="0" y2="16" stroke="#dcdcdc" stroke-width="1.6"/></pattern>'
            f'<marker id="arr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" fill="{INK}"/></marker>'
            '</defs>'
            '<rect width="100%" height="100%" fill="#ffffff"/>')
    tpx(40, 46, f"《起死回生之夜》老宅　{name}平面图", 30, INK, "bold", "start")
    tpx(40, 84, f"标高 {level} 米，尺寸单位毫米。{red}", 16, SUB, "normal", "start")
    compass(w - 60, 74)
    draw((-X_LO * S, HEAD - y_lo * S))
    tpx(40, h - 32, note, 16, SUB, "normal", "start")
    return head + "".join(out) + "</svg>", w, h


if __name__ == "__main__":
    for name, *rest in FLOORS:
        base = os.path.join(HERE, f"{NAME}-{name}")
        svg, w, h = build(name, *rest)
        with open(base + ".svg", "w", encoding="utf-8") as f:
            f.write(svg)
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--window-size={w},{h}", "--force-device-scale-factor=2",
                        f"--screenshot={base}.png", pathlib.Path(base + ".svg").as_uri()],
                       check=True, capture_output=True)
        print("ok", f"{NAME}-{name}.png", w, h)

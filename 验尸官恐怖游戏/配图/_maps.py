"""按剧本里的方位描写画示意平面图，输出 SVG，再用 Chrome 截成 PNG。"""
import colorsys, os, pathlib, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = os.environ.get("CHROME") or next(
    (p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                 "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if os.path.exists(p)),
    "chrome")

FONT = "Microsoft YaHei, PingFang SC, sans-serif"
TITLE_FONT = "Noto Serif SC, Source Han Serif SC, SimSun, Songti SC, serif"
WALL = "#3a3a3a"


def night(svg):
    """整张图翻成夜里的蓝图：亮的压暗，暗的提亮，颜色收一点饱和度。"""
    def conv(m):
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        hue, light, sat = colorsys.rgb_to_hls(*rgb)
        light = 0.105 + 0.76 * (1 - light)
        if sat < 0.12:
            hue, sat = 0.56, 0.14
        sat *= 0.62
        return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(hue, light, sat))
    return re.sub(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z])", conv, svg)


class Map:
    def __init__(self, w, h, title, sub=""):
        self.w, self.h = w, h
        self.items = []
        self.mid = []
        self.top = []
        self.title, self.sub = title, sub

    def rect(self, x, y, w, h, fill="#fafafa", stroke=WALL, sw=3, dash=None, rx=0, op=1):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def room(self, x, y, w, h, name, sub=None, fill="#fafafa", size=20, dash=None, sub_size=13, ny=None):
        self.rect(x, y, w, h, fill=fill, dash=dash)
        cy = y + h / 2 if ny is None else ny
        self.text(x + w / 2, cy - (8 if sub else -7), name, size, weight="bold")
        if sub:
            for i, line in enumerate(sub.split("\n")):
                self.text(x + w / 2, cy + 14 + i * (sub_size + 4), line, sub_size, color="#555")

    def text(self, x, y, s, size=14, color="#222", anchor="middle", weight="normal", italic=False):
        st = ' font-style="italic"' if italic else ""
        self.top.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}" font-family="{FONT}"{st}>{s}</text>')

    def lines(self, x, y, lines, size=13, color="#444", anchor="start", gap=None):
        gap = gap or size + 6
        for i, s in enumerate(lines):
            self.text(x, y + i * gap, s, size, color, anchor)

    def line(self, x1, y1, x2, y2, color=WALL, sw=2, dash=None, arrow=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        a = ' marker-end="url(#arr)"' if arrow else ""
        self.items.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}{a}/>')

    def door(self, x1, y1, x2, y2, color="#d9822b"):
        """门：在墙上画一段粗的橙色线。"""
        self.mid.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="6"/>')

    def circle(self, cx, cy, r, fill="#fff", stroke=WALL, sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def poly(self, pts, fill, stroke="none", sw=1, op=1, dash=None):
        p = " ".join(f"{x},{y}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<polygon points="{p}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def callout(self, x, y, tx, ty, s, size=13, anchor="start"):
        self.top.append(f'<line x1="{x}" y1="{y}" x2="{tx}" y2="{ty}" stroke="#888" stroke-width="1"/>')
        self.top.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#888"/>')
        self.text(tx + (4 if anchor == "start" else -4), ty + 4, s, size, "#333", anchor)

    def compass(self, x, y):
        self.poly([(x, y - 26), (x - 9, y + 6), (x, y), (x + 9, y + 6)], fill="#333")
        self.text(x, y - 32, "北", 15, weight="bold")

    def svg(self):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                '<defs><marker id="arr" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">'
                '<path d="M0,0 L10,5 L0,10 z" fill="#888"/></marker>'
                '<pattern id="rain" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(20)">'
                '<line x1="0" y1="0" x2="0" y2="6" stroke="#7aa7d6" stroke-width="1.2"/></pattern></defs>'
                f'<rect width="100%" height="100%" fill="#ffffff"/>')
        t = (f'<text x="30" y="42" font-size="26" letter-spacing="2" font-family="{TITLE_FONT}" fill="#111">{self.title}</text>'
             f'<text x="30" y="68" font-size="14" font-family="{FONT}" fill="#777">{self.sub}</text>')
        return night(head + t + "".join(self.items) + "".join(self.mid) + "".join(self.top) + "</svg>")


def legend_door(m, x, y):
    m.door(x, y, x + 30, y)
    m.text(x + 38, y + 5, "门", 13, anchor="start")


# ---------------------------------------------------------------- 01 樱桃红
def map01():
    m = Map(1480, 820, "《樱桃红》圣安妮县医院老楼 · 地下一层",
            "示意图，不按比例。走廊东西向约 60 米；西半段 1990 年翻新，东半段还是 1951 年的老样子。")
    m.compass(1420, 110)
    cy0, cy1 = 380, 440  # 走廊
    # 隧道
    m.rect(30, 395, 170, 30, fill="#e6e6e6", sw=2)
    m.text(115, 415, "地下隧道 → 新楼急诊", 13, "#555")
    # 走廊
    m.rect(200, cy0, 420, 60, fill="#f3f3ee")
    m.rect(620, cy0, 530, 60, fill="#d6ece2")
    m.text(410, 416, "西段：白吊顶、日光灯（一根在闪）", 13, "#555")
    m.text(885, 416, "东段：管道裸露裹石棉布、薄荷绿瓷砖、铁丝罩灯泡", 13, "#2f5f4a")
    # 监控视野
    m.poly([(628, 410), (1150, 383), (1150, 437)], fill="#f2c94c", op=0.25)
    # 防火门框
    m.line(620, cy0 - 2, 620, cy1 + 2, color="#c0392b", sw=3, dash="6,5")
    m.callout(620, 440, 620, 650, "防火门框（门扇已拆）", anchor="start")
    m.poly([(624, 388), (640, 382), (640, 394)], fill="#c0392b")
    m.callout(636, 388, 700, 150, "天花板上的监控摄像头，朝东（黄色＝拍到的范围）")
    m.callout(612, 382, 560, 150, "墙上报警器", anchor="end")
    # 隧道门
    m.door(200, cy0 + 8, 200, cy1 - 8, color="#7f8c8d")
    m.callout(200, 430, 150, 500, "隧道门：22:00 自动落锁", anchor="end")
    # 北侧
    m.room(200, 180, 170, 200, "警卫室", "监视器（看东段）\n录像机、值班日志\n钥匙柜、内线电话\n老牧羊犬", fill="#fff8e7")
    m.door(250, cy0, 300, cy0)
    m.room(370, 180, 250, 200, "解剖室", "不锈钢台、无影灯\n拍立得、录音机\n高处磨砂小窗（雪压着）")
    m.door(460, cy0, 510, cy0)
    m.room(620, 180, 300, 200, "冷藏间", "遗体在这里接收")
    m.door(740, cy0, 790, cy0)
    m.room(920, 180, 230, 200, "楼梯间", "通上面封掉的楼层")
    m.door(1010, cy0, 1060, cy0)
    # 南侧
    m.room(200, 440, 170, 170, "病理办公室", "主角的办公室", fill="#fff8e7")
    m.door(250, cy1, 300, cy1)
    m.room(370, 440, 250, 170, "检验室", "抽血、血样检验")
    m.door(460, cy1, 510, cy1)
    m.room(620, 440, 300, 170, "维修间", "")
    m.door(740, cy1, 790, cy1)
    m.room(920, 440, 230, 170, "货梯", "")
    m.door(1010, cy1, 1060, cy1)
    # 锅炉房
    m.room(1150, 200, 200, 400, "锅炉房", "比走廊低两级台阶\n热，空气在晃", fill="#fbe6d4", ny=395)
    m.door(1150, cy0 + 8, 1150, cy1 - 8)
    m.callout(1150, 436, 1080, 660, "铁门：B-1 钥匙，闭门器，关上自动锁", anchor="end")
    m.rect(1175, 222, 110, 70, fill="#f0a04b", sw=2, rx=8)
    m.text(1230, 262, "左锅炉（在烧）", 13)
    m.rect(1175, 508, 110, 70, fill="#cfcfcf", sw=2, rx=8)
    m.text(1230, 548, "右锅炉（冷）", 13)
    for i in range(4):
        m.circle(1190 + i * 26, 312, 8, fill="#d63b2f", stroke="#7a1a12")
    m.text(1230, 340, "四个红手轮阀门", 12, "#7a1a12")
    m.line(1350, 230, 1350, 300, color="#2c6fbb", sw=8)
    m.text(1360, 268, "排风扇", 12, "#2c6fbb", anchor="start")
    m.line(1350, 500, 1350, 560, color="#2c6fbb", sw=8)
    m.lines(1360, 520, ["进风百叶", "（齐膝高，", "通室外，", "飘雪末）"], 12, "#2c6fbb")
    # 说明
    legend_door(m, 30, 700)
    m.lines(30, 740, [
        "· 全程底噪：东头锅炉的轰鸣，越往东越响；日光灯的嗡嗡声。",
        "· 警卫室的监视器只拍走廊东段（交界处那台摄像头朝东）。",
        "· 老楼地面以上早已封闭，只剩地下一层在用。房间在南北两侧的分布为示意。",
    ], 14)
    return m


# ---------------------------------------------------------------- 05 拉撒路
def map05():
    m = Map(1400, 900, "《拉撒路》县纪念医院 · 地下（1911 年旧院地基，1962 年改建）",
            "示意图，不按比例。剧本给出的是 L 形走廊、解剖区和办公室隔着走廊相对；左右朝向和配电箱位置为示意。")
    m.compass(1340, 110)
    # 走廊：长边横向，短边往下
    m.rect(260, 420, 820, 60, fill="#eef3ea")
    m.rect(1020, 480, 60, 230, fill="#eef3ea")
    m.line(1020, 480, 1080, 480, color="#eef3ea", sw=6)
    m.text(640, 456, "L 形走廊：水磨石地面，日光灯一半不亮；暖气管走天花板，每 20 秒“嘶——咚、咚、咚”", 13, "#555")
    # 长边西头：电梯、楼梯间
    m.room(140, 340, 120, 100, "电梯", "夜间凭钥匙", fill="#ececec", size=17)
    m.room(140, 440, 120, 100, "楼梯间", "石棉作业\n塑料布封死", fill="#ececec", size=17)
    m.door(260, 350, 260, 400, color="#7f8c8d")
    m.door(260, 460, 260, 520, color="#999")
    # 短边尽头：装卸平台
    m.room(960, 710, 180, 110, "装卸平台", "水泥台、老磅秤\n登记本", fill="#f2ecdf", size=17)
    m.door(1030, 710, 1070, 710)
    m.door(1010, 820, 1090, 820, color="#7f8c8d")
    m.rect(940, 820, 220, 50, fill="url(#rain)", stroke="#7aa7d6", sw=1, dash="4,4")
    m.text(930, 850, "双开铁门（带小窗）→ 室外雨棚：黄灯、公用电话", 13, "#2c6fbb", anchor="end")
    # 解剖区
    m.rect(330, 90, 600, 330, fill="#f7f1f1", stroke="#8e3b3b", sw=4)
    m.text(945, 112, "← 解剖区：只有一扇门通走廊", 14, "#8e3b3b", anchor="start", weight="bold")
    m.room(330, 200, 330, 220, "解剖室", None, fill="#fff5ef", ny=250)
    m.text(495, 272, "1930 年代老教学解剖室，29°C，满屋水汽", 12, "#555")
    m.door(460, 420, 510, 420)
    m.callout(485, 420, 470, 560, "解剖区木门：内侧有插销（用钥匙开）", anchor="end")
    # 台子 头朝里墙（北）、脚朝走廊门
    m.rect(470, 300, 50, 100, fill="#d5dbe0", sw=2, rx=6)
    m.text(495, 315, "头", 11, "#333")
    m.text(495, 396, "脚", 11, "#333")
    m.circle(495, 340, 34, fill="none", stroke="#b38b2d", sw=2, dash="5,4")
    m.text(345, 292, "台子正上方吊着黄铜框教学镜（起雾）", 12, "#8a6a1d", anchor="start")
    m.rect(338, 208, 50, 28, fill="#c9a27e", sw=1)
    m.text(363, 250, "暖气片", 11, "#555")
    m.rect(600, 380, 50, 30, fill="#eee", sw=1)
    m.text(625, 400, "电话", 11, "#555")
    # 冷藏间
    m.room(660, 200, 270, 220, "冷藏间", "四格抽屉冷柜（2 号格）\n圆盘温度记录仪", fill="#e8f1f8")
    m.door(660, 300, 660, 350)
    # 储藏室
    m.room(330, 90, 600, 110, "储藏室", "相纸、灯泡、心电图车；架子上一箱箱胶片", fill="#f3f3f3")
    m.door(560, 200, 610, 200)
    # 办公室
    m.room(520, 480, 240, 130, "办公室", "伊芙琳退休前的办公室\n绿罩台灯、钥匙板、铁皮柜", fill="#fff8e7")
    m.door(610, 480, 660, 480)
    # 配电箱
    m.rect(820, 480, 40, 22, fill="#9aa3ab", sw=1)
    m.callout(840, 502, 860, 640, "配电箱（14 号闸＝冷藏）")
    legend_door(m, 30, 640)
    m.lines(30, 680, [
        "· 进入顺序：办公室 → 走廊 → 解剖区木门 → 解剖室；",
        "  解剖室有两扇内门：一扇通冷藏间，一扇通储藏室。",
        "· 戴尔会从装卸平台那头进来；电梯要钥匙，楼梯间被封，",
        "  所以这层楼对外只剩装卸平台一个口子。",
    ], 14)
    return m


# ---------------------------------------------------------------- 08 反位
def map08():
    m = Map(1400, 900, "《反位》医院地下一层",
            "示意图，不按比例。走廊东西向约 40 米。新、老解剖室共用一面墙，墙上是观察窗；两屋布置左右镜像。")
    m.compass(1340, 110)
    # 装卸台（室外）
    m.poly([(100, 100), (640, 100), (640, 160), (360, 160), (360, 320), (100, 320)],
           fill="#eef0f2", stroke="#7f8c8d", sw=2, dash="6,4")
    m.text(230, 130, "装卸台（室外）：钠灯、雾、坡道", 14, "#555")
    # 收尸间
    m.room(360, 160, 280, 160, "收尸间", "水泥地，铁丝罩灯泡", fill="#f2ecdf")
    m.door(430, 160, 520, 160, color="#7f8c8d")
    m.text(475, 152, "卷帘门（铁链锁）", 11, "#555")
    m.door(560, 160, 600, 160)
    m.callout(580, 160, 660, 200, "铁皮小门（闭门器）+ 对讲机 → 装卸台")
    # 老解剖室
    m.room(100, 320, 260, 230, "老解剖室", "1928 年 · 现作认尸室\n黄瓷砖、黑白格地面\n白瓷台", fill="#f4efe2", ny=410)
    m.door(180, 320, 230, 320)
    m.callout(205, 320, 60, 250, "铁门 → 装卸台", anchor="start")
    m.door(110, 550, 160, 550)
    m.callout(135, 550, 60, 640, "旧木门“认尸室 VIEWING”（锁着，黄铜老钥匙）")
    m.rect(318, 470, 30, 40, fill="#c9a27e", sw=1)
    m.text(300, 500, "椅子", 11, "#555", anchor="end")
    # 新解剖室
    m.room(360, 320, 280, 230, "新解剖室", "1971 年 · 白瓷砖\n水磨石、地漏", fill="#f6fbff", ny=500)
    m.rect(410, 405, 150, 40, fill="#d5dbe0", sw=2, rx=6)
    m.text(420, 430, "头", 11, anchor="start")
    m.text(485, 430, "不锈钢台", 12)
    for i in range(4):
        m.rect(380 + i * 62, 322, 56, 20, fill="#cfd8dc", sw=1)
    m.text(500, 393, "冷柜 ×4（两头都能开，两头编号相反）", 12, "#37474f")
    m.door(560, 550, 620, 550)
    m.text(590, 542, "推拉门", 11, "#555")
    m.rect(612, 470, 24, 40, fill="#cfe3f0", sw=1)
    m.text(605, 525, "水池+小镜", 11, "#555", anchor="end")
    m.text(632, 462, "挂钟", 11, "#555", anchor="end")
    # 观察窗
    m.line(360, 380, 360, 470, color="#2c6fbb", sw=9)
    m.text(352, 440, "观察窗", 12, "#2c6fbb", anchor="end", weight="bold")
    m.rect(363, 360, 18, 16, fill="#999", sw=1)
    m.text(386, 372, "对讲", 11, "#555", anchor="start")
    # 窄过道
    m.rect(640, 160, 40, 390, fill="#f3f3f3", sw=2)
    m.text(660, 330, "窄", 13, "#666")
    m.text(660, 348, "过", 13, "#666")
    m.text(660, 366, "道", 13, "#666")
    m.door(645, 550, 675, 550)
    m.door(640, 220, 640, 260)
    # 走廊
    m.rect(100, 550, 1200, 60, fill="#f3f3ee")
    m.text(700, 585, "走廊（日光灯隔一盏亮一盏）", 14, "#555")
    m.rect(104, 560, 30, 16, fill="#d63b2f", stroke="none")
    m.text(119, 573, "EXIT", 9, "#fff", weight="bold")
    for i in range(14):
        m.line(160 + i * 82, 610, 210 + i * 82, 610, color="#7aa7d6", sw=5)
    m.text(700, 632, "南墙高处一排窄窗，窗台齐外面地面（外面是停车场）；夜里雾贴上来，一排窗变成一排长条镜子", 12, "#2c6fbb")
    # 中段
    m.room(720, 400, 170, 150, "病理办公室", "钥匙颜色表\n证物抽屉", fill="#fff8e7", size=17)
    m.door(780, 550, 830, 550)
    m.room(890, 440, 80, 110, "货梯", None, fill="#ececec", size=15)
    m.rect(975, 520, 30, 30, fill="#9aa3ab", sw=1)
    m.callout(990, 535, 1000, 670, "电闸箱：B1-07 新屋照明 / B1-08 冷柜 / B1-09 老屋")
    # 放射科
    m.rect(1030, 380, 270, 170, fill="none", stroke="#6c3483", sw=2, dash="6,4")
    m.text(1165, 372, "放射科（都锁着）", 13, "#6c3483", weight="bold")
    m.room(1030, 400, 100, 150, "读片室", "红钥匙", size=15, sub_size=11)
    m.room(1130, 400, 90, 150, "技师\n休息间", "黄钥匙", size=14, sub_size=11)
    m.room(1220, 400, 80, 150, "暗房", "黑钥匙\n最里头", size=15, sub_size=11, fill="#f6dede")
    for x in (1060, 1155, 1240):
        m.door(x, 550, x + 30, 550)
    # 镜像轴
    m.line(360, 300, 360, 320, color="#2c6fbb", sw=1, dash="3,3")
    legend_door(m, 30, 690)
    m.lines(30, 730, [
        "· 观察窗是单向玻璃：哪边亮，哪边看到的就是镜子；暗的那边能看见亮的那边。",
        "· 两间解剖室互为镜像：新屋的冷柜在北墙，老屋同一位置是通装卸台的铁门；新屋观察窗在西墙，老屋在东墙。",
        "· 冷柜南面开在新解剖室，北面开在收尸间。“从哪头数”就是从这里来的。",
        "· 新屋的门、老屋的门、收尸间的门、老屋北墙铁门，四个口都通得到装卸台一带，有人可以绕着走。",
        "· 走廊上房间的南北位置剧本没写死；南墙是窄窗，所以这里把房间都画在北侧。",
    ], 14)
    return m


# ---------------------------------------------------------------- 04 尸解
def map04():
    m = Map(1400, 960, "《尸解》城外义庄（一进小院，三十来步见方）",
            "示意图，不按比例。四面都是房子，没有院墙可翻；大门从外面锁上，要到鸡叫才开。")
    m.compass(1340, 110)
    # 外围
    m.text(700, 100, "北：院外是后山", 15, "#666")
    # 檐下（不淋雨）底色
    m.rect(200, 300, 1000, 500, fill="#f5efe2", stroke="none", sw=0)
    # 北排
    m.room(200, 120, 280, 180, "灶间", "糟醋、甘草", fill="#fff")
    m.rect(480, 120, 440, 180, fill="url(#rain)", stroke=WALL, sw=3)
    m.text(700, 205, "天井（露天，淋雨）", 20, weight="bold")
    m.text(700, 228, "去灶间、值房都要穿过这里", 13, "#555")
    m.room(920, 120, 280, 180, "值房", "板床、寄柩簿、油灯\n一罐蝉蜕", fill="#fff")
    m.door(480, 190, 480, 240)
    m.door(920, 190, 920, 240)
    # 卞伯
    m.room(1230, 140, 140, 140, "卞伯的小屋", "后墙外，在院外", fill="#f0f0f0", size=15, dash="6,4", sub_size=11)
    m.rect(1194, 195, 12, 30, fill="#c9a27e", sw=1)
    m.lines(1215, 305, ["值房墙上一拃宽的方洞，", "挡着木板；敲板子，", "卞伯在墙外回话"], 12, "#333")
    # 正堂
    m.room(480, 300, 440, 300, "正堂", None, fill="#fff", ny=330)
    m.text(700, 352, "九步宽、七步深；没有天花板，梁和屋脊很高", 12, "#555")
    m.door(650, 300, 750, 300)
    m.text(700, 292, "后门", 12, "#a0522d")
    # 天窗与停尸台
    m.rect(670, 410, 60, 60, fill="none", stroke="#2c6fbb", sw=2, dash="5,4")
    m.rect(640, 420, 120, 80, fill="#3b3b3b", sw=2, rx=3)
    m.text(700, 445, "停尸台", 12, "#fff")
    m.text(700, 462, "七星板", 12, "#fff")
    for (dx, dy) in [(-40, 482), (-25, 488), (-8, 485), (8, 480), (22, 490), (36, 484), (45, 474)]:
        m.circle(700 + dx, dy, 3, fill="#f2c94c", stroke="#f2c94c", sw=1)
    m.callout(670, 415, 470, 380, "头顶天窗（一臂见方）垂下铁链，缠住七颗钉", 12, anchor="end")
    m.line(480, 440, 920, 440, color="#8e3b3b", sw=2, dash="10,6")
    m.callout(490, 440, 470, 470, "屋脊（红虚线）：天窗上方竖着一把铁剑，", 12, anchor="end")
    m.text(466, 490, "链子拴在剑上，剑在引雷", 12, "#333", anchor="end")
    m.rect(560, 318, 280, 0, fill="none", sw=0)
    m.rect(580, 375, 240, 24, fill="#e8d6a8", sw=1)
    m.text(700, 392, "北墙供桌：四支白烛、香炉、牌位、供果", 11)
    m.rect(880, 500, 30, 50, fill="#222", sw=1)
    m.text(875, 530, "经箱", 12, "#333", anchor="end")
    m.rect(492, 312, 34, 30, fill="#e7c9a0", sw=1)
    m.text(530, 332, "鸡笼", 12, "#333", anchor="start")
    for (x, y) in [(495, 315), (905, 315), (495, 585), (905, 585)]:
        m.circle(x, y, 6, fill="#d63b2f", stroke="#7a1a12", sw=1)
    m.text(700, 585, "四角各一盏红灯笼", 11, "#7a1a12")
    m.door(650, 600, 750, 600)
    # 两侧
    m.rect(200, 300, 280, 300, fill="#e7e7e7", stroke=WALL, sw=3)
    m.text(340, 560, "（墙体 / 屋背）", 13, "#999")
    m.rect(920, 300, 280, 300, fill="#e7e7e7", stroke=WALL, sw=3)
    m.text(1060, 560, "（墙体 / 屋背）", 13, "#999")
    # 南排
    m.room(200, 600, 280, 200, "西厢 · 检验房", "检验箱、银钗、尸图", fill="#fff")
    m.rect(480, 600, 440, 70, fill="#efe3c8", stroke=WALL, sw=2)
    m.text(700, 642, "檐廊（有檐，不淋雨）", 15, weight="bold")
    m.room(920, 600, 280, 200, "东厢 · 寄柩房", "停放待葬的棺柩", fill="#fff")
    m.door(480, 615, 480, 655)
    m.door(920, 615, 920, 655)
    m.room(600, 670, 200, 130, "门厅", "", fill="#fff")
    m.door(650, 670, 750, 670)
    m.door(640, 800, 760, 800, color="#7a1a12")
    m.text(700, 830, "南：大门（从外面锁上）", 15, "#7a1a12", weight="bold")
    m.text(700, 852, "门外雨里跪着栖真观的道士和监院", 13, "#555")
    m.line(1200, 640, 1240, 600, color="#6d4c41", sw=4)
    m.line(1212, 650, 1252, 610, color="#6d4c41", sw=4)
    m.lines(1212, 690, ["东边屋檐外的梯子：", "云游道士从这里上屋顶。", "余七走正堂的天窗"], 12, "#333")
    legend_door(m, 30, 890)
    m.rect(140, 878, 40, 20, fill="#f5efe2", stroke="none")
    m.text(186, 893, "有檐，走动不淋雨", 13, anchor="start")
    m.rect(340, 878, 40, 20, fill="url(#rain)", stroke="#7aa7d6", sw=1)
    m.text(386, 893, "露天", 13, anchor="start")
    m.text(470, 893, "正堂后门通天井；门厅、檐廊、东西厢、正堂之间都有檐。", 13, "#444", anchor="start")
    return m


# ---------------------------------------------------------------- 06 隔离
def map06():
    m = Map(1400, 900, "《隔离》锡达福克县立医院 · 地下一层",
            "示意图，不按比例。剧本只定了：房间都在一条 L 形走廊上，解剖间在拐角，走廊尽头是机电走廊的铁门。其余房间的先后顺序为示意。")
    m.compass(1340, 110)
    # 走廊
    m.rect(120, 380, 920, 60, fill="#f1ede2")
    m.rect(980, 440, 60, 360, fill="#f1ede2")
    m.line(980, 440, 1040, 440, color="#f1ede2", sw=6)
    m.text(560, 416, "L 形走廊：米色水磨石，中间一条推车压出的黑印；日光灯隔一根亮一根", 13, "#555")
    m.rect(990, 650, 40, 150, fill="#e0e4e0", sw=0)
    m.lines(1048, 680, ["机电走廊"], 15, "#333")
    m.door(985, 800, 1035, 800, color="#556b5d")
    m.rect(1000, 792, 20, 16, fill="#cfe3f0", sw=1)
    m.callout(1020, 800, 1130, 790, "铁门（锁），带 20 厘米观察窗")
    m.rect(975, 700, 10, 40, fill="#c9a27e", sw=1)
    m.callout(975, 720, 900, 720, "登记簿（锅炉、地漏、虫害防治）", anchor="end")
    m.rect(860, 816, 300, 30, fill="#fde3c8", stroke="#d9822b", sw=1, dash="4,4")
    m.text(1010, 837, "铁门后：焚化炉前室（1961 年以前是 B1-7）", 12, "#a04f00")
    # 解剖间（拐角）
    m.room(1040, 160, 280, 280, "隔离解剖间", "全层唯一的负压房间", fill="#e5f0fb", ny=250)
    m.lines(1060, 300, ["· 层流罩、不锈钢台", "· 白板（证据墙）、电钟", "· 对讲面板 1–7 号线", "· 脚踏口述录音机"], 12, "#333")
    m.line(1040, 360, 1040, 420, color="#7d3c98", sw=8)
    m.callout(1040, 390, 1030, 150, "传递窗（双门互锁、紫外灯）：样本从这里递到走廊", anchor="end")
    # 前室
    m.room(1040, 440, 220, 180, "前室", "穿脱缓冲区：塑料帘、镜子\n备用服装柜、脚印贴纸", fill="#f6f6f6", size=17)
    m.door(1040, 530, 1040, 580)
    m.door(1120, 440, 1170, 440, color="#c0392b")
    m.callout(1170, 440, 1270, 480, "里门：绿灯才开", 12)
    # 北侧房间
    m.room(120, 200, 300, 180, "病理医生办公室", "电话、对讲机主机（1–7）\n档案柜、气动管道站\n九寸监视器（四个画面）", fill="#fff8e7", size=17)
    m.door(240, 380, 290, 380)
    m.room(420, 200, 300, 180, "标本与试剂室", "显微镜、加热板\n试剂冰箱、秒表", size=17)
    m.door(540, 380, 590, 380)
    m.room(720, 200, 260, 180, "冷藏间", "四格冷柜\n一排带锁遗物柜", fill="#e8f1f8", size=17)
    m.door(830, 380, 880, 380)
    legend_door(m, 30, 680)
    m.lines(30, 720, [
        "· 按规程只能待在解剖间。每开一道门，机电间都看得见。",
        "· 楼上的人最多只能下到机电走廊那道铁门。",
        "· 东西从传递窗送出去，由走廊这边的人接走；",
        "  谁来接由玩家决定。",
    ], 14)
    return m


# ---------------------------------------------------------------- 新剧本：起死回生之夜
def map_qisi():
    m = Map(1500, 1270, "《起死回生之夜》森林里的老宅 · 一层和地下室",
            "示意图，不按比例。房间位置随时可改：编辑本函数，再运行 python3 _maps.py 地图-起死回生之夜")
    m.compass(1440, 150)
    wood, red = "#d9c6a5", "#c0392b"

    # ---------- 一层
    m.text(60, 116, "一层", 18, anchor="start", weight="bold")
    # 北侧一排
    m.room(60, 130, 300, 230, "餐厅", "长餐桌，摆好了餐具")
    m.room(360, 130, 240, 230, "厨房", "刀具、冰柜")
    m.room(600, 130, 280, 230, "书房", "凶手的病历、旧文件")
    m.room(880, 130, 480, 230, "主卧", "病床、吊瓶\n凶手生病后住在这里")
    m.door(360, 220, 360, 270)
    # 长廊
    m.rect(60, 360, 1180, 80, fill="#f3f3ee")
    m.text(650, 405, "长廊：花瓶、挂画，体现主人的品味", 14, "#555")
    for x in (120, 300, 620, 880, 1160):
        m.circle(x, 371, 7, fill="#cfe3f0", sw=1)
    for x in (450, 700, 960, 1190):
        m.circle(x, 429, 7, fill="#cfe3f0", sw=1)
    for x in (180, 450, 700, 1000):
        m.door(x, 360, x + 50, 360)
    # 南侧一排
    m.rect(60, 440, 460, 250, fill="#fff8e7")
    m.room(520, 440, 140, 250, "厕所", "小厕所", size=18)
    m.room(660, 440, 340, 250, "侧卧", "")
    m.room(1000, 440, 240, 250, "楼梯", "上二楼\n（封死，去不了）", size=18, dash="8,6")
    for x in (565, 780):
        m.door(x, 440, x + 50, 440)
    m.door(1090, 440, 1140, 440, color="#999")
    # 地下室楼梯（长廊尽头）
    m.rect(1240, 360, 120, 330, fill="#ececec")
    m.text(1300, 404, "地下室楼梯", 15, weight="bold")
    m.text(1300, 426, "门锁着", 13, "#555")
    for y in range(480, 680, 20):
        m.line(1256, y, 1344, y, sw=1)
    m.door(1240, 375, 1240, 425, color=red)

    # 客厅和里面的东西
    m.text(290, 482, "客厅", 20, weight="bold")
    m.text(290, 504, "第一关：门锁密码", 13, "#555")
    m.door(270, 440, 330, 440, color=red)
    m.text(300, 460, "密码门（8 位）", 12, "#8e2a1f")
    m.circle(180, 452, 9, fill="#fff", sw=2)
    m.text(180, 480, "挂钟", 12, "#444")
    m.line(390, 444, 450, 444, color="#a08060", sw=5)
    m.text(420, 466, "剪报", 12, "#444")
    m.rect(78, 470, 40, 160, fill=wood, sw=2, rx=6)
    m.text(98, 555, "沙发", 13)
    m.circle(110, 605, 4, fill="#f2c94c", stroke="#8a6d1f", sw=1)
    m.callout(110, 605, 150, 640, "耳环", 12)
    m.rect(78, 640, 40, 34, fill="#dddddd", sw=2, rx=3)
    m.text(98, 662, "座机", 12)
    m.rect(240, 545, 100, 60, fill="#e8d9c0", sw=2, rx=4)
    m.text(290, 572, "桌子", 13)
    m.text(290, 592, "立牌·压力板", 11, "#555")
    m.rect(478, 480, 30, 160, fill=wood, sw=2, rx=3)
    m.text(493, 562, "柜", 13)
    m.callout(478, 600, 420, 640, "两个抽屉", 12, anchor="end")
    m.door(260, 690, 330, 690)
    m.rect(220, 690, 150, 50, fill="#e6e6e6", sw=1, dash="4,4")
    m.text(295, 720, "门廊", 13, "#555")
    m.text(295, 770, "↑ 从森林小路进来", 13, "#555")

    # ---------- 地下室
    m.text(60, 826, "地下室", 18, anchor="start", weight="bold")
    m.line(1300, 700, 1300, 832, color="#888", sw=2, dash="6,5", arrow=True)
    m.room(60, 840, 380, 260, "监控室", "凶手在这里看着你")
    m.room(440, 840, 560, 260, "最后的机关房", "第一轮结尾：小哥死在这里", fill="#fbe6d4")
    m.room(1000, 840, 240, 260, "杂物角", "女人醒来后躲在这里")
    m.rect(1240, 840, 120, 260, fill="#ececec")
    m.text(1300, 870, "楼梯", 15, weight="bold")
    for y in range(900, 1090, 20):
        m.line(1256, y, 1344, y, sw=1)
    m.door(440, 950, 440, 1000)
    m.door(1000, 950, 1000, 1010, color="#999")
    m.door(1240, 1000, 1240, 1050)

    # ---------- 说明
    legend_door(m, 60, 1138)
    m.door(140, 1138, 170, 1138, color=red)
    m.text(178, 1143, "锁着的门", 13, anchor="start")
    m.lines(60, 1180, [
        "· 已定：客厅（第一关）、长廊、厕所；还要有厨房、书房、主卧、侧卧、地下室，里面放什么还没定。",
        "· 暂定（还没确认）：餐厅、通二楼的楼梯（封死）、地下室里的监控室、最后的机关房、杂物角。",
        "· 客厅里能碰的东西：大门、剪报、挂钟、座机、沙发缝里的耳环、两个抽屉；桌子上是蛋糕和“外卖放这”的立牌。",
    ], 14, gap=24)
    return m


MAPS = {
    "地图-起死回生之夜": map_qisi,
    "地图-01-樱桃红": map01,
    "地图-04-尸解": map04,
    "地图-05-拉撒路": map05,
    "地图-06-隔离": map06,
    "地图-08-反位": map08,
}

if __name__ == "__main__":
    only = sys.argv[1:]
    for name, fn in MAPS.items():
        if only and name not in only:
            continue
        m = fn()
        svg = os.path.join(HERE, name + ".svg")
        png = os.path.join(HERE, name + ".png")
        with open(svg, "w", encoding="utf-8") as f:
            f.write(m.svg())
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--window-size={m.w},{m.h}", "--force-device-scale-factor=1",
                        f"--screenshot={png}", pathlib.Path(svg).as_uri()],
                       check=True, capture_output=True)
        print("ok", png)

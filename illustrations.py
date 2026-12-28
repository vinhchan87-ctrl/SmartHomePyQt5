"""Minh họa vector vẽ bằng Qt: không cần tải ảnh hoặc truy cập Internet."""
import math
import random
import time
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PyQt5.QtWidgets import QWidget


def gradient(x1, y1, x2, y2, *colors):
    g = QLinearGradient(x1, y1, x2, y2)
    for i, c in enumerate(colors):
        g.setColorAt(i / (len(colors)-1), QColor(c))
    return g


def glow(x, y, radius, color, alpha=160):
    g = QRadialGradient(x, y, radius)
    col = QColor(color)
    col.setAlpha(alpha)
    g.setColorAt(0, col)
    col.setAlpha(0)
    g.setColorAt(1, col)
    return g


def rect(p, x, y, w, h, color, r=0):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color) if isinstance(color, str) else color)
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def ellipse(p, x, y, w, h, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color) if isinstance(color, str) else color)
    p.drawEllipse(QRectF(x, y, w, h))


def poly(p, points, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color) if isinstance(color, str) else color)
    p.drawPolygon(QPolygonF([QPointF(*xy) for xy in points]))


def line(p, xy, color, width=1):
    p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline(QPolygonF([QPointF(*x) for x in xy]))


def path(p, shape, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color) if isinstance(color, str) else color)
    p.drawPath(shape)


def star(p, x, y, r, color):
    poly(p, [(x,y-r),(x+r*.25,y-r*.25),(x+r,y),(x+r*.25,y+r*.25),
             (x,y+r),(x-r*.25,y+r*.25),(x-r,y),(x-r*.25,y-r*.25)], color)


class WeatherIcon(QWidget):
    """Biểu tượng theo mã thời tiết và trạng thái ngày/đêm từ API."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 46)
        self.condition = "clear"
        self.is_day = False

    def set_condition(self, condition, is_day):
        self.condition = condition
        self.is_day = is_day
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.condition in ("clear", "partly") and self.is_day:
            p.save()
            p.translate(21, 21)
            for _ in range(8):
                line(p, [(0, -15), (0, -19)], "#ffcc70", 2.6)
                p.rotate(45)
            ellipse(p, -11, -11, 22, 22, gradient(0, -11, 0, 11, "#fff1a9", "#ffaf4e"))
            p.restore()
        elif self.condition in ("clear", "partly"):
            moon = QPainterPath()
            moon.addEllipse(QRectF(6, 7, 28, 28))
            shadow = QPainterPath()
            shadow.addEllipse(QRectF(15, 2, 25, 25))
            path(p, moon.subtracted(shadow), "#ffdf98")
            star(p, 31, 11, 4, "#fff0c4")
            star(p, 38, 20, 2, "#fff0c4")
        if self.condition != "clear":
            if self.condition == "partly":
                p.translate(7, 10)
                p.scale(.85, .85)
            elif self.condition == "cloudy":
                p.translate(0, 4)
            cloud = QPainterPath()
            cloud.moveTo(11, 32)
            cloud.cubicTo(0, 32, 0, 16, 12, 16)
            cloud.cubicTo(15, 3, 34, 4, 35, 17)
            cloud.cubicTo(46, 18, 46, 32, 35, 32)
            cloud.closeSubpath()
            path(p, cloud, gradient(0, 9, 0, 32, "#f1f6ff", "#89b9fa"))
            if self.condition == "rain":
                for x in (15, 24, 33):
                    line(p, [(x, 36), (x - 3, 41)], "#69dbff", 2.5)
            elif self.condition == "storm":
                poly(p, [(22, 25), (16, 36), (23, 36), (20, 45), (32, 31),
                         (25, 31), (29, 25)], "#ffcf65")
        p.end()


class PowerPlot(QWidget):
    """Vẽ công suất theo thời điểm lấy mẫu, không nội suy dữ liệu trước khi mở ứng dụng."""
    SECONDS = 60
    FORECAST_COLOR = "#d4b5ff"

    def __init__(self, history):
        super().__init__()
        self.history = history
        self.forecast = ()
        self.setMinimumSize(520, 196)

    def set_series(self, index, name, color):
        self.index = index
        self.name = name
        self.color = color
        self.setAccessibleName(f"Biểu đồ {name} (W) theo giờ hệ thống")

    def set_forecast(self, points):
        self.forecast = points
        self.update()

    def dashed_line(self, p, points):
        pen = QPen(QColor(self.FORECAST_COLOR), 2.6, Qt.DashLine, Qt.FlatCap, Qt.RoundJoin)
        pen.setDashPattern([2.4, 1.6])
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(*xy) for xy in points]))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        rect(p, 0, 0, w, h, gradient(0, 0, 0, h, "#1b2840", "#172135"), 19)
        if not self.history:
            p.end()
            return

        plot = QRectF(62, 57, w - 110, h - 123)
        end = self.history[-1][0]
        start = end - self.SECONDS
        peak = max(values[self.index] for _, values in self.history)
        horizon = 0
        if self.forecast:
            horizon = self.forecast[-1][0] - end
            peak = max(peak, max(value for _, value in self.forecast))
        # Lịch sử và dự báo dùng cùng tỉ lệ trên cả hai trục.
        dx = plot.width() / (self.SECONDS + horizon)
        # Bốn khoảng chia đều, làm tròn lên theo tải đang hiển thị.
        unit = 50 if peak > 400 else 5 if peak > 40 else 1
        step = max(1, math.ceil(peak / (4 * unit))) * unit
        dy = plot.height() / (4 * step)
        self.draw_axes(p, plot, start, step, dx, horizon)

        # Thiết bị giữ nguyên công suất giữa hai lần thay đổi trạng thái.
        points = []
        for timestamp, values in self.history:
            x = plot.left() + (timestamp - start) * dx
            y = plot.bottom() - values[self.index] * dy
            if points:
                points.append((x, points[-1][1]))
            points.append((x, y))
        if len(points) > 1:
            fill = gradient(0, plot.top(), 0, plot.bottom(), "#55" + self.color[1:],
                            "#05" + self.color[1:])
            poly(p, points + [(x, plot.bottom()), (points[0][0], plot.bottom())], fill)
            line(p, points, self.color, 2.6)
        if self.forecast:
            future = [(plot.left() + (t - start) * dx, plot.bottom() - value * dy)
                      for t, value in self.forecast]
            self.dashed_line(p, [points[-1], *future])
            fx, fy = future[-1]
            poly(p, [(fx, fy - 6), (fx + 6, fy), (fx, fy + 6), (fx - 6, fy)],
                 self.FORECAST_COLOR)
        ellipse(p, x - 9, y - 9, 18, 18, "#38" + self.color[1:])
        ellipse(p, x - 4.5, y - 4.5, 9, 9, self.color)
        p.end()

    def draw_axes(self, p, plot, start, step, dx, horizon):
        font = QFont("Segoe UI")
        font.setPixelSize(15)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor(self.color))
        p.drawText(QRectF(20, 12, plot.width(), 24), Qt.AlignVCenter, f"{self.name} (W)")
        font.setPixelSize(13)
        font.setWeight(QFont.Normal)
        p.setFont(font)
        p.setPen(QColor("#b4c5e0"))
        if horizon:
            x = self.width() - 287
            line(p, [(x, 24), (x + 26, 24)], self.color, 2.6)
            p.setPen(QColor("#c1d0e8"))
            p.drawText(QRectF(x + 34, 12, 105, 24), Qt.AlignVCenter, f"Lịch sử ({self.SECONDS} giây)")
            self.dashed_line(p, [(x + 142, 24), (x + 170, 24)])
            rect(p, plot.right() - horizon * dx, plot.top(), horizon * dx, plot.height(), "#21c5a1ff")
            p.setPen(QColor(self.FORECAST_COLOR))
            p.drawText(QRectF(x + 178, 12, 106, 24), Qt.AlignVCenter, f"Dự báo (+{horizon} giây)")
            p.drawText(QRectF(plot.right() - 20, plot.bottom() + 8, 40, 20),
                       Qt.AlignCenter, f"+{horizon} s")
        else:
            p.drawText(QRectF(0, 12, self.width() - 20, 24), Qt.AlignRight | Qt.AlignVCenter,
                       f"{self.SECONDS} giây gần nhất")
        p.setPen(QColor("#b4c5e0"))
        p.drawText(QRectF(plot.left(), plot.bottom() + 36, plot.width(), 20),
                   Qt.AlignCenter, "Giờ hệ thống (HH:mm:ss)")
        for i in range(5):
            y = plot.bottom() - i * plot.height() / 4
            line(p, [(plot.left(), y), (plot.right(), y)], "#526480" if not i else "#34455f")
            p.setPen(QColor("#c1d0e8"))
            p.drawText(QRectF(0, y - 10, plot.left() - 12, 20),
                       Qt.AlignRight | Qt.AlignVCenter, str(i * step))
        for seconds in range(0, self.SECONDS + 1, 10):
            x = plot.left() + seconds * dx
            now = seconds == self.SECONDS
            line(p, [(x, plot.top()), (x, plot.bottom())], "#8576ab" if now and horizon else "#34455f")
            stamp = time.strftime("%H:%M:%S", time.localtime(start + seconds))
            p.setPen(QColor(self.color if now else "#c1d0e8"))
            offset = 10 if now and horizon else 0
            p.drawText(QRectF(x - 35 - offset, plot.bottom() + 8, 70, 20), Qt.AlignCenter, stamp)


_rng = random.Random(16)
STARS = [(340+_rng.random()*850, 5+_rng.random()*163, .65+_rng.random()*1.2, _rng.random()*6)
         for _ in range(95)]
TREES = [(x, 214+_rng.random()*24, 43+_rng.random()*35) for x in range(330,1210,22)]
SHRUBS = [(x,243+_rng.random()*15,12+_rng.random()*20) for x in list(range(480,674,20))+list(range(1030,1230,19))]


class HouseScene(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state

    def paintEvent(self, _ev):
        s = self.state
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width()/1200, self.height()/302)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0,0,1200,302), 31, 31)
        p.setClipPath(clip)
        rect(p,0,0,1200,302,gradient(0,0,1200,280,"#141c48","#242653","#5462a0"))
        ellipse(p,880,-60,360,280,glow(1074,76,157,"#e3c7ff",90))
        ellipse(p,1044,49,59,59,"#fff0c4")
        for x,y,r,phase in STARS:
            c = QColor("#e9efff")
            c.setAlpha(int(70+55*(1+math.sin(s.scene_time*1.5+phase))))
            ellipse(p,x,y,r*2,r*2,c)
        for x,y in [(380,115),(690,47),(1010,101)]:
            x += 13*math.sin(s.scene_time*.12+y)
            shape = QPainterPath(QPointF(x-70,y+12))
            shape.cubicTo(x-35,y+7,x-25,y+10,x-15,y+7)
            shape.cubicTo(x+15,y-22,x+32,y-5,x+44,y+5)
            shape.quadTo(x+70,y+5,x+88,y+12)
            shape.closeSubpath()
            path(p,shape,QColor(166,161,228,46))
        poly(p,[(0,196),(155,179),(290,186),(450,147),(522,164),(605,122),(690,161),
                (785,118),(920,165),(1064,136),(1200,105),(1200,302),(0,302)],"#353868")
        poly(p,[(0,213),(290,185),(415,216),(545,178),(595,216),(747,170),
                (894,222),(1050,172),(1115,196),(1200,148),(1200,302),(0,302)],"#262c54")
        for x,b,h in TREES:
            self.tree(p,x,b,h,"#21294b")
        for x,b,h in [(475,269,102),(542,259,116),(630,260,179),(1094,254,116),(1151,265,166)]:
            self.tree(p,x,b,h,"#131e40")
        poly(p,[(0,268),(215,245),(459,250),(610,227),(788,247),(974,232),(1200,269),
                (1200,302),(0,302)],"#161f42")
        poly(p,[(551,302),(683,259),(936,239),(995,259),(849,302)],"#415575")
        for i in range(3):
            y=274+8*i
            poly(p,[(704-28*i,y),(878-10*i,y-5),(895-13*i,y-3),(683-29*i,y+4)],"#6b7c99")
        self.house(p,s)
        for i,(x,y,r) in enumerate(SHRUBS):
            ellipse(p,x-r,y-r,r*2,r*1.8,["#1b2b51","#20315b","#263762"][i%3])
            if i%4 == 1:
                star(p,x,y-1,2.2,QColor(244,218,152,148))
        rect(p,0,0,1200,302,gradient(0,0,670,0,"#ed141b40","#99141b40","#00141b40"))
        p.end()

    @staticmethod
    def tree(p,x,b,h,c):
        poly(p,[(x,b-h),(x-h*.13,b-h*.66),(x-h*.07,b-h*.67),(x-h*.20,b-h*.37),
                (x-h*.11,b-h*.39),(x-h*.28,b-h*.04),(x-3,b-h*.04),(x-3,b),
                (x+4,b),(x+4,b-h*.04),(x+h*.28,b-h*.04),(x+h*.11,b-h*.39),
                (x+h*.20,b-h*.37),(x+h*.07,b-h*.67),(x+h*.13,b-h*.66)],c)

    @staticmethod
    def house(p,s):
        # Căn nhà hai tầng: vách kính, lan can, viền mái và đèn treo.
        poly(p,[(680,241),(860,247),(1045,257),(1072,269),(655,266)],"#11172c")
        poly(p,[(688,150),(918,150),(1035,166),(1035,248),(918,258),(688,245)],"#322a43")
        rect(p,708,171,212,76,"#262237")
        poly(p,[(737,81),(917,68),(1020,87),(1020,162),(737,161)],"#392d49")
        for x in range(743,1017,7):
            line(p,[(x,89),(x,238 if x<731 else 156)],"#5b4a60",1.5)
        warm = QColor(s.light_color).lighter(155) if s.on[0] else QColor("#354365")
        if s.on[0]:
            warm = QColor.fromHsv(warm.hue(), min(125,warm.saturation()), 110+s.brightness)
            ellipse(p,682,76,345,260,glow(866,177,157,warm,104))
        shade = warm.darker(135)
        for x,y,w,h in [(794,89,38,62),(836,85,39,67),(879,82,42,72),(927,85,46,68),
                        (715,175,45,67),(764,174,44,71),(813,174,44,73),
                        (928,174,43,73),(975,172,41,71)]:
            rect(p,x,y,w,h,gradient(x,y,x+w,y+h,warm,shade))
            poly(p,[(x+4,y+2),(x+w*.51,y+2),(x+w*.26,y+h),(x+1,y+h)],QColor(255,255,255,23))
        for x,y in [(818,107),(879,101),(737,198),(998,191)]:
            line(p,[(x,y-18),(x,y-6)],"#665047",1.5)
            poly(p,[(x-10,y+2),(x-4,y-7),(x+4,y-7),(x+10,y+2)],"#65504b")
            ellipse(p,x-7,y+1,14,3,warm)
        rect(p,772,210,50,25,"#4b3b55",6)
        rect(p,768,221,58,19,"#3e304d",3)
        rect(p,872,177,43,73,"#262039")
        line(p,[(906,211),(906,225)],"#e6b786",2)
        for x in [698,918,1026]:
            rect(p,x,169,8,80,gradient(x,0,x+8,0,"#7d94b9","#c0cde2","#647caf"))
        poly(p,[(708,77),(919,52),(1048,80),(1048,90),(919,78),(708,89)],
             gradient(710,54,1000,92,"#b6c7e6","#657dab","#435484"))
        poly(p,[(708,88),(919,71),(1048,88),(1035,95),(919,79),(727,96)],"#11172a")
        line(p,[(717,90),(919,72),(1046,89)],"#e4ca9c",1.6)
        poly(p,[(674,151),(919,150),(1061,155),(1061,171),(919,166),(674,167)],"#7d95be")
        poly(p,[(674,165),(919,162),(1061,169),(1050,175),(918,167),(687,172)],"#171b31")
        line(p,[(684,167),(917,163),(1063,171)],"#ddc49a",1.5)
        line(p,[(724,151),(724,130),(916,126),(1020,135),(1020,152)],"#afcae5",1.4)
        for x in (761,799,837,875,916,965,1002):
            y=126+abs(x-916)*.064 if x>916 else 126+(916-x)*.021
            line(p,[(x,y),(x,151)],"#9fb9d7",1.3)
        line(p,[(701,246),(914,257),(1040,246)],"#c4ad89",1.2)


class DeviceArt(QWidget):
    def __init__(self, kind, state):
        super().__init__()
        self.kind, self.state = kind, state
        self.setMinimumHeight(110)

    def paintEvent(self,_ev):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f=min(self.width()/240, self.height()/218)
        p.translate((self.width()-240*f)/2, (self.height()-218*f)/2)
        p.scale(f,f)
        (self.lamp,self.fan,self.ac,self.pump)[self.kind](p)
        p.end()

    def lamp(self,p):
        s=self.state
        c=QColor(s.light_color)
        ellipse(p,46,193,148,18,glow(120,200,80,"#060a16",110))
        if s.on[0]:
            ellipse(p,1,-6,238,217,glow(120,92,111,c,85+int(1.12*s.brightness)))
            for x,y,r,k in ((39,84,10,1),(186,136,10,2)):
                star(p,x,y,r,QColor(255,238,195,int(45+27*math.sin(s.scene_time*2+k))))
        bulb=QPainterPath(QPointF(94,150))
        bulb.cubicTo(91,139,78,132,72,111)
        bulb.cubicTo(58,63,89,40,120,40)
        bulb.cubicTo(151,40,181,64,168,111)
        bulb.cubicTo(162,132,147,139,146,150)
        bulb.closeSubpath()
        color=c if s.on[0] else QColor("#38445d")
        inner=color.lighter(175 if s.on[0] else 120)
        g=QRadialGradient(105,78,75)
        g.setColorAt(0,QColor("#fffff4") if s.on[0] else inner)
        g.setColorAt(.56,inner)
        g.setColorAt(1,color)
        path(p,bulb,g)
        p.setPen(QPen(inner,1.8))
        p.setBrush(Qt.NoBrush)
        p.drawPath(bulb)
        line(p,[(81,91),(86,73),(103,58)],QColor(255,255,255,157 if s.on[0] else 48),4)
        line(p,[(99,111),(108,151)],QColor(255,246,223,200 if s.on[0] else 56),3)
        line(p,[(142,112),(132,151)],QColor(255,246,223,200 if s.on[0] else 56),3)
        rect(p,96,145,48,18,gradient(95,0,144,0,"#9daac1","#edf3fb","#728097"),7)
        rect(p,100,158,40,23,gradient(100,0,140,0,"#778397","#e0e5ed","#525e75"),4)
        for i in range(3):
            line(p,[(101,165+i*6),(138,161+i*6)],"#596379",2.6)
        ellipse(p,110,179,20,9,"#566078")

    def fan(self,p):
        s=self.state
        ellipse(p,49,178,142,40,glow(120,193,72,"#060d1c",96))
        ellipse(p,75,184,90,17,gradient(0,185,0,201,"#e7f4ff","#6c91b1"))
        rect(p,110,158,20,34,gradient(109,0,130,0,"#587a9d","#e1eefd","#7696b5"),5)
        ellipse(p,52,20,136,136,gradient(44,0,190,163,"#e7f3ff","#526f9d","#e3eaff"))
        ellipse(p,57,25,126,126,"#1c3450")
        p.save()
        p.translate(120,88)
        p.rotate(s.fan_angle)
        for _ in range(5):
            p.rotate(72)
            blade=QPainterPath(QPointF(8,7))
            blade.cubicTo(22,19,53,3,52,-18)
            blade.cubicTo(52,-35,31,-37,21,-26)
            blade.cubicTo(12,-16,14,-4,8,7)
            path(p,blade,gradient(7,8,49,-33,*(("#218d86","#48d9bd","#b4f9e9")
                  if s.on[1] else ("#225762","#367787","#65a1aa"))))
        p.restore()
        for i in range(8):
            a=i*math.pi/4
            line(p,[(120,88),(120+62*math.cos(a),88+62*math.sin(a))],QColor(171,224,240,71),1.1)
        p.setBrush(Qt.NoBrush)
        for r in [30,49,63]:
            p.setPen(QPen(QColor(210,235,255,81),1.3))
            p.drawEllipse(QRectF(120-r,88-r,2*r,2*r))
        ellipse(p,101,69,38,38,gradient(100,69,138,102,"#f3f9ff","#7899bc"))
        ellipse(p,113,81,14,14,"#3e8797")
        ellipse(p,116,84,8,8,"#d3ebf1")

    def ac(self,p):
        s=self.state
        if s.on[2]:
            poly(p,[(38,116),(202,116),(226,202),(14,202)],
                 gradient(0,116,0,209,"#545ea9eb","#005ea9eb"))
            for i in range(8):
                for j in range(3):
                    y=120+((s.scene_time*54+28*j+i*4)%78)
                    x=(41+i*22)+(i-3.5)*(y-115)*.051
                    line(p,[(x,y),(x+(i-3.5)*.69,y+11)],QColor(117,199,255,max(5,int(140-(y-120)*1.65))),3.4)
        rect(p,14,44,212,76,gradient(0,44,0,120,"#b1c6e0","#7796b8"),14)
        rect(p,14,41,212,67,gradient(0,42,0,108,"#f6fbff","#cbd9ec"),14)
        rect(p,28,92,184,20,"#2b415c",4)
        line(p,[(31,93),(209,93)],"#f3f7fc",2.8)
        line(p,[(34,102),(205,102)],"#607997",1.8)
        line(p,[(110,68),(127,68)],"#90a8c0",2.6)
        p.setFont(QFont("Segoe UI",15,QFont.DemiBold))
        p.setPen(QColor("#3067aa" if s.on[2] else "#778498"))
        p.drawText(QRectF(155,51,56,34), Qt.AlignCenter, f"{s.temp}°" if s.on[2] else "—")

    def pump(self,p):
        s=self.state
        for sw,col in [(18,"#82a8cf"),(8,"#cde1f5")]:
            pp=QPainterPath(QPointF(45,153))
            pp.lineTo(45,53)
            pp.quadTo(45,29,66,29)
            pp.lineTo(91,29)
            pp.quadTo(106,29,106,47)
            pp.lineTo(106,63)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(col),sw,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawPath(pp)
        rect(p,30,138,30,45,gradient(30,0,60,0,"#526986","#dcedfd","#617b9c"),7)
        ellipse(p,40,146,10,10,"#526d8c")
        rect(p,73,48,112,140,gradient(73,48,185,188,"#173555","#102842"),12)
        clip=QPainterPath()
        clip.addRoundedRect(QRectF(77,53,105,125),9,9)
        p.save()
        p.setClipPath(clip)
        if s.water > 0:
            y=178-125*s.water/100
            phase=s.scene_time*(4.4 if s.on[3] else 2)
            wave=QPainterPath(QPointF(77,y))
            for x in range(77,184,2):
                wave.lineTo(x,y+math.sin((x-77)/10+phase)*2.8)
            wave.lineTo(183,183)
            wave.lineTo(77,183)
            wave.closeSubpath()
            path(p,wave,gradient(0,y,0,181,"#46d9f1","#12abf3","#346bd8"))
            if s.on[3]:
                for i in range(6):
                    yy=180-((s.scene_time*29+14*i)%122)
                    if yy>y+8:
                        ellipse(p,89+(i*19)%75,yy,3+i%2,3+i%2,QColor(226,248,255,135))
        p.restore()
        rect(p,82,59,4,111,QColor(217,248,255,96),2)
        for i in range(6):
            y=77+15*i
            line(p,[(170-i%2*0-8*(i%2==0),y),(177,y)],"#ddf4ff",2.0)
        for y in (43,180):
            rect(p,70,y,119,13,gradient(70,0,189,0,"#5c7192","#dfecfa","#5b6d89"),5)

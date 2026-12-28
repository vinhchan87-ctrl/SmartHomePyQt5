"""Smart Home bằng PyQt5 với thiết bị mô phỏng và thời tiết Open-Meteo."""
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
import sys
import time

from PyQt5.QtCore import Qt, QRectF, QSize, QTimer, QSignalBlocker
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPainterPath, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from forecast import HORIZON_SECONDS, SAMPLE_COUNT, forecast_power
from illustrations import HouseScene, DeviceArt, PowerPlot, WeatherIcon, line
from weather import CITIES, REFRESH_SECONDS, RETRY_SECONDS, WeatherClient, condition

ACCENTS = ("#ffb44f", "#35d4b2", "#7cafff", "#43c9f9")
TITLES = ("Đèn RGB", "Quạt điện", "Điều hòa", "Máy bơm")
SETTINGS = ("Độ sáng", "Tốc độ", "Mức đặt", "Mực nước")
SETTING_RANGES = ((1, 100), (1, 4), (16, 30))
SCHOOL_NAME = "Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh"
STUDENT_NAME = "Trần Dương Công Vinh"
STUDENT_ID = "24119216"


def watts(value):
    return f"{value:.1f}".removesuffix(".0").replace(".", ",") + " W"


@dataclass
class HomeState:
    """Mô hình thiết bị, tách khỏi các điều khiển và phần vẽ."""
    on: list = field(default_factory=lambda: [True, True, True, False])
    brightness: int = 80
    speed: int = 2
    temp: int = 26
    water: float = 100.0
    light_color: str = "#ffb44f"
    reduce_motion: bool = False
    fan_angle: float = 0.0
    scene_time: float = 0.0

    def power(self, i):
        if not self.on[i]:
            return 0
        return (12*self.brightness/100, (12, 25, 40, 56)[self.speed-1],
                662+(26-self.temp)*27, 90)[i]

    def power_readings(self):
        powers = tuple(self.power(i) for i in range(len(self.on)))
        return (sum(powers), *powers)

    def switch(self, i, enabled):
        self.on[i] = bool(enabled) and (i != 3 or self.water < 100)

    def preset(self, mode):
        if mode == "home":
            self.brightness, self.speed, self.temp = 80, 2, 26
            self.on[:] = [True, True, True, False]
        elif mode == "sleep":
            self.brightness, self.speed, self.temp = 20, 1, 28
            self.on[:] = [True, False, True, False]
        elif mode == "off":
            self.on[:] = [False]*4

    def advance(self, dt):
        # Tách mô phỏng khỏi hiệu ứng: giảm chuyển động không làm dừng bơm.
        if self.on[3]:
            self.water = min(100.0, self.water + 12*dt)
            if self.water >= 100:
                self.on[3] = False
        if not self.reduce_motion:
            self.scene_time += dt
            if self.on[1]:
                self.fan_angle = (self.fan_angle + (130+112*self.speed)*dt) % 360


def label(text, size, color="#f5f8ff", weight=QFont.Normal):
    w = QLabel(text)
    f=QFont("Segoe UI")
    f.setPixelSize(size)
    f.setWeight(weight)
    w.setFont(f)
    w.setStyleSheet(f"color:{color}; background:transparent; border:none;")
    return w


BUTTON = """
QPushButton { border:1px solid #4f5b7b; border-radius:15px; padding:0px 15px;
    background:#222c50; color:#f0f4ff; font-size:16px; font-weight:600; }
QPushButton:hover { background:#32416b; }
QPushButton:pressed { background:#19223e; }
QPushButton:focus { border:2px solid #a4f5e5; }
QPushButton[primary="true"] { background:#9cf5e1; border-color:#9cf5e1; color:#102b35; }
QPushButton[primary="true"]:hover { background:#b9ffed; }
QPushButton[primary="true"]:pressed { background:#72d5bd; }
"""


def chart_icon():
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    line(p, [(3, 23), (12, 12), (19, 18), (29, 5)], "#8df9dd", 3.4)
    line(p, [(3, 29), (29, 29)], "#8df9dd", 2.5)
    p.end()
    return QIcon(pixmap)


class ForecastCard(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("forecastCard")
        self.setStyleSheet("""QFrame#forecastCard {
            background:#201f39; border:1px solid #40395e; border-radius:17px;
        }""")
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 12, 18, 12)
        row.setSpacing(18)
        result = QVBoxLayout()
        result.setSpacing(2)
        self.title = label("", 14, PowerPlot.FORECAST_COLOR, QFont.DemiBold)
        self.value = label("", 23, weight=QFont.Bold)
        self.timing = label("", 13, "#d1c9e9")
        result.addWidget(self.title)
        result.addWidget(self.value)
        result.addWidget(self.timing)
        row.addLayout(result, 2)
        divider = QFrame()
        divider.setFixedSize(1, 58)
        divider.setStyleSheet("background:#494365;")
        row.addWidget(divider)
        details = QVBoxLayout()
        details.setSpacing(4)
        self.method = label(f"Hồi quy tuyến tính  ·  {SAMPLE_COUNT} mẫu cách nhau 1 giây",
                            14, "#ebe5ff", QFont.DemiBold)
        self.trend = label("", 13, "#d1c9e9")
        self.warning = label("Có thể sai khi bật, tắt hoặc đổi cài đặt thiết bị.", 13, "#c2bddb")
        details.addWidget(self.method)
        details.addWidget(self.trend)
        details.addWidget(self.warning)
        row.addLayout(details, 3)

    def display(self, forecast, name, maximum):
        self.title.setText(f"Dự báo sau {HORIZON_SECONDS} giây  ·  {name}")
        bounds = f"Giới hạn 0–{watts(maximum)}"
        if not forecast.points:
            self.value.setText("Chưa đủ mẫu")
            self.timing.setText(f"Đã có {forecast.samples}/{SAMPLE_COUNT} mẫu liên tiếp")
            self.trend.setText(bounds)
            return
        target, value = forecast.points[-1]
        start = time.strftime("%H:%M:%S", time.localtime(target - HORIZON_SECONDS))
        end = time.strftime("%H:%M:%S", time.localtime(target))
        self.value.setText(watts(value))
        self.timing.setText(f"{start}   →   {end}  ·  Giờ hệ thống")
        rate = f"{forecast.slope:+.2f}".replace(".", ",")
        self.trend.setText(f"Xu hướng {rate} W/s  ·  {bounds}")


class PowerWindow(QDialog):
    """Biểu đồ dùng chung lịch sử của cả bốn thiết bị và tổng công suất."""
    names = ("Tổng công suất", *TITLES)
    colors = ("#8df9dd", *ACCENTS)
    # Công suất cực đại tính bằng chính mô hình thiết bị ở mức tải cao nhất.
    limits = HomeState(on=[True]*4, brightness=SETTING_RANGES[0][1],
                       speed=SETTING_RANGES[1][1], temp=SETTING_RANGES[2][0],
                       water=0).power_readings()

    def __init__(self, parent):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Smart Home | Biểu đồ công suất")
        self.setWindowIcon(chart_icon())
        self.setObjectName("powerWindow")
        self.setStyleSheet("QDialog#powerWindow {background:#0f1524;}")
        self.resize(840, 610)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(label("Công suất theo thời gian", 24, weight=QFont.Bold))
        header.addStretch()
        header.addWidget(label("●  Cập nhật mỗi giây", 13, self.colors[0], QFont.DemiBold))
        layout.addLayout(header)
        self.note = label("Số liệu mô phỏng chỉ để minh họa, không phải số đo thực hay dự báo thực.",
                          14, "#b4c5e0")
        layout.addWidget(self.note)

        self.history = deque(maxlen=PowerPlot.SECONDS + 1)
        self.plot = PowerPlot(self.history)
        self.series = QButtonGroup(self)
        self.readouts = []
        row = QHBoxLayout()
        row.setSpacing(9)
        for i, (name, color) in enumerate(zip(self.names, self.colors)):
            button = QPushButton()
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(f"Xem biểu đồ · {name}")
            button.setStyleSheet(f"""
                QPushButton {{ background:#192337; border:1px solid #313d57; border-radius:15px; }}
                QPushButton:hover {{ background:#24334d; }}
                QPushButton:focus {{ border:1px solid #b4c5e0; }}
                QPushButton:checked {{ background:#23344b; border:2px solid {color}; }}
            """)
            column = QVBoxLayout(button)
            column.setContentsMargins(9, 10, 9, 10)
            column.setSpacing(3)
            column.addWidget(label(name, 13, "#c1d0e8", QFont.Medium), 0, Qt.AlignCenter)
            value = label("", 21, color, QFont.Bold)
            column.addWidget(value, 0, Qt.AlignCenter)
            self.readouts.append(value)
            button.setMinimumSize(112, 74)
            self.series.addButton(button, i)
            row.addWidget(button, 1)
        layout.addLayout(row)
        layout.addWidget(self.plot, 1)
        self.forecast_card = ForecastCard()
        layout.addWidget(self.forecast_card)
        self.series.button(0).setChecked(True)
        self.series.idClicked.connect(self.select_series)
        self.select_series(0)

    def select_series(self, index):
        self.plot.set_series(index, self.names[index], self.colors[index])
        self.update_forecast()

    def update_forecast(self):
        index = self.plot.index
        forecast = forecast_power(self.history, index, self.limits[index])
        self.forecast_card.display(forecast, self.names[index], self.limits[index])
        self.plot.set_forecast(forecast.points)

    def record(self, readings, now=None):
        # Một điểm mỗi giây theo đồng hồ hệ thống. Thao tác trong cùng
        # giây thay thế điểm cuối để số hiện tại luôn khớp màn hình chính.
        if now is None:
            now = int(time.time())
        if self.history:
            last, previous = self.history[-1]
            if now == last and readings == previous:
                return
            if now < last:
                self.history.clear()
            elif now == last:
                self.history.pop()
        while self.history and self.history[0][0] < now - PowerPlot.SECONDS:
            self.history.popleft()
        self.history.append((now, readings))
        for i, value in enumerate(readings):
            text = watts(value)
            if self.readouts[i].text() != text:
                self.readouts[i].setText(text)
                self.series.button(i).setAccessibleName(f"{self.names[i]} · {text}")
        self.update_forecast()


class Switch(QPushButton):
    def __init__(self, title, color):
        super().__init__()
        self._color=color
        self.setAccessibleName(f"Bật hoặc tắt {title}")
        self.setToolTip(self.accessibleName())
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(56,32)

    def paintEvent(self, _ev):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r=QRectF(1,2,54,28)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self._color if self.isChecked() else "#3c485d"))
        p.drawRoundedRect(r,14,14)
        p.setBrush(QColor("#142138" if self.isChecked() else "#f7f9ff"))
        p.drawEllipse(QRectF(29 if self.isChecked() else 5,5,22,22))
        if self.hasFocus():
            p.setPen(QPen(QColor("#f6fbff"),1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(.6,1.6,54.8,28.8),14,14)
        p.end()


class HomeMark(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(34,34)

    def paintEvent(self,_ev):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#7ef6d8"),3.2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        a=QPainterPath()
        a.moveTo(4,16); a.lineTo(17,4); a.lineTo(30,16)
        a.lineTo(30,29); a.quadTo(30,31,28,31)
        a.lineTo(6,31); a.quadTo(4,31,4,29); a.closeSubpath()
        p.drawPath(a)
        a=QPainterPath()
        a.moveTo(12,21); a.quadTo(17,28,22,21)
        p.drawPath(a)
        p.end()


class StudentBanner(QFrame):
    """Logo trường và thông tin sinh viên, không ảnh hưởng điều khiển."""
    def __init__(self):
        super().__init__()
        self.setObjectName("studentBanner")
        self.setStyleSheet("""QFrame#studentBanner {
            background:#172037; border:1px solid #2d3a53; border-radius:17px;
        }""")
        self.setMinimumHeight(65)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row=QHBoxLayout(self)
        row.setContentsMargins(11,7,16,7)
        row.setSpacing(12)

        self.logo=QLabel()
        self.logo.setObjectName("schoolLogo")
        self.logo.setAccessibleName("Logo HCMUTE")
        self.logo.setAlignment(Qt.AlignCenter)
        self.logo.setFixedSize(51,49)
        self.logo.setStyleSheet("background:#f7f9fd; border:none; border-radius:10px;")
        pixmap=QPixmap(str(Path(__file__).resolve().with_name("logo_hcmute.png")))
        if pixmap.isNull():
            self.logo.setText("HCMUTE")
            self.logo.setStyleSheet(self.logo.styleSheet()+"color:#2a307e; font-size:9px; font-weight:700;")
        else:
            self.logo.setPixmap(pixmap.scaled(39,41,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        row.addWidget(self.logo)

        school=QVBoxLayout()
        school.setSpacing(2)
        school.addWidget(label("HCMUTE",11,"#92f0de",QFont.Bold))
        self.school_name=label(SCHOOL_NAME,15,"#eff4ff",QFont.DemiBold)
        self.school_name.setObjectName("schoolName")
        school.addWidget(self.school_name)
        row.addLayout(school,1)

        divider=QFrame()
        divider.setFixedSize(1,34)
        divider.setStyleSheet("background:#34445e; border:none;")
        row.addWidget(divider)

        student=QVBoxLayout()
        student.setSpacing(2)
        self.student_name=label(STUDENT_NAME,16,"#f5f8ff",QFont.Bold)
        self.student_name.setObjectName("studentName")
        self.student_id=label(f"MSSV: {STUDENT_ID}",12,"#aac3e1",QFont.Medium)
        self.student_id.setObjectName("studentId")
        student.addWidget(self.student_name)
        student.addWidget(self.student_id)
        row.addLayout(student)


class CityPicker(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        # Kiểu nền tối của Qt có thể ẩn mũi tên mặc định trên Windows.
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x, y = self.width() - 15, self.height() / 2
        line(p, [(x - 4, y - 2), (x, y + 2), (x + 4, y - 2)], "#a4e7ff", 1.8)
        p.end()


class WeatherCard(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("weatherCard")
        self.setAccessibleName("Thời tiết từ Open-Meteo")
        self.setFixedSize(332, 94)
        self.setStyleSheet("""QFrame#weatherCard {
            background:rgba(20, 29, 66, 238); border:1px solid #53618c; border-radius:16px;
        }
        QComboBox, QPushButton {
            font:600 13px "Segoe UI"; color:#edfbff; background:#273661;
            border:1px solid #50608b; border-radius:9px; padding:2px 9px;
        }
        QComboBox:hover, QPushButton:hover {background:#364a77;}
        QComboBox:focus, QPushButton:focus {border-color:#8df9dd;}
        QComboBox::drop-down {border:none; width:21px;}
        QComboBox QAbstractItemView {
            color:#f5f8ff; background:#192440; selection-background-color:#365487;
            selection-color:white; outline:none;
        }
        QPushButton:disabled {color:#99aac9;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        top = QHBoxLayout()
        self.city = CityPicker()
        self.city.setAccessibleName("Chọn thành phố xem thời tiết")
        self.city.setToolTip("Đổi địa điểm thời tiết")
        self.city.addItems(list(CITIES))
        self.city.setFixedSize(110, 26)
        self.city.setCursor(Qt.PointingHandCursor)
        top.addWidget(self.city)
        source = label('<a style="color:#a4e7ff" href="https://open-meteo.com/">Open-Meteo</a>', 13)
        source.setOpenExternalLinks(True)
        source.setToolTip("Ước tính từ mô hình thời tiết của Open-Meteo")
        top.addWidget(source, 1, Qt.AlignCenter)
        self.reload = QPushButton("Làm mới")
        self.reload.setFixedSize(82, 26)
        self.reload.setAccessibleName("Tải lại thời tiết")
        self.reload.setCursor(Qt.PointingHandCursor)
        top.addWidget(self.reload)
        layout.addLayout(top)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.icon = WeatherIcon()
        row.addWidget(self.icon)
        info = QVBoxLayout()
        info.setSpacing(0)
        self.reading = label("", 14, "#f5f8ff", QFont.DemiBold)
        self.note = label("", 12, "#c1d3f5")
        info.addWidget(self.reading)
        info.addWidget(self.note)
        row.addLayout(info, 1)
        layout.addLayout(row)
        self.client = WeatherClient(self)
        self.client.loading.connect(self.show_loading)
        self.client.received.connect(self.show_weather)
        self.client.failed.connect(self.show_error)
        self.city.currentTextChanged.connect(self.client.fetch)
        self.reload.clicked.connect(self.refresh)
        self.icon.hide()
        self.reading.setText("Chưa tải thời tiết")

    def refresh(self):
        self.client.fetch(self.city.currentText())

    def show_loading(self):
        self.reload.setEnabled(False)
        self.icon.hide()
        self.reading.setText("Đang tải thời tiết…")
        self.note.setText(f"Tự cập nhật mỗi {REFRESH_SECONDS // 60} phút")

    def show_error(self, message):
        self.reload.setEnabled(True)
        self.icon.hide()
        self.reading.setText(f'<span style="color:#ffd192">{message}</span>')
        self.note.setText(f"Bấm Làm mới hoặc chờ tự thử lại sau {RETRY_SECONDS // 60} phút.")

    def show_weather(self, weather):
        self.reload.setEnabled(True)
        name, icon = condition(weather.code)
        self.icon.set_condition(icon, weather.is_day)
        self.icon.show()
        temp = f"{weather.temperature:.1f}".replace(".", ",")
        self.reading.setText(f"{temp} °C · {name} · Độ ẩm {weather.humidity}%")
        self.note.setText(f"Dữ liệu lúc {weather.time_label()}")


class Hero(QWidget):
    def __init__(self,state):
        super().__init__()
        self.setMinimumHeight(235)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        self.scene=HouseScene(state)
        self.scene.setParent(self)
        self.scene.lower()
        ui=QVBoxLayout(self)
        ui.setContentsMargins(29,19,20,19)
        ui.setSpacing(6)
        ui.addStretch()
        eyebrow=label("●  T Ổ N G   Q U A N",13,"#8df9dd",QFont.Bold)
        ui.addWidget(eyebrow)
        ui.addSpacing(7)
        ui.addWidget(label("Nhà của tôi",45,"#fafbff",QFont.Bold))
        self.summary=label("",17,"#dbe5fb",QFont.Medium)
        self.summary.setObjectName("summary")
        ui.addWidget(self.summary)
        ui.addSpacing(16)
        buttons=QHBoxLayout()
        buttons.setSpacing(8)
        self.actions={}
        for mode,title,primary in [("home","⌂  Về nhà",True),("sleep","☾  Đi ngủ",False),
                                    ("off","⏻  Tắt hết",False)]:
            b=QPushButton(title)
            b.setObjectName(mode)
            b.setProperty("primary",primary)
            b.setStyleSheet(BUTTON)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(43)
            buttons.addWidget(b)
            self.actions[mode]=b
        buttons.addStretch()
        ui.addLayout(buttons)
        ui.addStretch(2)
        self.weather = WeatherCard(self)

    def resizeEvent(self,event):
        self.scene.setGeometry(self.rect())
        self.weather.move(max(282, int(self.width() * .58) - self.weather.width()), 14)
        super().resizeEvent(event)


class DeviceCard(QFrame):
    def __init__(self,i,state):
        super().__init__()
        self.i=i
        self.s=state
        self.accent=ACCENTS[i]
        self.setObjectName(f"device{i}")
        self.setMinimumWidth(169)
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        v=QVBoxLayout(self)
        v.setContentsMargins(15,13,15,13)
        v.setSpacing(5)

        row=QHBoxLayout()
        self.title = label(TITLES[i], 19, weight=QFont.Bold)
        row.addWidget(self.title, 1)
        self.switch=Switch(TITLES[i],self.accent)
        self.switch.setObjectName(f"switch{i}")
        row.addWidget(self.switch)
        v.addLayout(row)
        self.status=label("",14,"#b4c5e0")
        self.status.setTextFormat(Qt.RichText)
        v.addWidget(self.status)

        visual=QWidget()
        art_layout=QVBoxLayout(visual)
        art_layout.setContentsMargins(0,0,0,0)
        self.art=DeviceArt(i,state)
        art_layout.addWidget(self.art,1)
        self.color_button=None
        if i==0:
            self.color_button=QPushButton("◉",visual)
            self.color_button.setObjectName("rgbColor")
            self.color_button.setAccessibleName("Chọn màu đèn RGB")
            self.color_button.setToolTip("Chọn màu đèn RGB")
            self.color_button.setCursor(Qt.PointingHandCursor)
            self.color_button.setFixedSize(27,27)
            self.color_button.setStyleSheet("""QPushButton{
                border:2px solid #363e56; border-radius:13px; color:#152039;
                font-size:15px; background:qconicalgradient(cx:.5,cy:.5,angle:0,
                    stop:0 #6cf6ca,stop:.24 #7eacff,stop:.48 #e28cf9,
                    stop:.68 #ff8f8d,stop:.85 #ffe084,stop:1 #6cf6ca);}
                QPushButton:focus{border-color:white;}""")
            # Gắn nút màu vào góc trên bên phải của vùng minh họa.
            overlay=QHBoxLayout()
            overlay.addStretch()
            overlay.addWidget(self.color_button)
            art_layout.addLayout(overlay)
            art_layout.setDirection(QVBoxLayout.BottomToTop)
            art_layout.setSpacing(-12)
        v.addWidget(visual,1)

        row=QHBoxLayout()
        row.addWidget(label(SETTINGS[i],14,"#b4c5e0"),1)
        self.readout=label("",18,weight=QFont.DemiBold)
        self.readout.setObjectName(f"readout{i}")
        row.addWidget(self.readout)
        v.addLayout(row)

        self.set_frame(False)
        self.slider=None
        self.drain=None
        if i<3:
            self.slider=QSlider(Qt.Horizontal)
            self.slider.setObjectName(f"slider{i}")
            self.slider.setAccessibleName(f"{SETTINGS[i]} {TITLES[i]}")
            lo,hi=SETTING_RANGES[i]
            self.slider.setRange(lo,hi)
            self.slider.setFixedHeight(28)
            self.slider.setStyleSheet(f"""
                QSlider::groove:horizontal {{ background:#3d4b64; height:6px; border-radius:3px; }}
                QSlider::sub-page:horizontal {{ background:{self.accent}; border-radius:3px; }}
                QSlider::handle:horizontal {{ background:{self.accent}; border:2px solid #172038;
                    border-radius:9px; width:16px; margin:-7px 0; }}
                QSlider::handle:horizontal:focus {{ border:2px solid white; }}
            """)
            v.addWidget(self.slider)
        else:
            self.drain=QPushButton("Xả 20%")
            self.drain.setObjectName("drain")
            self.drain.setCursor(Qt.PointingHandCursor)
            self.drain.setFixedHeight(28)
            self.drain.setStyleSheet(BUTTON + """
                 QPushButton {background:#101725; border-color:#2d374c;
                              border-radius:10px; font-size:13px;}
                 QPushButton:disabled{color:#73849f;}
            """)
            v.addWidget(self.drain)

    def resizeEvent(self, event):
        # Chừa đủ chỗ cho công tắc khi thu nhỏ cửa sổ.
        size = 15 if self.width() < 184 else 19
        font = self.title.font()
        if font.pixelSize() != size:
            font.setPixelSize(size)
            self.title.setFont(font)
        super().resizeEvent(event)

    def set_frame(self, powered):
        tint=(("#38332d","#192235"),("#1c3942","#192235"),
              ("#293a5b","#192235"),("#1a3650","#192235"))[self.i] if powered else ("#1a2438","#182031")
        self.setStyleSheet(f"""QFrame#{self.objectName()} {{
            border:1px solid #313b51; border-radius:22px;
            background:qradialgradient(cx:.49,cy:.51,radius:.76,
            stop:0 {tint[0]},stop:1 {tint[1]});}}""")

    def sync(self):
        s,i=self.s,self.i
        on=s.on[i]
        if self.switch.isChecked()!=on:
            with QSignalBlocker(self.switch):
                self.switch.setChecked(on)
            self.set_frame(on)
        if i==3:
            status="Đang bơm" if on else ("Đã đầy" if s.water>=100 else "Tắt")
            self.drain.setEnabled(s.water>0)
            self.switch.setToolTip("Bồn đã đầy. Bấm Xả 20% để thử bơm." if s.water>=100
                                   else "Bật hoặc tắt máy bơm")
        else:
            status="Bật" if on else "Tắt"
            val=(s.brightness,s.speed,s.temp)[i]
            if self.slider.value()!=val:
                with QSignalBlocker(self.slider):
                    self.slider.setValue(val)
        dot=self.accent if on else "#52617a"
        rich=f'<span style="color:{dot}">●</span>&nbsp; {status} · {watts(s.power(i))}'
        if self.status.text()!=rich:
            self.status.setText(rich)
        value=(f"{s.brightness}%",f"Mức {s.speed}",f"{s.temp}°C",f"{int(s.water)}%")[i]
        if self.readout.text()!=value:
            self.readout.setText(value)


class SmartHome(QScrollArea):
    def __init__(self,start_timer=True):
        super().__init__()
        self.s=HomeState()
        self.setWindowTitle("Smart Home | Nhà của tôi")
        self.setMinimumSize(762,504)
        self.resize(1190,800)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("""
          QScrollArea {background:#0f1524;}
          QScrollBar:vertical {width:9px; background:#0f1524; margin:2px;}
          QScrollBar::handle:vertical {background:#4b5a74; border-radius:3px; min-height:28px;}
          QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
        """)
        root=QWidget()
        root.setObjectName("root")
        root.setStyleSheet("QWidget#root{background:#0f1524;}")
        self.setWidget(root)
        layout=QVBoxLayout(root)
        layout.setContentsMargins(25,14,25,18)
        layout.setSpacing(14)

        header=QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(HomeMark())
        header.addWidget(label("Smart Home",25,weight=QFont.Bold))
        pill=label("Thiết bị mô phỏng",13,"#b0c7e2")
        pill.setStyleSheet("color:#b0c7e2; background:#192236; border:1px solid #313b52;"
                           "border-radius:12px; padding:4px 9px;")
        header.addWidget(pill)
        header.addStretch()
        self.power_window = PowerWindow(self)
        self.chart_button = QPushButton(chart_icon(), " Biểu đồ công suất")
        self.chart_button.setObjectName("powerChart")
        self.chart_button.setIconSize(QSize(18, 18))
        self.chart_button.setCursor(Qt.PointingHandCursor)
        self.chart_button.setFixedHeight(33)
        self.chart_button.setStyleSheet(BUTTON + "QPushButton{font-size:14px;color:#a4f5e5;padding:0px 12px;}")
        self.chart_button.clicked.connect(self.show_power_chart)
        header.addWidget(self.chart_button)
        self.motion=QPushButton("Ⅱ  Giảm chuyển động")
        self.motion.setCheckable(True)
        self.motion.setCursor(Qt.PointingHandCursor)
        self.motion.setFixedHeight(33)
        self.motion.setStyleSheet(BUTTON+"QPushButton{background:#152034;color:#bbcce5;"
                                   "font-size:14px;border-color:#313d57;padding:0px 12px;}")
        self.motion.clicked.connect(self.set_motion)
        header.addWidget(self.motion)
        layout.addLayout(header)
        self.student_banner=StudentBanner()
        layout.addWidget(self.student_banner)

        self.hero=Hero(self.s)
        for mode,button in self.hero.actions.items():
            button.clicked.connect(lambda _,m=mode:self.apply_preset(m))
        layout.addWidget(self.hero, 4)
        row=QHBoxLayout()
        row.setSpacing(11)
        self.cards=[DeviceCard(i,self.s) for i in range(4)]
        for i,c in enumerate(self.cards):
            c.switch.clicked.connect(lambda checked,n=i:self.switch(n,checked))
            if c.slider is not None:
                c.slider.valueChanged.connect(lambda v,n=i:self.setting(n,v))
            row.addWidget(c,1)
        self.cards[0].color_button.clicked.connect(self.pick_color)
        self.cards[3].drain.clicked.connect(self.drain)
        layout.addLayout(row,5)
        self.hint=label("Điều khiển cục bộ  ·  Công suất minh họa, không đo thực  ·  Không kết nối thiết bị thật",
                        12,"#8798b6")
        layout.addWidget(self.hint)
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.last=time.monotonic()
        self.refresh()
        if start_timer:
            self.timer.start()
            self.hero.weather.refresh()

    def show_power_chart(self):
        self.refresh_power()
        if self.power_window.isMinimized():
            self.power_window.showNormal()
        else:
            self.power_window.show()
        self.power_window.raise_()
        self.power_window.activateWindow()

    def closeEvent(self, event):
        self.hero.weather.client.stop()
        self.power_window.close()
        super().closeEvent(event)

    def set_motion(self,checked):
        self.s.reduce_motion=checked
        self.motion.setText("▷  Bật chuyển động" if checked else "Ⅱ  Giảm chuyển động")
        self.timer.setInterval(150 if checked else 33)
        self.refresh()

    def apply_preset(self,mode):
        self.s.preset(mode)
        self.refresh()

    def switch(self,i,checked):
        self.s.switch(i,checked)
        self.cards[i].set_frame(self.s.on[i])
        self.refresh()

    def setting(self,i,value):
        setattr(self.s, ("brightness","speed","temp")[i],value)
        self.refresh()

    def pick_color(self):
        selected=QColorDialog.getColor(QColor(self.s.light_color),self,"Chọn màu đèn RGB",
                                       QColorDialog.DontUseNativeDialog)
        if selected.isValid():
            self.s.light_color=selected.name()
            self.refresh()

    def drain(self):
        self.s.water=max(0.0,self.s.water-20)
        self.refresh()

    def tick(self):
        current=time.monotonic()
        dt=min(.25, current-self.last)
        self.last=current
        if not self.s.reduce_motion or self.s.on[3]:
            self.step(dt)
        else:
            self.refresh_power()

    def step(self,dt):
        self.s.advance(dt)
        self.refresh()

    def refresh_power(self):
        now = int(time.time())
        readings = self.s.power_readings()
        self.power_window.record(readings, now)
        text=f"{sum(self.s.on)}/4 thiết bị đang bật   ·   {watts(readings[0])}"
        if self.hero.summary.text()!=text:
            self.hero.summary.setText(text)

    def refresh(self):
        self.refresh_power()
        self.hero.scene.update()
        for card in self.cards:
            card.sync()
            card.art.update()


def main():
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    home=SmartHome()
    screen=app.primaryScreen().availableGeometry()
    home.resize(min(1280,screen.width()-35),min(850,screen.height()-45))
    home.show()
    return app.exec_()


if __name__=="__main__":
    raise SystemExit(main())

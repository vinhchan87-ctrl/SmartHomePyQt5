"""Thời tiết Open-Meteo cho các thành phố do người dùng chọn."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import time
from urllib.parse import urlencode

from PyQt5.QtCore import QObject, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


# Tọa độ đại diện cho từng thành phố, không đọc vị trí của máy.
CITIES = {
    "TP.HCM": (10.7769, 106.7009),
    "Hà Nội": (21.0285, 105.8542),
    "Đà Nẵng": (16.0544, 108.2022),
    "Hải Phòng": (20.8449, 106.6881),
    "Huế": (16.4637, 107.5909),
    "Nha Trang": (12.2388, 109.1967),
    "Đà Lạt": (11.9404, 108.4583),
    "Biên Hòa": (10.9574, 106.8427),
    "Vũng Tàu": (10.3460, 107.0843),
    "Cần Thơ": (10.0452, 105.7469),
}
VIETNAM = timezone(timedelta(hours=7))
MAX_AGE = 30 * 60
REFRESH_SECONDS = 15 * 60
RETRY_SECONDS = 5 * 60
TIMEOUT_MS = 10_000


def weather_url(city):
    lat, lon = CITIES[city]
    query = urlencode({
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,weather_code,is_day",
        "timeformat": "unixtime", "timezone": "Asia/Ho_Chi_Minh",
    }, safe=",")
    return QUrl("https://api.open-meteo.com/v1/forecast?" + query)


def condition(code):
    """Nhóm các mã thời tiết WMO theo tài liệu Open-Meteo."""
    if code in (0, 1):
        return ("Trời quang" if code == 0 else "Ít mây"), "clear"
    if code == 2:
        return "Mây rải rác", "partly"
    if code == 3:
        return "Nhiều mây", "cloudy"
    if code in (45, 48):
        return "Sương mù", "cloudy"
    if code in (51, 53, 55, 56, 57):
        return "Mưa phùn", "rain"
    if code in (61, 63, 65, 66, 67):
        return {61: "Mưa nhẹ", 63: "Mưa", 65: "Mưa to"}.get(code, "Mưa băng"), "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "Tuyết rơi", "cloudy"
    if code in (80, 81, 82):
        return "Mưa rào", "rain"
    if code in (95, 96, 97, 99):
        return "Dông", "storm"
    return f"Mã WMO {code}", "cloudy"


@dataclass(frozen=True)
class Weather:
    timestamp: int
    temperature: float
    humidity: int
    code: int
    is_day: bool

    def time_label(self):
        return datetime.fromtimestamp(self.timestamp, VIETNAM).strftime("%H:%M · %d/%m/%Y (UTC+7)")


def parse_weather(payload):
    data = json.loads(payload)
    current = data["current"]
    units = data["current_units"]
    timestamp = current["time"]
    temp = current["temperature_2m"]
    humidity = current["relative_humidity_2m"]
    code = current["weather_code"]
    day = current["is_day"]
    if (units["time"] != "unixtime" or units["temperature_2m"] != "°C"
            or units["relative_humidity_2m"] != "%"
            or type(timestamp) is not int or not 0 < timestamp < 10**10
            or type(temp) not in (int, float)
            or not -100 <= temp <= 70 or type(humidity) is not int or not 0 <= humidity <= 100
            or type(code) is not int or not 0 <= code <= 99
            or type(day) is not int or day not in (0, 1)):
        raise ValueError("Dữ liệu thời tiết không hợp lệ")
    return Weather(timestamp, temp, humidity, code, bool(day))


class WeatherClient(QObject):
    """Chỉ yêu cầu đang hoạt động được phép cập nhật giao diện."""
    loading = pyqtSignal()
    received = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.reply = None
        self.deadline = QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self._timeout)
        self.schedule = QTimer(self)
        self.schedule.setInterval(30_000)
        self.schedule.timeout.connect(self._check_refresh)
        QGuiApplication.instance().applicationStateChanged.connect(self._check_refresh)

    def stop(self):
        self.schedule.stop()
        self.deadline.stop()
        if self.reply is not None:
            # abort() có thể phát finished ngay trong lời gọi này.
            old, self.reply = self.reply, None
            old.abort()

    def fetch(self, city):
        self.stop()
        self.city = city
        self.loading.emit()
        request = QNetworkRequest(weather_url(city))
        request.setAttribute(QNetworkRequest.CacheLoadControlAttribute, QNetworkRequest.AlwaysNetwork)
        self.reply = self.network.get(request)
        self.reply.finished.connect(self._finished)
        self.deadline.start(TIMEOUT_MS)

    def _timeout(self):
        if self.reply is not None:
            self.stop()
            self._error("Hết thời gian chờ")

    def _error(self, message):
        self._schedule(RETRY_SECONDS)
        self.failed.emit(message)

    def _schedule(self, seconds):
        self.last_check = time.time()
        self.next_fetch = self.last_check + seconds
        self.schedule.start()

    def _check_refresh(self):
        # Kiểm tra giờ sau khi máy ngủ hoặc đồng hồ thay đổi, không gọi API mỗi lần.
        if not self.schedule.isActive():
            return
        now = time.time()
        if now < self.last_check or now >= self.next_fetch:
            self.fetch(self.city)
        self.last_check = now

    def _finished(self):
        reply = self.sender()
        reply.deleteLater()
        if reply is not self.reply:
            return
        self.deadline.stop()
        self.reply = None
        status = reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
        if status is not None and status != 200:
            self._error(f"Lỗi máy chủ (HTTP {status})")
            return
        if reply.error() != QNetworkReply.NoError or status is None:
            self._error("Không kết nối được Open-Meteo")
            return
        try:
            weather = parse_weather(bytes(reply.readAll()))
        except (ValueError, KeyError, TypeError, RecursionError):
            self._error("Dữ liệu không hợp lệ")
            return
        age = time.time() - weather.timestamp
        if age >= MAX_AGE:
            self._error("Dữ liệu thời tiết đã cũ")
        elif age < -120:
            self._error("Thời điểm dữ liệu không hợp lệ")
        else:
            self._schedule(min(REFRESH_SECONDS, MAX_AGE - age))
            self.received.emit(weather)

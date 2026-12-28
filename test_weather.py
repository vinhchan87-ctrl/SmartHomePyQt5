"""Kiểm thử thời tiết qua tín hiệu Qt, không gửi yêu cầu ra Internet."""
from datetime import datetime, timezone
import json
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QObject, QUrlQuery, pyqtSignal
from PyQt5.QtNetwork import QNetworkReply
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from SmartHome import SmartHome
from weather import CITIES, MAX_AGE, REFRESH_SECONDS, RETRY_SECONDS, TIMEOUT_MS


STAMP = int(datetime(2026, 12, 28, 17, 15, tzinfo=timezone.utc).timestamp())


def response(**fields):
    current = dict(time=STAMP, temperature_2m=28.5, relative_humidity_2m=72,
                   weather_code=2, is_day=0)
    current.update(fields)
    units = dict(time="unixtime", temperature_2m="°C", relative_humidity_2m="%")
    return json.dumps(dict(current=current, current_units=units)).encode()


class FakeReply(QObject):
    finished = pyqtSignal()

    def __init__(self, request):
        super().__init__()
        self.url = request.url()
        self.aborted = False

    def abort(self):
        # Cho phép kiểm thử cả phản hồi về muộn sau khi hủy.
        self.aborted = True

    def finish(self, body=b"", status=200, error=QNetworkReply.NoError):
        self.body, self.status, self.error_code = body, status, error
        self.finished.emit()

    def attribute(self, _attribute):
        return self.status

    def error(self):
        return self.error_code

    def readAll(self):
        return self.body


class WeatherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        clock = patch("weather.time.time", return_value=STAMP + 120)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        with patch("weather.QNetworkAccessManager") as manager:
            self.get = manager.return_value.get
            self.get.side_effect = FakeReply
            self.home = SmartHome()
        self.home.show()
        self.app.processEvents()
        self.card = self.home.hero.weather
        self.client = self.card.client

    def tearDown(self):
        self.home.close()
        self.home.deleteLater()
        self.app.processEvents()

    def test_initial_request_and_api_time_vietnam(self):
        self.assertEqual(self.card.city.currentText(), "TP.HCM")
        self.assertIn("Đang tải", self.card.reading.text())
        self.assertFalse(self.card.reload.isEnabled())
        self.assertEqual(self.client.deadline.interval(), TIMEOUT_MS)
        url = self.client.reply.url
        self.assertEqual((url.scheme(), url.host()), ("https", "api.open-meteo.com"))
        query = QUrlQuery(url)
        self.assertEqual(float(query.queryItemValue("latitude")), CITIES["TP.HCM"][0])
        self.assertFalse(query.hasQueryItem("apikey"))
        self.assertEqual(query.queryItemValue("timeformat"), "unixtime")
        self.client.reply.finish(response())
        self.assertIn("28,5 °C", self.card.reading.text())
        self.assertIn("72%", self.card.reading.text())
        self.assertIn("Mây rải rác", self.card.reading.text())
        self.assertIn("00:15 · 29/12/2026 (UTC+7)", self.card.note.text())
        self.assertTrue(self.card.icon.isVisible())
        self.assertTrue(self.card.reload.isEnabled())
        self.assertFalse(self.client.deadline.isActive())
        self.assertEqual(self.get.call_count, 1)

    def test_change_city_cancels_and_ignores_late_reply(self):
        first = self.client.reply
        self.card.city.setCurrentText("Hà Nội")
        second = self.client.reply
        self.assertTrue(first.aborted)
        query = QUrlQuery(second.url)
        self.assertEqual(float(query.queryItemValue("longitude")), CITIES["Hà Nội"][1])
        second.finish(response(temperature_2m=15, weather_code=61))
        first.finish(response(temperature_2m=32))
        self.assertIn("15,0 °C", self.card.reading.text())
        self.assertIn("Mưa nhẹ", self.card.reading.text())
        self.card.city.setCurrentText("Đà Nẵng")
        self.assertIn("Đang tải", self.card.reading.text())
        self.assertNotIn("°C", self.card.reading.text())
        self.assertNotIn("00:15", self.card.note.text())
        self.assertFalse(self.card.icon.isVisible())

    def test_failure_after_success_clears_reading_and_retries(self):
        self.client.reply.finish(response())
        self.now.return_value += REFRESH_SECONDS - 1
        self.client.schedule.timeout.emit()
        self.assertEqual(self.get.call_count, 1)
        self.now.return_value += 1
        self.client.schedule.timeout.emit()
        self.assertEqual(self.get.call_count, 2)
        self.client.reply.finish(status=None, error=QNetworkReply.HostNotFoundError)
        self.assertIn("Không kết nối", self.card.reading.text())
        self.assertNotIn("00:15", self.card.note.text())
        self.assertNotIn("°C", self.card.reading.text())
        self.assertFalse(self.card.icon.isVisible())
        self.assertTrue(self.card.reload.isEnabled())
        self.now.return_value += RETRY_SECONDS
        self.client.schedule.timeout.emit()
        self.client.reply.finish(response(time=int(self.now.return_value), weather_code=95))
        self.assertIn("Dông", self.card.reading.text())

    def test_expiration_and_clock_rollback_request_new_data(self):
        self.now.return_value = STAMP + MAX_AGE - 60
        self.client.reply.finish(response())
        self.assertIn("28,5 °C", self.card.reading.text())
        self.now.return_value += 60
        self.client.schedule.timeout.emit()
        self.assertEqual(self.get.call_count, 2)
        self.assertNotIn("°C", self.card.reading.text())
        self.client.reply.finish(response(time=int(self.now.return_value)))
        self.now.return_value -= 3600
        self.client.schedule.timeout.emit()
        self.assertEqual(self.get.call_count, 3)
        self.assertIn("Đang tải", self.card.reading.text())

    def test_bad_data_http_and_old_timestamp_never_show_values(self):
        for body, status, message in (
            (b"no json", 200, "không hợp lệ"),
            (b'{"current":{}}', 200, "không hợp lệ"),
            (response(temperature_2m=None), 200, "không hợp lệ"),
            (response(relative_humidity_2m=101), 200, "không hợp lệ"),
            (response(time=STAMP + 3600), 200, "không hợp lệ"),
            (response(time=STAMP - MAX_AGE), 200, "đã cũ"),
            (response(), 429, "HTTP 429"),
        ):
            with self.subTest(status=status, body=body):
                self.client.reply.finish(body, status)
                self.assertIn(message, self.card.reading.text())
                self.assertNotIn("°C", self.card.reading.text())
                self.assertFalse(self.card.icon.isVisible())
                self.card.reload.click()

    def test_timeout_does_not_block_controls_or_forecast(self):
        pending = self.client.reply
        self.home.motion.click()
        self.home.hero.actions["off"].click()
        self.home.chart_button.click()
        for _ in range(12):
            self.now.return_value += 1
            self.home.timer.timeout.emit()
        self.assertEqual(self.home.power_window.forecast_card.value.text(), "0 W")
        self.client.deadline.start(5)
        QTest.qWait(60)
        self.assertTrue(pending.aborted)
        self.assertIn("Hết thời gian", self.card.reading.text())
        pending.finish(response())
        self.assertNotIn("°C", self.card.reading.text())
        self.card.reload.click()
        self.client.reply.finish(response())
        self.assertIn("28,5 °C", self.card.reading.text())
        self.assertEqual(self.home.s.power_readings(), (0, 0, 0, 0, 0))

    def test_close_cancels_inflight_request(self):
        pending = self.client.reply
        self.home.close()
        self.assertTrue(pending.aborted)
        pending.finish(response())
        self.assertFalse(self.client.schedule.isActive())
        self.assertFalse(self.client.deadline.isActive())
        self.assertNotIn("°C", self.card.reading.text())

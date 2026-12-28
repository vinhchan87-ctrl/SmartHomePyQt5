"""Kiểm thử mô hình dự báo và giao diện Smart Home."""
from datetime import datetime
import unittest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QColorDialog
from unittest.mock import patch

from SmartHome import SmartHome
from forecast import forecast_power


class ForecastTests(unittest.TestCase):
    def test_regression_learns_from_history_even_with_same_last_value(self):
        # Hai chuỗi kết thúc ở 122 W nhưng chỉ một chuỗi tăng 2 W mỗi giây.
        history = [(100 + i, (100 + 2*i, 122)) for i in range(12)]
        rising = forecast_power(history, 0, 200)
        flat = forecast_power(history, 1, 200)
        self.assertAlmostEqual(rising.slope, 2)
        self.assertEqual(rising.points, tuple((112+i, 124+2*i) for i in range(5)))
        self.assertEqual(flat.slope, 0)
        self.assertEqual(flat.points[-1], (116, 122))

    def test_forecast_uses_recent_window_and_clamps_each_point(self):
        history = [(0, (500, 500))] + [(i+1, (i, 13-i)) for i in range(12)]
        increasing = forecast_power(history, 0, 13)
        decreasing = forecast_power(history, 1, 500)
        self.assertEqual([v for _, v in increasing.points], [12, 13, 13, 13, 13])
        self.assertEqual([v for _, v in decreasing.points], [1, 0, 0, 0, 0])

    def test_regression_fits_all_samples_after_a_step_change(self):
        # Sáu mẫu 0 W rồi sáu mẫu 12 W. Hai mẫu cuối bằng nhau nhưng
        # hệ số góc bình phương tối thiểu trên cả cửa sổ vẫn dương.
        history = [(i, (0 if i < 6 else 12,)) for i in range(12)]
        result = forecast_power(history, 0, 100)
        self.assertAlmostEqual(result.slope, 216 / 143)
        self.assertAlmostEqual(result.points[-1][1], 6 + 10.5 * 216 / 143)

    def test_missing_or_interrupted_history_has_no_forecast(self):
        self.assertEqual(forecast_power([], 0, 12).samples, 0)
        history = [(i, (6,)) for i in range(11)]
        self.assertFalse(forecast_power(history, 0, 12).points)
        history.extend([(13, (8,)), (14, (9,))])
        result = forecast_power(history, 0, 12)
        self.assertEqual(result.samples, 2)
        self.assertIsNone(result.slope)
        self.assertFalse(result.points)


class SmartHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.w=SmartHome(start_timer=False)
        self.w.resize(1190,800)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self,widget):
        QTest.mouseClick(widget,Qt.LeftButton)
        self.app.processEvents()

    def test_initial_and_all_off(self):
        self.assertIn("696,6 W",self.w.hero.summary.text())
        self.click(self.w.hero.actions["off"])
        self.assertEqual(self.w.s.on,[False]*4)
        self.assertIn("0/4",self.w.hero.summary.text())
        self.assertTrue(all(not c.switch.isChecked() for c in self.w.cards))

    def test_rgb_switch_brightness_and_color(self):
        c=self.w.cards[0]
        self.click(c.switch)
        self.assertFalse(self.w.s.on[0])
        self.click(c.switch)
        c.slider.setValue(50)
        self.assertEqual(self.w.s.power(0),6)
        with patch.object(QColorDialog,"getColor",return_value=QColor("#52adff")):
            self.click(c.color_button)
        self.assertEqual(self.w.s.light_color,"#52adff")

    def test_fan_speed_and_rotation(self):
        self.w.cards[1].slider.setValue(4)
        self.w.step(.3)
        self.assertGreater(self.w.s.fan_angle,0)
        self.assertEqual(self.w.s.power(1),56)
        self.click(self.w.cards[1].switch)
        angle=self.w.s.fan_angle
        self.w.step(.3)
        self.assertEqual(self.w.s.fan_angle,angle)

    def test_air_conditioner_and_presets(self):
        self.w.cards[2].slider.setValue(21)
        self.assertEqual(self.w.cards[2].readout.text(),"21°C")
        self.click(self.w.cards[2].switch)
        self.assertEqual(self.w.s.power(2),0)
        self.click(self.w.hero.actions["sleep"])
        self.assertEqual(self.w.s.on,[True,False,True,False])
        self.assertEqual(self.w.cards[2].slider.value(),28)
        self.click(self.w.hero.actions["home"])
        self.assertEqual(self.w.s.on,[True,True,True,False])

    def test_pump_full_guard_drain_refill_and_autostop(self):
        pump=self.w.cards[3]
        self.click(pump.switch)
        self.assertFalse(pump.switch.isChecked())
        self.click(pump.drain)
        self.assertEqual(self.w.s.water,80)
        self.click(pump.switch)
        self.assertTrue(self.w.s.on[3])
        self.w.step(1)
        self.assertEqual(self.w.s.water,92)
        self.click(pump.switch)
        self.w.step(1)
        self.assertEqual(self.w.s.water,92)
        self.click(pump.switch)
        self.w.step(1)
        self.assertEqual(self.w.s.water,100)
        self.assertFalse(pump.switch.isChecked())

    def test_reduced_motion_does_not_stop_pump(self):
        self.click(self.w.motion)
        self.assertTrue(self.w.s.reduce_motion)
        self.click(self.w.cards[3].drain)
        self.click(self.w.cards[3].switch)
        t=self.w.s.scene_time
        angle=self.w.s.fan_angle
        self.w.step(.25)
        self.assertEqual(self.w.s.scene_time,t)
        self.assertEqual(self.w.s.fan_angle,angle)
        self.assertGreater(self.w.s.water,80)

    def test_school_branding_and_student_information(self):
        banner=self.w.student_banner
        self.assertEqual(banner.student_name.text(),"Trần Dương Công Vinh")
        self.assertEqual(banner.student_id.text(),"MSSV: 24119216")
        self.assertEqual(banner.school_name.text(),
                         "Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh")
        self.assertIsNotNone(banner.logo.pixmap())
        self.assertFalse(banner.logo.pixmap().isNull())
        self.assertTrue(banner.isVisible())

    def test_small_window_and_render(self):
        self.w.resize(800,550)
        self.app.processEvents()
        self.assertTrue(all(c.width()>=169 for c in self.w.cards))
        self.assertTrue(self.w.cards[3].geometry().right()<self.w.widget().width())
        self.assertFalse(self.w.grab().isNull())

    def test_chart_matches_controls_and_presets(self):
        self.click(self.w.chart_button)
        chart = self.w.power_window
        self.assertTrue(chart.isVisible())
        self.assertFalse(chart.isModal())
        self.assertIn("minh họa", chart.note.text())
        self.assertIn("không phải số đo thực", chart.note.text())
        self.assertEqual([v.text() for v in chart.readouts],
                         ["696,6 W", "9,6 W", "25 W", "662 W", "0 W"])

        with patch("SmartHome.time.time", return_value=chart.history[-1][0]):
            count = len(chart.history)
            self.w.cards[0].slider.setValue(50)
            self.w.cards[1].slider.setValue(4)
            self.w.cards[2].slider.setValue(21)
            self.assertEqual(len(chart.history), count)
            self.assertEqual(chart.history[-1][1], (859, 6, 56, 797, 0))
            self.assertIn(chart.readouts[0].text(), self.w.hero.summary.text())
            self.click(self.w.cards[2].switch)
            self.assertEqual(chart.readouts[0].text(), "62 W")
            self.click(self.w.hero.actions["sleep"])
            self.assertEqual(chart.readouts[0].text(), "610,4 W")
            self.click(self.w.hero.actions["off"])
            self.assertEqual(chart.history[-1][1], (0, 0, 0, 0, 0))
            self.assertFalse(chart.plot.grab().isNull())

    def test_chart_uses_system_seconds_even_with_reduced_motion(self):
        self.click(self.w.motion)
        chart = self.w.power_window
        start = chart.history[-1][0]
        with patch("SmartHome.time.time") as clock:
            for second in range(1, 66):
                clock.return_value = start + second + 0.25
                self.w.timer.timeout.emit()
            self.click(self.w.chart_button)
            self.assertEqual([t for t, _ in chart.history],
                             list(range(start + 5, start + 66)))
            self.assertEqual(self.w.s.scene_time, 0)
            self.assertTrue(all(values[0] == 696.6 for _, values in chart.history))
            self.assertFalse(chart.grab().isNull())

            # Bỏ các điểm cũ khi đồng hồ nhảy quá một phút hoặc bị chỉnh lùi.
            for stamp in (start + 200, start + 100):
                clock.return_value = stamp
                self.w.timer.timeout.emit()
                self.assertEqual([t for t, _ in chart.history], [stamp])

    def test_chart_device_selection_and_pump_autostop(self):
        self.click(self.w.chart_button)
        chart = self.w.power_window
        self.assertEqual(chart.plot.index, 0)
        self.click(chart.series.button(4))
        self.assertEqual(chart.plot.index, 4)
        self.assertIn("Máy bơm", chart.plot.accessibleName())
        with patch("SmartHome.time.time", return_value=chart.history[-1][0]) as clock:
            self.click(self.w.cards[3].drain)
            self.click(self.w.cards[3].switch)
            self.assertEqual(chart.readouts[4].text(), "90 W")
            clock.return_value += 2
            self.w.step(2)
            self.assertEqual(chart.history[-2][1][4], 90)
            self.assertEqual(chart.history[-1][1][4], 0)
            self.assertEqual(chart.readouts[0].text(), "696,6 W")
            chart.resize(chart.minimumSize())
            self.assertFalse(chart.plot.grab().isNull())

    def test_chart_reopens_and_closes_with_main_window(self):
        self.click(self.w.chart_button)
        chart = self.w.power_window
        chart.close()
        self.assertFalse(chart.isVisible())
        self.click(self.w.hero.actions["off"])
        self.click(self.w.chart_button)
        self.assertIs(self.w.power_window, chart)
        self.assertTrue(chart.isVisible())
        self.assertEqual(chart.readouts[0].text(), "0 W")
        self.w.close()
        self.assertFalse(chart.isVisible())

    def test_simulated_weather_changes_without_altering_devices(self):
        self.click(self.w.motion)
        weather = self.w.hero.weather
        self.assertTrue(weather.isVisible())
        self.assertIn("Không phải thời tiết thực", weather.note.text())
        before = self.w.s.power_readings()
        readings = set()
        with patch("SmartHome.time.time") as clock:
            for minute in range(4):
                clock.return_value = 1_800_000_000 + 60 * minute
                self.w.timer.timeout.emit()
                text = weather.reading.text()
                self.assertIn("°C", text)
                self.assertIn("%", text)
                readings.add(text)
                self.assertEqual(self.w.s.power_readings(), before)
                self.assertFalse(weather.icon.grab().isNull())
        self.assertEqual(len(readings), 4)
        self.w.resize(762, 504)
        self.app.processEvents()
        self.assertTrue(self.w.hero.rect().contains(weather.geometry()))

    def test_forecast_line_appears_at_threshold_and_clears_after_gap(self):
        chart = self.w.power_window
        card = chart.forecast_card
        plot = chart.plot
        start = chart.history[-1][0]
        with patch("SmartHome.time.time", return_value=start) as clock:
            self.click(self.w.chart_button)
            self.click(self.w.motion)
            self.assertIn("dự báo thực", chart.note.text())
            self.assertIn("Hồi quy tuyến tính", card.method.text())
            self.assertIn("Có thể sai", card.warning.text())
            for i in range(11):
                clock.return_value = start + i
                self.w.timer.timeout.emit()
                self.w.timer.timeout.emit()
            self.assertIn("11/12", card.timing.text())
            self.assertIn("Chưa đủ mẫu", card.value.text())
            self.assertFalse(plot.forecast)
            with patch.object(plot, "dashed_line", wraps=plot.dashed_line) as draw:
                plot.grab()
                draw.assert_not_called()
                clock.return_value += 1
                self.w.timer.timeout.emit()
                self.assertEqual(len(plot.forecast), 5)
                self.assertEqual(plot.forecast[-1], (start + 16, 696.6))
                self.assertEqual(card.value.text(), "696,6 W")
                self.assertIn("W/s", card.trend.text())
                plot.grab()
                # Nét đứt nối điểm lịch sử cuối với cả năm điểm dự báo.
                self.assertTrue(any(len(call.args[1]) == 6 for call in draw.call_args_list))
                draw.reset_mock()
                clock.return_value += 3
                self.w.timer.timeout.emit()
                self.assertIn("1/12", card.timing.text())
                self.assertEqual(card.value.text(), "Chưa đủ mẫu")
                self.assertFalse(plot.forecast)
                plot.grab()
                draw.assert_not_called()

    def test_forecast_follows_selected_series_and_rolls_over_midnight(self):
        chart = self.w.power_window
        card = chart.forecast_card
        start = int(datetime(2026, 12, 28, 23, 59, 46).timestamp())
        with patch("SmartHome.time.time", return_value=start) as clock:
            self.click(self.w.chart_button)
            for i in range(12):
                clock.return_value = start + i
                self.w.cards[0].slider.setValue(20 + 5*i)
            history = list(chart.history)
            self.assertEqual(chart.readouts[0].text(), "696 W")
            self.assertEqual(card.value.text(), "699 W")
            self.assertIn("23:59:57", card.timing.text())
            self.assertIn("00:00:02", card.timing.text())
            self.click(chart.series.button(1))
            self.assertIn("Đèn RGB", card.title.text())
            self.assertEqual(card.value.text(), "12 W")
            self.assertAlmostEqual(chart.plot.forecast[-1][1], 12)
            self.click(chart.series.button(2))
            self.assertEqual(card.value.text(), "25 W")
            self.assertEqual(list(chart.history), history)
            self.assertEqual(chart.history[-1][0], start + 11)
            clock.return_value -= 5
            self.w.timer.timeout.emit()
            self.assertFalse(chart.plot.forecast)
            self.assertIn("1/12", card.timing.text())


if __name__=="__main__":
    unittest.main(verbosity=2)

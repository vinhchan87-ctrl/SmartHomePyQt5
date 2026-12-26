"""Kiểm thử nút và trạng thái thông qua ứng dụng Qt."""
import unittest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QColorDialog
from unittest.mock import patch

from SmartHome import SmartHome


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


if __name__=="__main__":
    unittest.main(verbosity=2)

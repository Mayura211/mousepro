import unittest
from datetime import date
import themes
import panels as p


class ThemeTests(unittest.TestCase):
    def test_auto_dates(self):
        self.assertEqual(themes.resolve_theme('Auto', date(2026, 12, 24)), 'Christmas')
        self.assertEqual(themes.resolve_theme('Auto', date(2026, 12, 28)), 'New Year')
        self.assertEqual(themes.resolve_theme('Auto', date(2027, 1, 3)), 'New Year')
        self.assertEqual(themes.resolve_theme('Auto', date(2026, 6, 15)), 'Default')

    def test_explicit_and_badge(self):
        self.assertEqual(themes.resolve_theme('Christmas', date(2026, 6, 15)), 'Christmas')
        self.assertEqual(themes.holiday_badge('Auto', date(2026, 12, 25)), 'Merry Christmas!')
        self.assertEqual(themes.holiday_badge('Auto', date(2026, 12, 28)), 'Happy New Year 2027!')
        self.assertEqual(themes.holiday_badge('Auto', date(2027, 1, 2)), 'Happy New Year 2027!')
        self.assertIsNone(themes.holiday_badge('Default', date(2026, 12, 25)))

    def test_festive_panel_renders(self):
        font = p.load_font(48)
        for name in ('Christmas', 'New Year'):
            pal = themes.palette(name)
            v = p.volume_frame(p.volume_base(pal), 60, font, pal, tick=5)
            b = p.brightness_frame(p.brightness_base(pal), 75, pal, tick=5)
            self.assertEqual(v.size, (58, 240))
            self.assertEqual(b.size, (56, 220))
            self.assertEqual(v.getpixel((0, 0)), (1, 1, 1))
            self.assertEqual(b.getpixel((0, 0)), (1, 1, 1))

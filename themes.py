"""Seasonal and accent theme definitions for MousePro."""
from datetime import date

THEME_CHOICES = ['Auto', 'Default', 'Christmas', 'New Year']

PALETTES = {
    'Default': {
        'accent': '#60cdff',
        'accent_hover': '#7ad6ff',
        'sun': '#ffc83d',
        'vol_fill': '#60cdff',
        'br_fill': '#ffc83d',
        'panel_bg': '#2b2b2b',
        'track_bg': '#1a1a1a',
        'vol_track_bg': '#565656',
        'effect': None,
    },
    'Christmas': {
        'accent': '#3dd68c',
        'accent_hover': '#63e2a4',
        'sun': '#ff5a5f',
        'vol_fill': '#3dd68c',
        'br_fill': '#ff5a5f',
        'panel_bg': '#242c27',
        'track_bg': '#171d19',
        'vol_track_bg': '#415046',
        'effect': 'snow',
    },
    'New Year': {
        'accent': '#ffd166',
        'accent_hover': '#ffe08a',
        'sun': '#ff9f43',
        'vol_fill': '#ffd166',
        'br_fill': '#ff9f43',
        'panel_bg': '#2a2620',
        'track_bg': '#1b1814',
        'vol_track_bg': '#4e473c',
        'effect': 'sparkle',
    },
}


def resolve_theme(choice='Auto', today=None):
    """Resolve 'Auto' or an explicit theme choice to a concrete palette name."""
    if choice in PALETTES:
        return choice
    today = today or date.today()
    month, day = today.month, today.day
    if month == 12 and 20 <= day <= 26:
        return 'Christmas'
    if (month == 12 and day >= 27) or (month == 1 and day <= 5):
        return 'New Year'
    return 'Default'


def holiday_badge(choice='Auto', today=None):
    """Return a short festive greeting for the active theme, or None."""
    today = today or date.today()
    name = resolve_theme(choice, today)
    if name == 'Christmas':
        return 'Merry Christmas!'
    if name == 'New Year':
        year = today.year + 1 if today.month == 12 else today.year
        return f'Happy New Year {year}!'
    return None


def palette(choice='Auto', today=None):
    """Return the color and effect dictionary for the resolved theme."""
    return PALETTES[resolve_theme(choice, today)]


def should_greet_new_year(choice='Auto', greeted_year=None, today=None):
    """Return True once per New Year (Jan 1-5) when holiday visuals are enabled."""
    if choice == 'Default':
        return False
    today = today or date.today()
    return today.month == 1 and 1 <= today.day <= 5 and greeted_year != today.year

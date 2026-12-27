"""Windows 11 style theme and controls for MousePro (plain Tk, no extra packages)."""
import tkinter as tk
from tkinter import ttk

BG = '#202020'
CARD = '#2b2b2b'
LINE = '#3a3a3a'
CONTROL = '#373737'
HOVER = '#434343'
TEXT = '#ffffff'
MUTED = '#b4b4b4'
ACCENT = '#60cdff'
ACCENT_HOVER = '#7ad6ff'
SUN = '#ffc83d'
ON_ACCENT = '#101010'

scale = 1.0


def init(root):
    global scale
    scale = max(1.0, root.winfo_fpixels('1i') / 96)
    root.configure(bg=BG)
    root.option_add('*Font', '{Segoe UI} 10')
    root.option_add('*TCombobox*Listbox.font', '{Segoe UI} 10')
    root.option_add('*TCombobox*Listbox.background', CARD)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', HOVER)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('TCombobox', padding=px(5), arrowsize=px(14), arrowcolor=TEXT, background=CONTROL,
                    bordercolor=LINE, lightcolor=CONTROL, darkcolor=CONTROL, relief='flat')
    style.map('TCombobox', fieldbackground=[('readonly', CONTROL)], foreground=[('readonly', TEXT)],
              selectbackground=[('readonly', CONTROL)], selectforeground=[('readonly', TEXT)],
              background=[('active', HOVER)])
    style.configure('TNotebook', background=BG, borderwidth=0, tabmargins=0,
                    bordercolor=BG, lightcolor=BG, darkcolor=BG)
    style.configure('TNotebook.Tab', background=BG, foreground=MUTED, padding=(px(18), px(8)),
                    borderwidth=0, bordercolor=BG, lightcolor=BG, darkcolor=BG,
                    focuscolor=BG, font=('Segoe UI', 10))
    style.map('TNotebook.Tab', background=[('selected', CARD), ('active', CONTROL)],
              foreground=[('selected', TEXT)], padding=[('selected', (px(18), px(8)))],
              lightcolor=[('selected', ACCENT)], expand=[('selected', (0, 0, 0, 0))])
    style.configure('Horizontal.TProgressbar', background=ACCENT, troughcolor=CONTROL,
                    bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT, thickness=px(6))


def set_theme_colors(accent, accent_hover, sun, root=None):
    global ACCENT, ACCENT_HOVER, SUN
    ACCENT, ACCENT_HOVER, SUN = accent, accent_hover, sun
    if root is not None:
        style = ttk.Style(root)
        style.map('TNotebook.Tab', background=[('selected', CARD), ('active', CONTROL)],
                  foreground=[('selected', TEXT)], padding=[('selected', (px(18), px(8)))],
                  lightcolor=[('selected', ACCENT)], expand=[('selected', (0, 0, 0, 0))])
        style.configure('Horizontal.TProgressbar', background=ACCENT, troughcolor=CONTROL,
                        bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT, thickness=px(6))


def px(n):
    return int(round(n * scale))


def dark_titlebar(window):
    """Ask Windows for a dark caption; silently ignored where unsupported."""
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def label(parent, text, color=TEXT, size=10, bold=False):
    return tk.Label(parent, text=text, bg=parent['bg'], fg=color,
                    font=('Segoe UI Semibold' if bold else 'Segoe UI', size))


class Button(tk.Button):
    """Flat button with hover state; `accent` marks the active/primary look."""

    def __init__(self, parent, text, command, accent=False, **options):
        super().__init__(parent, text=text, command=command, bd=0, relief='flat',
                         highlightthickness=0, padx=px(12), pady=px(5), cursor='hand2', **options)
        self.set_accent(accent)
        self.bind('<Enter>', lambda e: self._paint(True))
        self.bind('<Leave>', lambda e: self._paint(False))

    def set_accent(self, accent):
        self.accent = accent
        self._paint(False)

    def _paint(self, hover):
        if self.accent:
            bg, fg = (ACCENT_HOVER if hover else ACCENT), ON_ACCENT
        else:
            bg, fg = (HOVER if hover else CONTROL), TEXT
        self.config(bg=bg, fg=fg, activebackground=bg, activeforeground=fg)


class Tooltip:
    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self.job = self.tip = None
        widget.bind('<Enter>', self._enter, add='+')
        widget.bind('<Leave>', self._leave, add='+')
        widget.bind('<ButtonPress>', self._leave, add='+')
        widget.bind('<Destroy>', self._leave, add='+')

    def _enter(self, event):
        self._leave()
        self.job = self.widget.after(550, self._show)

    def _show(self):
        self.job = None
        self.tip = tk.Toplevel(self.widget, bg=LINE)
        self.tip.overrideredirect(True)
        self.tip.attributes('-topmost', True)
        tk.Label(self.tip, text=self.text, bg=CARD, fg=TEXT, font=('Segoe UI', 9),
                 padx=px(8), pady=px(4)).pack(padx=1, pady=1)
        self.tip.update_idletasks()
        x = min(self.widget.winfo_rootx(), self.widget.winfo_screenwidth() - self.tip.winfo_reqwidth())
        self.tip.geometry(f'+{max(0, x)}+{self.widget.winfo_rooty() + self.widget.winfo_height() + px(6)}')

    def _leave(self, event=None):
        try:
            if self.job:
                self.widget.after_cancel(self.job)
            if self.tip:
                self.tip.destroy()
        except tk.TclError:
            pass
        self.job = self.tip = None


class Slider(tk.Canvas):
    """Windows 11 style slider. `command(value)` fires only for user input."""

    def __init__(self, parent, command, color=ACCENT, minimum=0, length=280):
        super().__init__(parent, width=px(length), height=px(28), bg=parent['bg'],
                         highlightthickness=0, bd=0, takefocus=1, cursor='hand2')
        self.command, self.color, self.minimum = command, color, minimum
        self.value = 0
        self.enabled = True
        self.dragging = self.hover = False
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<ButtonPress-1>', self._press)
        self.bind('<B1-Motion>', self._drag)
        self.bind('<ButtonRelease-1>', self._release)
        self.bind('<Enter>', lambda e: self._hover(True))
        self.bind('<Leave>', lambda e: self._hover(False))
        self.bind('<FocusIn>', lambda e: self.draw())
        self.bind('<FocusOut>', lambda e: self.draw())
        self.bind('<MouseWheel>', lambda e: self._user(self.value + (2 if e.delta > 0 else -2)))
        for key, delta in (('Left', -1), ('Down', -1), ('Right', 1), ('Up', 1), ('Prior', 10), ('Next', -10)):
            self.bind(f'<KeyPress-{key}>', lambda e, d=delta: self._user(self.value + d))
        self.bind('<KeyPress-Home>', lambda e: self._user(self.minimum))
        self.bind('<KeyPress-End>', lambda e: self._user(100))

    def set_color(self, color):
        self.color = color
        self.draw()

    def set(self, value, enabled=True):
        """Show a value from the device. Ignored while the user is dragging."""
        if self.dragging and enabled:
            return
        self.enabled = enabled
        self.value = 0 if value is None else max(0, min(100, int(round(value))))
        self.config(cursor='hand2' if enabled else 'arrow')
        self.draw()

    def get(self):
        return self.value

    def _span(self):
        width = self.winfo_width()
        if width <= 1:
            width = int(self['width'])
        return px(11), max(px(11) + 1, width - px(11))

    def _user(self, value):
        if not self.enabled:
            return
        value = max(self.minimum, min(100, int(round(value))))
        if value != self.value:
            self.value = value
            self.draw()
            self.command(value)

    def _at(self, x):
        left, right = self._span()
        self._user(100 * (x - left) / (right - left))

    def _press(self, event):
        if self.enabled:
            self.focus_set()
            self.dragging = True
            self._at(event.x)
            self.draw()

    def _drag(self, event):
        if self.dragging:
            self._at(event.x)

    def _release(self, event):
        self.dragging = False
        self.draw()

    def _hover(self, hover):
        self.hover = hover
        self.draw()

    def draw(self):
        self.delete('all')
        left, right = self._span()
        y = int(self['height']) // 2
        x = left + (right - left) * self.value / 100
        color = self.color if self.enabled else '#6a6a6a'
        self.create_line(left, y, right, y, width=px(4), capstyle='round', fill='#5a5a5a')
        if self.enabled and self.value:
            self.create_line(left, y, x, y, width=px(4), capstyle='round', fill=color)
        if not self.enabled:
            return
        r = px(10)
        self.create_oval(x - r, y - r, x + r, y + r, fill='#454545', outline='#5c5c5c')
        r = px(4 if self.dragging else 7 if self.hover else 6)
        self.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=color)
        if self.focus_get() is self:
            self.create_rectangle(1, 1, int(self.winfo_width()) - 2, int(self['height']) - 2,
                                  outline='#8a8a8a', dash=(2, 2))

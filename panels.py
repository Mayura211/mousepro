"""Classic MousePro side panels from the Professional Edition."""
import tkinter as tk
import math
from PIL import Image, ImageTk, ImageDraw, ImageFont
import themes
MIN_VALUE, MAX_VALUE = 0, 100
# Animation
OSD_HIDE_DELAY_MS = 1500
FRAME_MS = 16
POS_SPEED = 0.22
ALPHA_SPEED = 0.22
FILL_SPEED = 0.30
OSD_MAX_ALPHA = 0.96
SS = 4

# Brightness panel
BR_W, BR_H = 56, 220
BR_RADIUS = 16
BR_MARGIN = 10
BR_TRACK_W = 18
BR_TRACK_TOP = 50
BR_TRACK_H = 112
SUN_CY = 24
MOON_CY = 196

# Compact volume panel
VOL_W, VOL_H = 58, 240
VOL_RADIUS = 14
VOL_MARGIN = 8

ICON_CX, ICON_CY = 29, 23

VT_X = 29
VT_Y1 = 58
VT_Y2 = 169
VT_W = 5
THUMB_R = 6

TEXT_CY = 205
TEXT_SIZE = 12

# Colors
TRANSPARENT_KEY = "#010101"

PANEL_BG = "#2b2b2b"
TRACK_BG = "#1a1a1a"
FILL_COLOR = "#ffc83d"
SUN_COLOR = "#ffc83d"
MOON_COLOR = "#e5e5ea"

VOL_PANEL_BG = "#2b2b2b"
VOL_TRACK_BG = "#565656"
VOL_FILL = "#60cdff"
VOL_THUMB = "#ffffff"
VOL_ICON = "#e8edf5"
VOL_TEXT = "#ffffff"
def clamp(v):
    return max(MIN_VALUE, min(MAX_VALUE, int(round(v))))


def rgb(hex_color):
    return tuple(
        int(hex_color[i:i + 2], 16)
        for i in (1, 3, 5)
    )


def load_font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def brightness_base(pal=None):
    pal = pal or themes.PALETTES['Default']
    s = SS
    W, H = BR_W * s, BR_H * s

    img = Image.new("RGB", (W, H), rgb(TRANSPARENT_KEY))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle(
        (0, 0, W - 1, H - 1),
        radius=BR_RADIUS * s,
        fill=rgb(pal['panel_bg'])
    )

    cx = W // 2
    tw = BR_TRACK_W * s
    tx1 = cx - tw // 2
    tx2 = tx1 + tw
    ty1 = BR_TRACK_TOP * s
    ty2 = ty1 + BR_TRACK_H * s

    d.rounded_rectangle(
        (tx1, ty1, tx2, ty2),
        radius=tw / 2,
        fill=rgb(pal['track_bg'])
    )

    mr = 7 * s
    moon_y = MOON_CY * s

    d.ellipse(
        (cx-mr, moon_y-mr, cx+mr, moon_y+mr),
        fill=rgb(MOON_COLOR)
    )

    off = int(mr * 0.45)
    cut = int(mr * 0.9)

    d.ellipse(
        (
            cx-cut+off,
            moon_y-cut-int(mr*0.25),
            cx+cut+off,
            moon_y+cut-int(mr*0.25)
        ),
        fill=rgb(pal['panel_bg'])
    )

    return img


def _draw_festive_particles(d, w, h, s, effect, tick):
    """Draw subtle falling snow or New Year sparkles inside the panel bounds."""
    if not effect:
        return
    if effect == 'snow':
        for i in range(7):
            x = ((i * 19 + 11) % (w - 14) + 7) * s
            y = ((i * 37 + tick * (1 + i % 2)) % (h - 20) + 10) * s
            r = (1.1 if i % 2 else 1.6) * s
            d.ellipse((x - r, y - r, x + r, y + r), fill=(235, 245, 255))
    elif effect == 'sparkle':
        colors = ((255, 215, 102), (255, 159, 67), (255, 245, 210))
        for i in range(6):
            phase = (tick + i * 7) % 24
            if phase > 16:
                continue
            x = ((i * 23 + 13) % (w - 14) + 7) * s
            y = ((i * 41 + 17) % (h - 22) + 11) * s
            arm = (1.4 + (1.4 if phase < 8 else 0.6)) * s
            col = colors[i % len(colors)]
            d.line((x - arm, y, x + arm, y), fill=col, width=max(1, int(1.2 * s)))
            d.line((x, y - arm, x, y + arm), fill=col, width=max(1, int(1.2 * s)))


def brightness_frame(base, value, pal=None, tick=0):
    pal = pal or themes.PALETTES['Default']
    s = SS
    img = base.copy()
    d = ImageDraw.Draw(img)

    _draw_festive_particles(d, BR_W, BR_H, s, pal.get('effect'), tick)

    cx = BR_W * s // 2
    level = max(0,min(1,value/100))
    y = SUN_CY*s
    radius = (3.5+2.4*level)*s
    gold = (round(195+60*level),round(155+62*level),85)
    d.ellipse((cx-radius,y-radius,cx+radius,y+radius),fill=gold)
    for i in range(8):
        a=i*math.pi/4
        inner=radius+2.5*s
        outer=inner+(1.6+3.5*level)*s
        d.line((cx+inner*math.cos(a),y+inner*math.sin(a),
                cx+outer*math.cos(a),y+outer*math.sin(a)),fill=gold,width=2*s)
    tw = BR_TRACK_W * s

    tx1 = cx - tw // 2
    tx2 = tx1 + tw
    ty2 = (BR_TRACK_TOP + BR_TRACK_H) * s

    fill_h = BR_TRACK_H * s * max(
        0.0, min(100.0, value)
    ) / 100.0

    if fill_h >= 1:
        d.rounded_rectangle(
            (tx1, ty2-fill_h, tx2, ty2),
            radius=min(tw/2, fill_h/2),
            fill=rgb(pal['br_fill'])
        )

    return img.resize((BR_W, BR_H), Image.LANCZOS)


# ============================================================
# COMPACT VOLUME GRAPHICS
# ============================================================

def speaker_icon(d, s, value):
    cx = ICON_CX * s
    cy = ICON_CY * s
    s *= 0.90 + 0.18*value/100
    icon = rgb(VOL_ICON)

    d.polygon(
        [
            (cx-7*s, cy-3*s),
            (cx-4*s, cy-3*s),
            (cx+1*s, cy-7*s),
            (cx+1*s, cy+7*s),
            (cx-4*s, cy+3*s),
            (cx-7*s, cy+3*s)
        ],
        fill=icon
    )

    if value < 0.5:
        for direction in (-1,1):
            d.line((cx+4*s,cy-2*s*direction,cx+8*s,cy+2*s*direction),fill=icon,width=int(1.5*s))
    else:
        for index in range(1+int(value>=34)+int(value>=67)):
            radius=(4+index*3.5)*s
            d.arc((cx+s-radius,cy-radius,cx+s+radius,cy+radius),
                  -42,42,fill=icon,width=int(1.4*s))


def volume_base(pal=None):
    pal = pal or themes.PALETTES['Default']
    s = SS
    W, H = VOL_W*s, VOL_H*s

    img = Image.new("RGB", (W, H), rgb(TRANSPARENT_KEY))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle(
        (0, 0, W-1, H-1),
        radius=VOL_RADIUS*s,
        fill=rgb(pal['panel_bg'])
    )

    cx = VT_X*s
    y1 = VT_Y1*s
    y2 = VT_Y2*s
    half = VT_W*s/2

    d.rounded_rectangle(
        (cx-half, y1, cx+half, y2),
        radius=half,
        fill=rgb(pal['vol_track_bg'])
    )



    return img


def volume_frame(base, value, font, pal=None, tick=0):
    pal = pal or themes.PALETTES['Default']
    s = SS
    img = base.copy()
    d = ImageDraw.Draw(img)

    _draw_festive_particles(d, VOL_W, VOL_H, s, pal.get('effect'), tick)

    value = max(0.0, min(100.0, float(value)))

    speaker_icon(d, s, value)
    cx = VT_X*s
    y1 = VT_Y1*s
    y2 = VT_Y2*s
    half = VT_W*s/2

    # Fill upward from the bottom.
    fill_y = y2 - (y2-y1)*value/100.0

    if y2-fill_y >= 1:
        d.rounded_rectangle(
            (cx-half, fill_y, cx+half, y2),
            radius=half,
            fill=rgb(pal['vol_fill'])
        )

    # Thumb
    tr = THUMB_R*s

    d.ellipse(
        (cx-tr, fill_y-tr, cx+tr, fill_y+tr),
        fill=rgb(VOL_THUMB)
    )

    # Percentage
    text = f"{int(round(value))}%"
    bbox = d.textbbox((0, 0), text, font=font)

    text_w = bbox[2]-bbox[0]
    text_h = bbox[3]-bbox[1]

    text_x = (VOL_W*s-text_w)/2-bbox[0]
    text_y = TEXT_CY*s-text_h/2-bbox[1]

    d.text(
        (text_x, text_y),
        text,
        font=font,
        fill=rgb(VOL_TEXT)
    )

    return img.resize((VOL_W, VOL_H), Image.LANCZOS)


# ============================================================
# ANIMATED PANEL
# ============================================================

class Panel:
    def __init__(
        self, root, w, h, shown_x, hidden_x, y, render
    ):
        self.root = root
        self.w = w
        self.h = h

        self.shown_x = shown_x
        self.hidden_x = hidden_x
        self.y = y
        self.render = render

        self.visible = False
        self.hiding = False
        self.pinned = False

        self.hide_job = None
        self.anim_job = None

        self.cur_x = float(hidden_x)
        self.cur_a = 0.0

        self.tgt_x = float(hidden_x)
        self.tgt_a = 0.0

        self.tgt_v = 50.0
        self.disp_v = 50.0
        self.frame_tick = 0

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", 0.0)
        self.win.configure(bg=TRANSPARENT_KEY)
        self.win.attributes("-transparentcolor", TRANSPARENT_KEY)

        self.photo = ImageTk.PhotoImage(render(50.0))

        self.label = tk.Label(
            self.win,
            image=self.photo,
            bd=0,
            highlightthickness=0,
            bg=TRANSPARENT_KEY
        )
        self.label.pack()

        self._place(hidden_x)

    def _place(self, x):
        # Always use an explicit signed X and Y coordinate.
        # Both hidden positions remain inside the screen.
        self.win.geometry(
            f"{self.w}x{self.h}"
            f"{int(round(x)):+d}{int(self.y):+d}"
        )

    def show(self, value):
        self.tgt_v = float(value)

        if not self.visible:
            self.cur_x = float(self.hidden_x)
            self.cur_a = 0.0
            self._place(self.hidden_x)

            import win32gui as gui
            self.win.update_idletasks()
            hwnd = gui.GetParent(self.win.winfo_id()) or self.win.winfo_id()
            # Allow icon clicks, no focus changes, no taskbar entry.
            gui.SetWindowLong(hwnd, -20, gui.GetWindowLong(hwnd, -20) | 0x08080080)
            if not self.cur_a:
                self.disp_v = self.tgt_v
            self.win.deiconify()
            self.win.lift()
            self.visible = True

        self.hiding = False
        self.tgt_x = float(self.shown_x)
        self.tgt_a = OSD_MAX_ALPHA

        self._ensure_anim()
        self._cancel_hide()

        if not self.pinned:
            self.hide_job = self.root.after(
                OSD_HIDE_DELAY_MS, self._start_hide
            )

    def set_pinned(self, pinned):
        self.pinned = bool(pinned)

        if self.pinned:
            self._cancel_hide()
        elif self.visible and not self.hiding:
            self._cancel_hide()
            self.hide_job = self.root.after(
                OSD_HIDE_DELAY_MS, self._start_hide
            )

    def _cancel_hide(self):
        if self.hide_job is not None:
            try:
                self.root.after_cancel(self.hide_job)
            except tk.TclError:
                pass

            self.hide_job = None

    def _start_hide(self):
        self.hide_job = None

        if not self.visible or self.pinned:
            return

        self.hiding = True
        self.tgt_x = float(self.hidden_x)
        self.tgt_a = 0.0

        self._ensure_anim()

    def _ensure_anim(self):
        if self.anim_job is None:
            self.anim_job = self.root.after(
                FRAME_MS, self._tick
            )

    def _tick(self):
        self.anim_job = None

        self.cur_x += (self.tgt_x-self.cur_x)*POS_SPEED
        self.cur_a += (self.tgt_a-self.cur_a)*ALPHA_SPEED
        self.disp_v += (self.tgt_v-self.disp_v)*FILL_SPEED

        settled = (
            abs(self.tgt_x-self.cur_x) < 0.5
            and abs(self.tgt_a-self.cur_a) < 0.01
            and abs(self.tgt_v-self.disp_v) < 0.2
        )

        if settled:
            self.cur_x = self.tgt_x
            self.cur_a = self.tgt_a
            self.disp_v = self.tgt_v

            self._apply()

            if self.hiding:
                self.win.withdraw()
                self.visible = False
                self.hiding = False

            return

        self._apply()

        self.anim_job = self.root.after(
            FRAME_MS, self._tick
        )

    def _apply(self):
        self._place(self.cur_x)

        self.win.attributes(
            "-alpha", max(0.0, min(1.0, self.cur_a))
        )

        self.frame_tick += 1
        self.photo.paste(self.render(self.disp_v))


class SidePanels:
    def __init__(self, root, scale=1.0, theme='Auto'):
        self.scale = scale
        self.pal = themes.palette(theme)
        self.font = load_font(TEXT_SIZE * SS)
        self.brightness = brightness_base(self.pal)
        self.volume = volume_base(self.pal)

        def px(n):
            return int(round(n * scale))

        def sized(image):
            if scale == 1.0:
                return image
            out = image.resize((px(image.width), px(image.height)), Image.NEAREST)
            return out

        self.items = {
            'audio': Panel(root, px(VOL_W), px(VOL_H), px(VOL_MARGIN), 0, 0,
                           lambda v: sized(volume_frame(self.volume, v, self.font, self.pal,
                                                        self.items['audio'].frame_tick if 'audio' in getattr(self, 'items', {}) else 0))),
            'screen': Panel(root, px(BR_W), px(BR_H), 0, 0, 0,
                            lambda v: sized(brightness_frame(self.brightness, v, self.pal,
                                                             self.items['screen'].frame_tick if 'screen' in getattr(self, 'items', {}) else 0)))
        }
        self.focus = None

    def set_theme(self, theme):
        self.pal = themes.palette(theme)
        self.brightness = brightness_base(self.pal)
        self.volume = volume_base(self.pal)
        for panel in self.items.values():
            panel._apply()

    def layout(self, width, height):
        right = self.items['screen']
        right.hidden_x = width - right.w
        right.shown_x = right.hidden_x - int(round(BR_MARGIN * self.scale))
        for panel in self.items.values():
            panel.y = max(0, (height - panel.h)//2)
            if panel.visible:
                panel.tgt_x = panel.hidden_x if panel.hiding else panel.shown_x
                panel._ensure_anim()

    def hover(self, channel, value):
        if value is None:
            channel = None
        if self.focus != channel:
            if self.focus:
                self.items[self.focus].set_pinned(False)
            self.focus = channel
            if channel:
                self.items[channel].set_pinned(True)
                self.show(channel, value)
        elif channel and self.items[channel].tgt_v != value:
            self.show(channel, value)

    def show(self, channel, value):
        self.items[channel].show(value)


GR_W, GR_H = 340, 110


def greeting_frame(year, tick, font_title, font_sub):
    """Render one frame of the New Year fireworks & greeting card."""
    s = 2
    W, H = GR_W * s, GR_H * s
    img = Image.new("RGB", (W, H), rgb(TRANSPARENT_KEY))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((0, 0, W - 1, H - 1), radius=18 * s, fill=(32, 28, 24), outline=(255, 209, 102), width=2 * s)

    bursts = [
        (46, 34, (255, 209, 102), 0),
        (294, 32, (255, 159, 67), 9),
        (276, 82, (96, 205, 255), 16),
        (60, 82, (255, 107, 107), 22),
    ]
    for bx, by, col, offset in bursts:
        phase = (tick + offset) % 30
        if phase > 22:
            continue
        r = (3 + phase * 1.1) * s
        for i in range(8):
            a = i * math.pi / 4 + offset * 0.2
            x1 = bx * s + (r * 0.45) * math.cos(a)
            y1 = by * s + (r * 0.45) * math.sin(a)
            x2 = bx * s + r * math.cos(a)
            y2 = by * s + r * math.sin(a)
            d.line((x1, y1, x2, y2), fill=col, width=max(1, int(1.6 * s)))
        d.ellipse((bx * s - 2 * s, by * s - 2 * s, bx * s + 2 * s, by * s + 2 * s), fill=(255, 248, 220))

    title = f"Happy New Year {year}!"
    sub = "Wishing you a bright year ahead  ·  MousePro"
    tb = d.textbbox((0, 0), title, font=font_title)
    sb = d.textbbox((0, 0), sub, font=font_sub)
    d.text(((W - (tb[2] - tb[0])) / 2 - tb[0], 28 * s - tb[1]), title, font=font_title, fill=(255, 215, 102))
    d.text(((W - (sb[2] - sb[0])) / 2 - sb[0], 64 * s - sb[1]), sub, font=font_sub, fill=(230, 225, 218))

    return img.resize((GR_W, GR_H), Image.LANCZOS)


class NewYearGreeting:
    """Floating non-intrusive New Year firework toast shown once on first boot."""

    def __init__(self, root, year, scale=1.0, duration_ms=6500):
        self.root = root
        self.year = year
        self.scale = scale
        self.tick = 0
        self.alpha = 0.0
        self.closing = False
        self.job = None

        w = int(round(GR_W * scale))
        h = int(round(GR_H * scale))
        self.font_title = load_font(18 * 2)
        self.font_sub = load_font(10 * 2)

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", 0.0)
        self.win.configure(bg=TRANSPARENT_KEY)
        self.win.attributes("-transparentcolor", TRANSPARENT_KEY)

        self.photo = ImageTk.PhotoImage(self._render())
        lbl = tk.Label(self.win, image=self.photo, bd=0, highlightthickness=0, bg=TRANSPARENT_KEY, cursor="hand2")
        lbl.pack()
        lbl.bind("<Button-1>", lambda e: self.close())

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(0, sw - w - int(round(20 * scale)))
        y = max(0, sh - h - int(round(64 * scale)))
        self.win.geometry(f"{w}x{h}+{x}+{y}")
        self.win.update_idletasks()
        try:
            import win32gui as gui
            hwnd = gui.GetParent(self.win.winfo_id()) or self.win.winfo_id()
            gui.SetWindowLong(hwnd, -20, gui.GetWindowLong(hwnd, -20) | 0x08080080)
        except Exception:
            pass
        self.win.deiconify()
        self.win.lift()
        self.root.after(duration_ms, self.close)
        self._step()

    def _render(self):
        img = greeting_frame(self.year, self.tick, self.font_title, self.font_sub)
        if self.scale != 1.0:
            img = img.resize((int(round(GR_W * self.scale)), int(round(GR_H * self.scale))), Image.LANCZOS)
        return img

    def _step(self):
        self.tick += 1
        target_a = 0.0 if self.closing else 0.96
        self.alpha += (target_a - self.alpha) * 0.16
        try:
            self.win.attributes("-alpha", max(0.0, min(1.0, self.alpha)))
            self.photo.paste(self._render())
        except tk.TclError:
            return
        if self.closing and self.alpha < 0.02:
            self.win.destroy()
            return
        self.job = self.root.after(33, self._step)

    def close(self):
        self.closing = True

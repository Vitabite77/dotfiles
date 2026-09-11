#!/usr/bin/env python3
"""
win-transition-extreme.py
Fullscreen GTK-layer-shell анимация перехода Arch Linux -> Windows.
"Большие эффекты": тряска экрана, глитч-слайсы с цветовым сдвигом,
энергетические разряды между частицами, ударные волны, дождь символов
на фоне, кометные хвосты у частиц, финальная вспышка со звёздными лучами.

Зависимости (Arch):
    sudo pacman -S gtk3 gtk-layer-shell python-gobject

Использование:
    chmod +x win-transition-extreme.py
    ./win-transition-extreme.py

REAL_SWITCH_CMD внизу — ЗАМЕНИ на свою реальную команду переключения
загрузки. Сейчас стоит безопасная dry-run заглушка.
"""

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell

import cairo
import math
import random
import string
import subprocess
import sys
from collections import deque

# ---------------------------------------------------------------------------
# НАСТРОЙКИ
# ---------------------------------------------------------------------------

REAL_SWITCH_CMD = ["bash", "-c",
                    "echo '[DRY-RUN] would run: efibootmgr --bootnext 0004 && systemctl reboot'"]

PARTICLE_COUNT   = 900
TRAIL_LEN        = 5
CODE_COLUMNS     = 46

T_IDLE_END        = 0.9
T_EXPLODE_END     = 3.1
T_CONVERGE_START  = 3.1
T_CONVERGE_END    = 5.6
T_HOLD_END        = 6.6
T_FLASH_END       = 7.5
TOTAL_DURATION    = T_FLASH_END

GLITCH_BURSTS = [(1.05, 1.18), (1.55, 1.64), (2.05, 2.16), (2.55, 2.62),
                 (3.05, 3.20), (4.30, 4.38), (5.55, 5.70)]

BG_COLOR   = (0.015, 0.02, 0.035)
CYAN       = (0.30, 0.95, 1.00)
CYAN_DIM   = (0.10, 0.45, 0.55)
BLUE       = (0.32, 0.55, 1.00)
BLUE_DIM   = (0.15, 0.30, 0.60)
TEXT_GREEN = (0.45, 1.0, 0.65)
WHITE      = (1.0, 1.0, 1.0)
MAGENTA    = (1.0, 0.2, 0.6)

LOG_LINES_FULL = [
    "> INITIATING SYSTEM HANDOFF SEQUENCE",
    "> DECOUPLING KERNEL THREADS .......... OK",
    "> FLUSHING ARCH SUBSYSTEM CACHE ...... OK",
    "> SUSPENDING COMPOSITOR .............. OK",
    "> SYNCING FILESYSTEMS ................ OK",
    "> POWER SURGE DETECTED ............... !!",
    "> WRITING NVRAM BOOT TARGET .......... OK",
    "> REROUTING FIRMWARE BOOTLOADER ...... OK",
    "> HANDSHAKE WITH WINDOWS NUCLEUS ..... OK",
    "> ENGAGING NT KERNEL INIT ............ OK",
    "> TRANSITION SEQUENCE ................ 100%",
]

CODE_CHARS = string.ascii_uppercase + string.digits + "01"


def lerp(a, b, t):
    return a + (b - a) * t


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def in_burst(t, bursts):
    for a, b in bursts:
        if a <= t <= b:
            return True, (t - a) / max(b - a, 0.001)
    return False, 0.0


class Particle:
    __slots__ = ("sx", "sy", "tx", "ty", "ex", "ey", "vx", "vy",
                 "color", "size", "phase_offset", "trail")

    def __init__(self, sx, sy, tx, ty, color):
        self.sx, self.sy = sx, sy
        self.tx, self.ty = tx, ty
        self.ex, self.ey = sx, sy
        ang = random.uniform(0, math.tau)
        spd = random.uniform(90, 340)
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd
        self.color = color
        self.size = random.uniform(1.2, 3.4)
        self.phase_offset = random.uniform(0, 1)
        self.trail = deque(maxlen=TRAIL_LEN)


def sample_triangle_points(cx, cy, half_w, height, n):
    pts = []
    apex = (cx, cy - height / 2)
    base_l = (cx - half_w, cy + height / 2)
    base_r = (cx + half_w, cy + height / 2)
    while len(pts) < n:
        r1, r2 = random.random(), random.random()
        if r1 + r2 > 1:
            r1, r2 = 1 - r1, 1 - r2
        x = apex[0] + r1 * (base_l[0] - apex[0]) + r2 * (base_r[0] - apex[0])
        y = apex[1] + r1 * (base_l[1] - apex[1]) + r2 * (base_r[1] - apex[1])
        if abs(x - cx) < half_w * 0.18 and y > cy - height * 0.05:
            continue
        pts.append((x, y))
    return pts


def sample_windows_points(cx, cy, size, gap, n):
    pts = []
    quad = n // 4
    half = size / 2
    offsets = [(-half - gap / 2, -half - gap / 2),
               (gap / 2, -half - gap / 2),
               (-half - gap / 2, gap / 2),
               (gap / 2, gap / 2)]
    for ox, oy in offsets:
        for _ in range(quad):
            x = cx + ox + random.uniform(0, half)
            y = cy + oy + random.uniform(0, half)
            pts.append((x, y))
    while len(pts) < n:
        ox, oy = random.choice(offsets)
        pts.append((cx + ox + random.uniform(0, half), cy + oy + random.uniform(0, half)))
    return pts


class Shockwave:
    def __init__(self, t0, x, y, color, max_r, life=0.7):
        self.t0, self.x, self.y, self.color, self.max_r, self.life = t0, x, y, color, max_r, life


class CodeColumn:
    __slots__ = ("x", "speed", "offset", "length", "chars")

    def __init__(self, x, w):
        self.x = x
        self.speed = random.uniform(120, 320)
        self.offset = random.uniform(0, 2000)
        self.length = random.randint(6, 16)
        self.chars = [random.choice(CODE_CHARS) for _ in range(self.length)]


class TransitionWindow(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.set_decorated(False)
        self.connect("destroy", Gtk.main_quit)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_exclusive_zone(self, -1)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                     GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        self.area = Gtk.DrawingArea()
        self.add(self.area)
        self.area.connect("draw", self.on_draw)

        self.start = GLib.get_monotonic_time() / 1e6
        self.particles = []
        self.code_cols = []
        self.shockwaves = []
        self.spawned_events = set()
        self.inited = False
        self.log_lines = []
        self.log_index = 0
        self.finished = False

        GLib.timeout_add(16, self.tick)
        GLib.timeout_add(560, self.advance_log)

        self.show_all()

    def init_scene(self, w, h):
        cx, cy = w / 2, h / 2 - 40
        arch_pts = sample_triangle_points(cx, cy, w * 0.10, h * 0.16, PARTICLE_COUNT)
        win_pts = sample_windows_points(cx, cy, h * 0.16, h * 0.02, PARTICLE_COUNT)
        palette = [CYAN, CYAN_DIM, BLUE, BLUE_DIM, MAGENTA]
        for i in range(PARTICLE_COUNT):
            sx, sy = arch_pts[i]
            tx, ty = win_pts[i]
            color = palette[i % len(palette)]
            self.particles.append(Particle(sx, sy, tx, ty, color))

        step = w / CODE_COLUMNS
        for i in range(CODE_COLUMNS):
            self.code_cols.append(CodeColumn(i * step + step / 2, w))

        self.inited = True

    def advance_log(self):
        if self.log_index < len(LOG_LINES_FULL):
            self.log_lines.append(LOG_LINES_FULL[self.log_index])
            self.log_index += 1
            if len(self.log_lines) > 9:
                self.log_lines.pop(0)
            return True
        return False

    def tick(self):
        self.area.queue_draw()
        t = GLib.get_monotonic_time() / 1e6 - self.start
        if t > TOTAL_DURATION and not self.finished:
            self.finished = True
            self.finish()
        return True

    def finish(self):
        try:
            subprocess.Popen(REAL_SWITCH_CMD)
        except Exception as e:
            print(f"switch command failed: {e}", file=sys.stderr)
        GLib.timeout_add(300, lambda: (Gtk.main_quit(), False)[1])

    def maybe_spawn_shockwave(self, key, t, x, y, color, max_r):
        if key not in self.spawned_events:
            self.spawned_events.add(key)
            self.shockwaves.append(Shockwave(t, x, y, color, max_r))

    # -- drawing -------------------------------------------------------

    def on_draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        if w == 0 or h == 0:
            return
        if not self.inited:
            self.init_scene(w, h)

        t = GLib.get_monotonic_time() / 1e6 - self.start
        cx, cy = w / 2, h / 2 - 40

        self.maybe_spawn_shockwave("explode", T_IDLE_END, cx, cy, CYAN, h * 0.55)
        self.maybe_spawn_shockwave("converge", T_CONVERGE_END, cx, cy, BLUE, h * 0.45)
        self.maybe_spawn_shockwave("flash", T_HOLD_END, cx, cy, BLUE, h * 0.7)

        glitching, gprog = in_burst(t, GLITCH_BURSTS)

        cr.save()
        # тряска экрана сильнее во время глитч-всплесков и взрыва
        shake_amt = 0.0
        if glitching:
            shake_amt = 6.0
        elif T_IDLE_END < t < T_EXPLODE_END:
            shake_amt = 1.5
        if shake_amt:
            cr.translate(random.uniform(-shake_amt, shake_amt),
                         random.uniform(-shake_amt, shake_amt))

        if glitching:
            self.render_glitched(cr, w, h, t, gprog)
        else:
            self.render_scene(cr, w, h, t)

        self.draw_shockwaves(cr, w, h, t)
        self.draw_flash_burst(cr, w, h, t, cx, cy)
        cr.restore()

    def render_scene(self, cr, w, h, t):
        self.draw_background(cr, w, h, t)
        self.draw_code_rain(cr, w, h, t)
        self.draw_ring(cr, w, h, t)
        self.draw_lightning(cr, w, h, t)
        self.draw_particles(cr, w, h, t)
        self.draw_label(cr, w, h, t)
        self.draw_log(cr, w, h, t)
        self.draw_progress(cr, w, h, t)

    def render_glitched(self, cr, w, h, t, gprog):
        """Рендерим сцену в offscreen-буфер и режем на полосы со сдвигом
        и цветовым расслоением — эффект датамоша/глитча."""
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        off = cairo.Context(surf)
        self.render_scene(off, w, h, t)

        band_h = random.randint(8, 36)
        y = 0
        while y < h:
            bh = min(band_h, h - y)
            dx = random.choice([-1, 1]) * random.uniform(4, 26) * (0.4 + 0.6 * math.sin(gprog * math.pi))
            tint = random.choice([(1, 0.15, 0.2), (0.15, 0.4, 1.0), None, None])

            cr.save()
            cr.rectangle(0, y, w, bh)
            cr.clip()
            cr.set_source_surface(surf, dx, 0)
            cr.paint()
            if tint:
                cr.set_operator(cairo.OPERATOR_ADD)
                cr.set_source_rgba(*tint, 0.18)
                cr.rectangle(0, y, w, bh)
                cr.fill()
                cr.set_operator(cairo.OPERATOR_OVER)
            cr.restore()
            y += bh
            band_h = random.randint(8, 36)

    def draw_background(self, cr, w, h, t):
        cr.set_source_rgb(*BG_COLOR)
        cr.paint()

        cr.save()
        vanish_x, vanish_y = w / 2, h * 0.42
        cr.set_line_width(1)
        n_lines = 16
        for i in range(n_lines + 1):
            frac = i / n_lines
            x = lerp(0, w, frac)
            alpha = 0.05 + 0.05 * math.sin(t * 0.7 + frac * 6)
            cr.set_source_rgba(*CYAN_DIM, max(0.02, alpha))
            cr.move_to(x, h)
            cr.line_to(vanish_x, vanish_y)
            cr.stroke()
        for j in range(7):
            frac = (j + (t * 0.2) % 1) / 7
            y = lerp(h, vanish_y, frac)
            cr.set_source_rgba(*CYAN_DIM, 0.06)
            cr.move_to(0, y)
            cr.line_to(w, y)
            cr.stroke()
        cr.restore()

        grad = cairo.RadialGradient(w / 2, h / 2, h * 0.18, w / 2, h / 2, h * 0.75)
        grad.add_color_stop_rgba(0, 0, 0, 0, 0)
        grad.add_color_stop_rgba(1, 0, 0, 0, 0.6)
        cr.set_source(grad)
        cr.rectangle(0, 0, w, h)
        cr.fill()

    def draw_code_rain(self, cr, w, h, t):
        cr.save()
        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)
        for col in self.code_cols:
            head_y = ((t * col.speed) + col.offset) % (h + 200) - 100
            for i, ch in enumerate(col.chars):
                y = head_y - i * 16
                if y < -16 or y > h + 16:
                    continue
                fade = max(0.0, 1.0 - i / col.length)
                cr.set_source_rgba(*TEXT_GREEN, 0.10 * fade)
                cr.move_to(col.x, y)
                cr.show_text(ch)
        cr.restore()

    def draw_ring(self, cr, w, h, t):
        cx, cy = w / 2, h / 2 - 40
        radius = h * 0.20
        cr.save()
        cr.set_line_width(2.2)
        for k in range(4):
            ang0 = t * (0.7 + k * 0.3) * (1 if k % 2 == 0 else -1)
            arc_len = math.pi * (0.5 + 0.25 * math.sin(t * 0.9 + k))
            cr.set_source_rgba(*CYAN, 0.40 - k * 0.07)
            cr.arc(cx, cy, radius + k * 20, ang0, ang0 + arc_len)
            cr.stroke()
        cr.restore()

    def draw_lightning(self, cr, w, h, t):
        if not (T_IDLE_END < t < T_EXPLODE_END):
            return
        if random.random() > 0.35:
            return
        cr.save()
        cr.set_line_width(1.4)
        sample = random.sample(self.particles, min(6, len(self.particles)))
        for i in range(0, len(sample) - 1, 2):
            p1, p2 = sample[i], sample[i + 1]
            x1, y1 = p1.ex, p1.ey
            x2, y2 = p2.ex, p2.ey
            segs = 5
            cr.set_source_rgba(*WHITE, 0.25)
            cr.move_to(x1, y1)
            for s in range(1, segs):
                fx = lerp(x1, x2, s / segs) + random.uniform(-12, 12)
                fy = lerp(y1, y2, s / segs) + random.uniform(-12, 12)
                cr.line_to(fx, fy)
            cr.line_to(x2, y2)
            cr.stroke()
        cr.restore()

    def draw_particles(self, cr, w, h, t):
        idle_t = min(t / T_IDLE_END, 1.0) if T_IDLE_END > 0 else 1.0

        for p in self.particles:
            if t <= T_IDLE_END:
                jitter = 1.5 * math.sin(t * 32 + p.phase_offset * 10)
                x = p.sx + jitter
                y = p.sy + jitter * 0.5
                color = CYAN
                alpha = ease_out(idle_t)
            elif t <= T_EXPLODE_END:
                et = (t - T_IDLE_END) / (T_EXPLODE_END - T_IDLE_END)
                ease = ease_out(et)
                x = p.sx + p.vx * ease * 1.4
                y = p.sy + p.vy * ease * 1.4 + (et ** 2) * 55
                p.ex, p.ey = x, y
                color = p.color
                alpha = lerp(1.0, 0.55, ease)
            elif t <= T_CONVERGE_END:
                ct = (t - T_CONVERGE_START) / (T_CONVERGE_END - T_CONVERGE_START)
                ease = ease_in_out(ct)
                x = lerp(p.ex, p.tx, ease)
                y = lerp(p.ey, p.ty, ease)
                color = (lerp(p.color[0], BLUE[0], ease),
                          lerp(p.color[1], BLUE[1], ease),
                          lerp(p.color[2], BLUE[2], ease))
                alpha = lerp(0.55, 0.95, ease)
            else:
                x, y = p.tx, p.ty
                pulse = 0.85 + 0.15 * math.sin(t * 4.5 + p.phase_offset * 6)
                color = BLUE
                alpha = pulse

            p.trail.append((x, y))

            # кометный хвост
            if len(p.trail) > 1:
                for i in range(len(p.trail) - 1):
                    tx0, ty0 = p.trail[i]
                    talpha = alpha * (i / len(p.trail)) * 0.35
                    cr.set_source_rgba(*color, talpha)
                    cr.arc(tx0, ty0, p.size * 0.6, 0, math.tau)
                    cr.fill()

            # мягкое свечение (несколько слоёв)
            cr.set_source_rgba(*color, alpha * 0.12)
            cr.arc(x, y, p.size * 3.2, 0, math.tau)
            cr.fill()

            cr.set_source_rgba(*color, alpha)
            cr.arc(x, y, p.size, 0, math.tau)
            cr.fill()

    def draw_shockwaves(self, cr, w, h, t):
        cr.save()
        for sw in self.shockwaves:
            age = t - sw.t0
            if age < 0 or age > sw.life:
                continue
            prog = ease_out(age / sw.life)
            r = sw.max_r * prog
            alpha = (1 - prog) * 0.6
            cr.set_line_width(3 + 6 * (1 - prog))
            cr.set_source_rgba(*sw.color, alpha)
            cr.arc(sw.x, sw.y, r, 0, math.tau)
            cr.stroke()
        cr.restore()

    def draw_label(self, cr, w, h, t):
        cx = w / 2
        cy = h / 2 - 40 + h * 0.16 + 50

        if t <= T_EXPLODE_END:
            title, subtitle = "ARCH LINUX", "SHUTTING DOWN"
            alpha = 1.0 if t < T_IDLE_END else lerp(1.0, 0.0, (t - T_IDLE_END) / (T_EXPLODE_END - T_IDLE_END))
            color = CYAN
        elif t <= T_HOLD_END:
            ft = (t - T_CONVERGE_START) / (T_HOLD_END - T_CONVERGE_START)
            title, subtitle = "WINDOWS", "BOOTING UP"
            alpha = ease_out(min(ft * 1.4, 1.0))
            color = BLUE
        else:
            title, subtitle = "WINDOWS", "BOOTING UP"
            alpha = 1.0
            color = BLUE

        cr.save()
        cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(36)
        ext = cr.text_extents(title)

        # хроматическая аберрация на заголовке
        glitching, _ = in_burst(t, GLITCH_BURSTS)
        offs = 2.5 if glitching else 0
        if offs:
            cr.set_source_rgba(1, 0.2, 0.3, alpha * 0.6)
            cr.move_to(cx - ext.width / 2 - offs, cy)
            cr.show_text(title)
            cr.set_source_rgba(0.2, 0.6, 1, alpha * 0.6)
            cr.move_to(cx - ext.width / 2 + offs, cy)
            cr.show_text(title)

        cr.set_source_rgba(*color, alpha)
        cr.move_to(cx - ext.width / 2, cy)
        cr.show_text(title)

        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)
        ext2 = cr.text_extents(subtitle)
        cr.set_source_rgba(*color, alpha * 0.7)
        cr.move_to(cx - ext2.width / 2, cy + 26)
        cr.show_text(subtitle)
        cr.restore()

    def draw_log(self, cr, w, h, t):
        if not self.log_lines:
            return
        cr.save()
        x0, y0 = 36, h - 160
        box_w, box_h = 440, 24 * len(self.log_lines) + 16
        cr.set_source_rgba(0, 0, 0, 0.32)
        cr.rectangle(x0 - 12, y0 - 22, box_w, box_h)
        cr.fill()

        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)
        for i, line in enumerate(self.log_lines):
            fade = 1.0 if i >= len(self.log_lines) - 6 else 0.4
            color = MAGENTA if "!!" in line else TEXT_GREEN
            cr.set_source_rgba(*color, fade)
            cr.move_to(x0, y0 + i * 22)
            cr.show_text(line)
        cr.restore()

    def draw_progress(self, cr, w, h, t):
        frac = min(t / T_HOLD_END, 1.0)
        margin = 60
        y = h - 56
        bw = w - margin * 2
        cr.save()
        cr.set_source_rgba(1, 1, 1, 0.08)
        cr.rectangle(margin, y, bw, 5)
        cr.fill()
        cr.set_source_rgba(*CYAN, 0.95)
        cr.rectangle(margin, y, bw * ease_out(frac), 5)
        cr.fill()
        # светящаяся головка бара
        head_x = margin + bw * ease_out(frac)
        cr.set_source_rgba(*WHITE, 0.6)
        cr.arc(head_x, y + 2.5, 5, 0, math.tau)
        cr.fill()

        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)
        pct = f"{int(ease_out(frac) * 100)}%"
        cr.set_source_rgba(1, 1, 1, 0.6)
        cr.move_to(margin + bw - 30, y - 10)
        cr.show_text(pct)
        cr.restore()

    def draw_flash_burst(self, cr, w, h, t, cx, cy):
        """Вместо вспышки — плавное затемнение в чёрный, с лёгким
        остаточным свечением логотипа Windows, угасающим последним."""
        if t <= T_HOLD_END:
            return
        ft = (t - T_HOLD_END) / (T_FLASH_END - T_HOLD_END)
        alpha = ease_in_out(ft)

        cr.set_source_rgba(0, 0, 0, alpha)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # едва заметное синее свечение в центре, угасающее чуть медленнее
        # фона — ощущение, что экран "засыпает", а не обрывается резко
        glow_alpha = (1 - ft) * 0.25
        if glow_alpha > 0.01:
            grad = cairo.RadialGradient(cx, cy, 0, cx, cy, h * 0.25)
            grad.add_color_stop_rgba(0, *BLUE, glow_alpha)
            grad.add_color_stop_rgba(1, *BLUE, 0)
            cr.set_source(grad)
            cr.rectangle(0, 0, w, h)
            cr.fill()


def main():
    win = TransitionWindow()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main()

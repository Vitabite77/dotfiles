#!/usr/bin/env python3
# win-transition-minimal.py
# Минималистичная fullscreen-анимация перехода Arch -> Windows
# с CRT-off эффектом в конце. Запускать ТОЛЬКО из ветки подтверждения
# перехода на Windows. Скрипт блокирующий, завершается сам по окончании.

import gi, math, time, sys, random
gi.require_version('Gtk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
from gi.repository import Gtk, Gdk, GLib
from gi.repository import GtkLayerShell
import cairo

# ---------- настройки ----------
DURATION = 6.15
BG = (0.04, 0.045, 0.06)
FG = (0.92, 0.93, 0.95)
ACCENT = (0.0, 0.47, 0.84)   # Windows blue, поменяй под свою тему

def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4*t*t*t if t < 0.5 else 1 - pow(-2*t + 2, 3) / 2

def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)

def ease_in_cubic(t):
    t = max(0.0, min(1.0, t))
    return t * t * t

def clamp01(t):
    return max(0.0, min(1.0, t))

def lerp(p0, p1, t):
    return (p0[0] + (p1[0]-p0[0])*t, p0[1] + (p1[1]-p0[1])*t)

def split_bezier(t, p0, p1, p2, p3):
    """Де Кастельжо: возвращает контрольные точки под-кривой от p0 до точки при параметре t."""
    p01 = lerp(p0, p1, t)
    p12 = lerp(p1, p2, t)
    p23 = lerp(p2, p3, t)
    p012 = lerp(p01, p12, t)
    p123 = lerp(p12, p23, t)
    p0123 = lerp(p012, p123, t)
    return p0, p01, p012, p0123


class TransitionOverlay(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                     GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, -1)

        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        self.area = Gtk.DrawingArea()
        self.add(self.area)
        self.area.connect('draw', self.on_draw)

        self.start_time = None
        self.snapshot_surface = None  # кадр, "замороженный" для CRT-эффекта
        self.connect('realize', self.on_realize)

    def on_realize(self, *_):
        self.start_time = time.monotonic()
        GLib.timeout_add(16, self.tick)

    def tick(self):
        elapsed = time.monotonic() - self.start_time
        self.area.queue_draw()
        if elapsed >= DURATION:
            Gtk.main_quit()
            return False
        return True

    # ---------- захват кадра для CRT-эффекта ----------
    def capture_snapshot(self, w, h, arch_alpha, win_progress, pulse):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr2 = cairo.Context(surface)
        cr2.set_source_rgb(*BG)
        cr2.paint()
        self.draw_windows_logo(cr2, w/2, h/2, win_progress, pulse)
        self.draw_label(cr2, w, h, 10.0)  # форсируем полную видимость лейбла
        self.snapshot_surface = surface

    def on_draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        cx, cy = w / 2, h / 2
        elapsed = (time.monotonic() - self.start_time) if self.start_time else 0.0

        cr.set_source_rgb(*BG)
        cr.paint()

        # ---------- Stage 0: circle wipe (0.0 - 0.8) ----------
        wipe_t = ease_in_out_cubic(clamp01(elapsed / 0.8))
        max_r = math.hypot(w, h) / 2 + 40
        cr.set_source_rgb(*BG)
        cr.arc(cx, cy, wipe_t * max_r, 0, 2 * math.pi)
        cr.fill()
        if elapsed < 0.8:
            return

        # ---------- Stage 1: Arch silhouette draw (0.8 - 2.2), fade (2.2 - 2.6) ----------
        arch_t = clamp01((elapsed - 0.8) / 1.4)
        arch_alpha = 1.0
        if elapsed > 2.2:
            arch_alpha = clamp01(1.0 - (elapsed - 2.2) / 0.4)
        if arch_alpha > 0 and elapsed < 2.6:
            self.draw_arch_logo(cr, cx, cy, ease_in_out_cubic(arch_t), arch_alpha)

        # ---------- Stage 2: sweep line (2.6 - 3.1) ----------
        if 2.6 <= elapsed < 3.1:
            sweep_t = ease_in_out_cubic((elapsed - 2.6) / 0.5)
            sx = sweep_t * w
            cr.set_source_rgb(*FG)
            cr.set_line_width(3)
            cr.move_to(sx, 0); cr.line_to(sx, h); cr.stroke()
            cr.set_source_rgb(*BG)
            cr.rectangle(0, 0, sx, h); cr.fill()

        # ---------- Stage 3: Windows squares + label (3.1 - 5.1) ----------
        win_progress = clamp01((elapsed - 3.1) / 1.5) if elapsed >= 3.1 else 0.0
        pulse = clamp01((elapsed - 4.6) / 0.5) if elapsed >= 4.6 else 0.0
        if elapsed >= 3.1 and elapsed < 5.1:
            self.draw_windows_logo(cr, cx, cy, win_progress, pulse)
            self.draw_label(cr, w, h, elapsed)

        # ---------- Захват кадра для CRT-эффекта (один раз) ----------
        if elapsed >= 5.1 and self.snapshot_surface is None:
            self.capture_snapshot(w, h, 0.0, 1.0, 1.0)

        # ---------- Stage 4: CRT shutoff (5.1 - 6.15) ----------
        if elapsed >= 5.1:
            self.draw_crt_off(cr, w, h, elapsed)

    # ---------- содержимое ----------
    def draw_arch_logo(self, cr, cx, cy, t, alpha):
        size = 120
        # два "крыла", сходящихся в вершину — без перекладины
        apex = (cx, cy - size * 0.62)
        left_base = (cx - size * 0.52, cy + size * 0.5)
        right_base = (cx + size * 0.52, cy + size * 0.5)
        left_c1 = (cx - size * 0.62, cy - size * 0.05)
        left_c2 = (cx - size * 0.18, cy - size * 0.42)
        right_c1 = (cx + size * 0.62, cy - size * 0.05)
        right_c2 = (cx + size * 0.18, cy - size * 0.42)

        cr.set_source_rgba(*FG, alpha)
        cr.set_line_width(4.5)
        cr.set_line_cap(1)

        half = 0.5
        left_t = clamp01(t / half)
        right_t = clamp01((t - half) / half)

        if left_t > 0:
            p0, c1, c2, p3 = split_bezier(left_t, left_base, left_c1, left_c2, apex)
            cr.move_to(*p0)
            cr.curve_to(*c1, *c2, *p3)
            cr.stroke()
        if right_t > 0:
            p0, c1, c2, p3 = split_bezier(right_t, right_base, right_c1, right_c2, apex)
            cr.move_to(*p0)
            cr.curve_to(*c1, *c2, *p3)
            cr.stroke()

    def draw_windows_logo(self, cr, cx, cy, progress, pulse):
        gap = 6
        sq = 42
        offsets = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
        stagger = 0.18
        pulse_scale = 1.0 + 0.06 * math.sin(pulse * math.pi)

        for i, (ox, oy) in enumerate(offsets):
            local_t = clamp01((progress - i * stagger) / (1.0 - 3 * stagger))
            if local_t <= 0:
                continue
            scale = ease_out_back(local_t) * pulse_scale
            alpha = clamp01(local_t * 1.4)
            tx = cx + ox * (sq / 2 + gap / 2)
            ty = cy + oy * (sq / 2 + gap / 2)
            cr.save()
            cr.translate(tx, ty)
            cr.scale(scale, scale)
            cr.set_source_rgba(*ACCENT, alpha)
            cr.rectangle(-sq / 2, -sq / 2, sq, sq)
            cr.fill()
            cr.restore()

    def draw_label(self, cr, w, h, elapsed):
        t = clamp01((elapsed - 3.6) / 0.6)
        if t <= 0:
            return
        cr.set_source_rgba(*FG, t * 0.85)
        cr.select_font_face("sans-serif", 0, 0)
        cr.set_font_size(20)
        text = "Switching to Windows"
        extents = cr.text_extents(text)
        cr.move_to(w / 2 - extents.width / 2, h / 2 + 110)
        cr.show_text(text)

    # ---------- CRT-off эффект ----------
    def draw_snapshot_scaled(self, cr, w, h, scale_x, scale_y, offset_x=0):
        if self.snapshot_surface is None:
            return
        cr.save()
        cr.translate(w / 2 + offset_x, h / 2)
        cr.scale(max(scale_x, 0.0001), max(scale_y, 0.0001))
        cr.translate(-w / 2, -h / 2)
        cr.set_source_surface(self.snapshot_surface, 0, 0)
        cr.paint()
        cr.restore()

    def draw_glitch_strips(self, cr, w, h, intensity):
        if self.snapshot_surface is None or intensity <= 0:
            return
        strips = 10
        strip_h = h / strips
        for i in range(strips):
            if random.random() < 0.55 * intensity:
                dx = random.uniform(-18, 18) * intensity
                y = i * strip_h
                cr.save()
                cr.rectangle(0, y, w, strip_h)
                cr.clip()
                cr.set_source_surface(self.snapshot_surface, dx, 0)
                cr.paint_with_alpha(0.9)
                cr.restore()

    def draw_crt_off(self, cr, w, h, elapsed):
        t = elapsed - 5.1

        # ---- 5.1 - 5.25: белая вспышка (передержка) ----
        if t < 0.15:
            self.draw_snapshot_scaled(cr, w, h, 1.0, 1.0)
            flash_t = ease_in_out_cubic(t / 0.15)
            cr.set_source_rgba(1, 1, 1, flash_t * 0.85)
            cr.rectangle(0, 0, w, h); cr.fill()
            return

        # ---- 5.25 - 5.65: вертикальное схлопывание + глитч-полосы ----
        if t < 0.55:
            ct = ease_in_cubic((t - 0.15) / 0.4)
            scale_y = max(1.0 - ct, 0.01)
            self.draw_snapshot_scaled(cr, w, h, 1.0, scale_y)
            glitch_intensity = math.sin(min(ct, 1.0) * math.pi)  # пик в середине
            self.draw_glitch_strips(cr, w, h, glitch_intensity)
            # остаточное свечение вспышки в начале фазы
            if t < 0.2:
                cr.set_source_rgba(1, 1, 1, (0.2 - (t - 0.15)) * 2)
                cr.rectangle(0, 0, w, h); cr.fill()
            return

        # ---- 5.65 - 5.95: линия сжимается по горизонтали в точку ----
        if t < 0.85:
            lt = ease_in_cubic((t - 0.55) / 0.3)
            line_w = max((1.0 - lt) * w, 2)
            line_h = 2.5
            # редкий остаточный глитч-дребезг по яркости линии
            flicker = 1.0 if random.random() > 0.15 else 0.5
            cr.set_source_rgba(*FG, 0.9 * flicker)
            cr.rectangle(w/2 - line_w/2, h/2 - line_h/2, line_w, line_h)
            cr.fill()
            # мягкое свечение вокруг линии
            cr.set_source_rgba(*FG, 0.15 * flicker)
            cr.rectangle(w/2 - line_w/2, h/2 - 6, line_w, 12)
            cr.fill()
            return

        # ---- 5.95 - 6.15: последняя точка гаснет ----
        ft = clamp01((t - 0.85) / 0.3)
        dot_r = max(3.0 * (1.0 - ft), 0.0)
        alpha = 1.0 - ft
        if dot_r > 0:
            cr.set_source_rgba(*FG, alpha)
            cr.arc(w/2, h/2, dot_r, 0, 2*math.pi)
            cr.fill()
        # финальный чёрный экран
        cr.set_source_rgba(0, 0, 0, ft)
        cr.rectangle(0, 0, w, h); cr.fill()


def main():
    win = TransitionOverlay()
    win.connect('destroy', Gtk.main_quit)
    win.show_all()
    Gtk.main()
    sys.exit(0)

if __name__ == '__main__':
    main()

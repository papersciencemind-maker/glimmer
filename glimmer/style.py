"""Look of the Glimmer window: macOS-style glass, squircle corners, follows dark/light and the accent colour."""
import json, math, os, subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango

DEFAULT_ACCENT = "#0a84ff"


def squircle(cr, x, y, wd, ht, r, n=3.0, k=1.5, steps=16):
    """Rounded rectangle with continuous (superellipse) corners, same shape as WaveDock and GlassDeck."""
    s = min(r * k, wd / 2.0, ht / 2.0)
    e = 2.0 / n
    pts = []
    for cx, cy, sx, sy, d in ((x + wd - s, y + s, 1, -1, -1), (x + wd - s, y + ht - s, 1, 1, 1),
                              (x + s, y + ht - s, -1, 1, -1), (x + s, y + s, -1, -1, 1)):
        for i in range(steps + 1):
            t = (math.pi / 2) * (i / steps)
            if d < 0:
                t = math.pi / 2 - t
            pts.append((cx + sx * s * math.cos(t) ** e, cy + sy * s * math.sin(t) ** e))
    cr.new_path(); cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()


def is_dark():
    for sch in ("org.x.apps.portal", "org.gnome.desktop.interface"):
        try:
            v = subprocess.run(["gsettings", "get", sch, "color-scheme"], capture_output=True, text=True, timeout=1).stdout
            if "dark" in v:
                return True
            if "light" in v:
                return False
        except Exception:
            pass
    return "dark" in (Gtk.Settings.get_default().props.gtk_theme_name or "").lower()


def accent():
    try:
        a = json.load(open(os.path.expanduser("~/.config/macmint/config.json"))).get("accent")
        if a:
            return a
    except (OSError, ValueError):
        pass
    return DEFAULT_ACCENT


def font_family():
    name = Gtk.Settings.get_default().props.gtk_font_name or "Sans 10"
    fam = Pango.FontDescription.from_string(name).get_family() or "Sans"
    return fam.split(",")[0].strip()


def css(dark, acc, scale=100):
    k = scale / 100.0
    px = lambda n: f"{round(n * k)}px"
    fg, dim = ("#f5f5f7", "rgba(245,245,247,0.55)") if dark else ("#1d1d1f", "rgba(29,29,31,0.55)")
    sel = "rgba(255,255,255,0.12)" if dark else "rgba(0,0,0,0.08)"
    sep = "rgba(255,255,255,0.10)" if dark else "rgba(0,0,0,0.09)"
    return f"""
window.glimmer {{ background: transparent; }}
.glimmer * {{ color: {fg}; font-family: "{font_family()}", "Inter", sans-serif; }}
.glimmer entry {{ background: transparent; border: none; box-shadow: none; outline: none; font-size: {px(24)}; padding: {px(6)} {px(4)}; min-height: {px(40)};
                 caret-color: {acc}; }}
.glimmer entry selection {{ background: {acc}; color: #fff; }}
.glimmer list, .glimmer scrolledwindow, .glimmer viewport {{ background: transparent; }}
/* the selection is painted by the app (squircle, clear of the frame), so the row keeps no background of its own */
.glimmer row {{ padding: {px(8)} {px(22)}; margin: 0; }}
.glimmer row, .glimmer row:hover, .glimmer row:selected, .glimmer row:focus {{ background: transparent; border: none; box-shadow: none; outline: none; }}
.glimmer row:selected * {{ color: #ffffff; }}
.glimmer .title {{ font-size: {px(15)}; font-weight: 500; }}
.glimmer .sub {{ font-size: {px(12)}; color: {dim}; }}
.glimmer row:selected .sub, .glimmer row:selected .kind {{ color: rgba(255,255,255,0.75); }}
.glimmer .kind {{ font-size: {px(12)}; color: {dim}; }}
.glimmer .keycap {{ font-size: {px(11)}; color: {dim}; background: {sel}; border-radius: 6px; padding: 2px 6px; }}
.glimmer row:selected .keycap {{ color: #ffffff; background: rgba(255,255,255,0.22); }}
.glimmer separator {{ background: {sep}; min-height: 1px; }}
.glimmer .empty {{ font-size: {px(14)}; color: {dim}; padding: {px(18)}; }}
"""

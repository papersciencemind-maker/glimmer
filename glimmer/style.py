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


def shadow(cfg):
    """(size, offset, opacity 0..1) of the window shadow, or None. Follows MacMint's window shadow unless set here."""
    mode = cfg.get("shadow", "macmint")
    if mode == "off":
        return None
    size, off, op = cfg["shadow_size"], cfg["shadow_offset"], cfg["shadow_opacity"]
    if mode == "macmint":
        try:   # while MacMint Settings previews a shadow, that wins
            live = os.path.expanduser("~/.config/macmint/shadow-live.json")
            sh = json.load(open(live if os.path.exists(live) else os.path.expanduser("~/.config/macmint/config.json")))
            sh = sh if os.path.exists(live) else (sh.get("shadow") or {})
            if sh.get("enabled", True) is False:
                return None
            size, off, op = sh.get("size", size), sh.get("offset", off), sh.get("opacity", op)
        except (OSError, ValueError):
            pass
    return max(0, int(size)), max(0, int(off)), max(0, min(100, int(op))) / 100.0


def font_family():
    name = Gtk.Settings.get_default().props.gtk_font_name or "Sans 10"
    fam = Pango.FontDescription.from_string(name).get_family() or "Sans"
    return fam.split(",")[0].strip()


def css(dark, acc):
    fg, dim = ("#f5f5f7", "rgba(245,245,247,0.55)") if dark else ("#1d1d1f", "rgba(29,29,31,0.55)")
    sel = "rgba(255,255,255,0.12)" if dark else "rgba(0,0,0,0.08)"
    sep = "rgba(255,255,255,0.10)" if dark else "rgba(0,0,0,0.09)"
    return f"""
window.glimmer {{ background: transparent; }}
.glimmer * {{ color: {fg}; font-family: "{font_family()}", "Inter", sans-serif; }}
.glimmer entry {{ background: transparent; border: none; box-shadow: none; outline: none; font-size: 24px; padding: 6px 4px; min-height: 40px;
                 caret-color: {acc}; }}
.glimmer entry selection {{ background: {acc}; color: #fff; }}
.glimmer list, .glimmer scrolledwindow, .glimmer viewport {{ background: transparent; }}
.glimmer row {{ background: transparent; border-radius: 10px; padding: 7px 10px; margin: 1px 8px; }}
.glimmer row:selected {{ background: {acc}; }}
.glimmer row:selected * {{ color: #ffffff; }}
.glimmer .title {{ font-size: 15px; font-weight: 500; }}
.glimmer .sub {{ font-size: 12px; color: {dim}; }}
.glimmer row:selected .sub, .glimmer row:selected .kind {{ color: rgba(255,255,255,0.75); }}
.glimmer .kind {{ font-size: 12px; color: {dim}; }}
.glimmer separator {{ background: {sep}; min-height: 1px; }}
.glimmer .empty {{ font-size: 14px; color: {dim}; padding: 18px; }}
"""

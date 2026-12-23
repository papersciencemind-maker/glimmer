"""Glimmer: a Spotlight-style launcher. Single instance; `glimmer --toggle` opens or closes it."""
import os, sys, threading

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from . import __version__, config, shortcuts, sources as src, style

APP_ID = "io.github.glimmer.Glimmer"
AUTOSTART = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "autostart", "glimmer.desktop")


def set_autostart(on):
    """The user's entry also overrides a system-wide one, so "off" is written down rather than just deleted."""
    os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
    open(AUTOSTART, "w").write("[Desktop Entry]\nType=Application\nName=Glimmer\nExec=glimmer\nIcon=glimmer\n"
                               f"X-GNOME-Autostart-enabled={'true' if on else 'false'}\nHidden={'false' if on else 'true'}\n"
                               "OnlyShowIn=X-Cinnamon;MATE;XFCE;\n")


class Launcher(Gtk.Window):
    PAD = 6   # room for the border

    def __init__(self, app):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.app = app
        self.cfg = config.load()
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
        self.set_keep_above(True); self.set_resizable(False); self.set_app_paintable(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)   # a DIALOG loses "skip taskbar" and shows in docks
        self.set_title("Glimmer")
        self.get_style_context().add_class("glimmer")
        vis = self.get_screen().get_rgba_visual()
        self.composited = vis is not None and self.get_screen().is_composited()
        if vis is not None:
            self.set_visual(vis)
        self.dark = True; self.accent = style.DEFAULT_ACCENT
        self.prov = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), self.prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self.usage, self.apps, self.files = src.Usage(), src.Apps(), src.Files()
        self.results = []

        outer = self.outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=self.PAD)
        top = Gtk.Box(spacing=10, margin_start=18, margin_end=18, margin_top=8)
        self.glass = Gtk.Image.new_from_icon_name("system-search-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        self.glass.set_pixel_size(round(26 * self.cfg["scale"] / 100)); self.glass.set_opacity(0.55)
        self.entry = Gtk.Entry(hexpand=True)   # no placeholder: GTK shows it as the entry loses focus, which flashed as the bar closed
        self.entry.set_width_chars(34); self.entry.set_has_frame(False)
        top.pack_start(self.glass, False, False, 0); top.pack_start(self.entry, True, True, 0)
        self.sep = Gtk.Separator(margin_top=6, margin_bottom=6)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, activate_on_single_click=True)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        self.scroll.add(self.list)
        self.list.set_margin_bottom(8)   # keep the selection clear of the rounded bottom edge
        self.empty = Gtk.Label(label="No results", xalign=0)
        self.empty.get_style_context().add_class("empty")
        outer.pack_start(top, False, False, 0); outer.pack_start(self.sep, False, False, 0)
        outer.pack_start(self.scroll, False, False, 0); outer.pack_start(self.empty, False, False, 0)
        self.add(outer)
        outer.show_all(); self.sep.hide(); self.scroll.hide(); self.empty.hide()
        self.set_size_request(self.cfg["width"] + 2 * self.PAD, -1)

        self.entry.connect("changed", lambda *_: self._queue())
        self.entry.connect("key-press-event", self._key)
        self.connect("key-press-event", self._key)   # Esc also works when the entry has not got the keyboard focus
        self.entry.connect("activate", lambda *_: self._activate())
        self.list.connect("row-activated", lambda lb, r: self._activate(r))
        # the selection is painted across the whole row: repaint the whole list when it moves (GTK would only
        # refresh the text, leaving pieces of the old highlight behind)
        self.list.connect("row-selected", lambda *_: self.list.queue_draw())
        self.connect("draw", self._draw)
        self.connect("focus-out-event", self._focus_out)
        self._timer = None; self._shown_at = 0; self._sticky = 0
        # live settings: follow the config files while the window is open (MacMint Settings previews through this)
        self._mons = []
        for path in (config.PATH, os.path.expanduser("~/.config/macmint/config.json")):
            try:
                m = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.NONE, None)
                m.connect("changed", lambda *_: GLib.idle_add(self._live_reload)); self._mons.append(m)
            except GLib.Error:
                pass

    # ---- look
    def restyle(self):
        self.accent = style.accent()
        bg = self.cfg["background"]
        self.bg_rgb = (1, 1, 1)
        if bg == "custom":
            try:
                h = self.cfg["bg_color"].lstrip("#"); self.bg_rgb = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
            except ValueError:
                pass
            self.dark = (0.299 * self.bg_rgb[0] + 0.587 * self.bg_rgb[1] + 0.114 * self.bg_rgb[2]) < 0.5
        else:
            self.dark = style.is_dark() if bg == "system" else (bg == "dark")
            self.bg_rgb = (0.14, 0.14, 0.15) if self.dark else (1, 1, 1)
        self.border = None
        if self.cfg["border"] != "none" and self.cfg["border_opacity"] > 0:
            self.border = (self.accent if self.cfg["border"] == "accent" else self.cfg["border_color"], self.cfg["border_opacity"] / 100.0)
        self.PAD = 6   # just room for the border
        self.outer.set_margin_top(self.PAD); self.outer.set_margin_bottom(self.PAD)
        self.outer.set_margin_start(self.PAD); self.outer.set_margin_end(self.PAD)
        self.set_size_request(self.cfg["width"] + 2 * self.PAD, -1)
        self.prov.load_from_data(style.css(self.dark, self.accent, self.cfg["scale"]).encode())
        self.glass.set_pixel_size(round(26 * self.cfg["scale"] / 100))

    def _live_reload(self):
        self.cfg = config.load(); self.restyle()
        self.files.exclude = {"." + e.lower().lstrip(".") for e in self.cfg["exclude_ext"].replace(",", " ").split() if e}
        if self.get_visible():
            self.resize(self.cfg["width"] + 2 * self.PAD, 1); self._frame_extents(); self._reposition(True)
            self._search() if self.entry.get_text() else self._update([])
            self.queue_draw()
        return False

    def _frame_extents(self):
        """Tell the window manager the transparent margin is ours, so it draws no shadow of its own around the window."""
        gw = self.get_window()
        if gw is None:
            return
        try:
            p = self.PAD
            Gdk.property_change(gw, Gdk.Atom.intern("_GTK_FRAME_EXTENTS", False), Gdk.Atom.intern("CARDINAL", False),
                                32, Gdk.PropMode.REPLACE, [p, p, p, p], 4)
        except Exception:
            pass

    def _reposition(self, fresh=False):
        """The window keeps its top-left corner while the list grows or shrinks (only a new opening picks a place)."""
        if not fresh and getattr(self, "_pos", None):
            self.move(*self._pos); return
        disp = Gdk.Display.get_default()
        seat = disp.get_default_seat(); _, x, y = seat.get_pointer().get_position()
        mon = disp.get_monitor_at_point(x, y).get_workarea()
        w = self.cfg["width"] + 2 * self.PAD
        self._pos = (mon.x + (mon.width - w) // 2, mon.y + int(mon.height * self.cfg["top"] / 100) - self.PAD)
        self.move(*self._pos)

    def preview(self):
        """Opened by MacMint Settings while you change a setting: stays up for a few seconds so you can watch it."""
        self._sticky = GLib.get_monotonic_time() + 8_000_000
        if not self.get_visible():
            self.present_at("fi")
        GLib.timeout_add(8200, lambda: (self.hide() if self._sticky and GLib.get_monotonic_time() >= self._sticky else None, False)[1])

    def _draw_row(self, row, cr):
        if row.is_selected():
            h = self.accent.lstrip("#")
            style.squircle(cr, 10, 1, row.get_allocated_width() - 20, row.get_allocated_height() - 2, 12)
            try:
                cr.set_source_rgb(*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
            except ValueError:
                cr.set_source_rgb(0.04, 0.52, 1)
            cr.fill()
        return False

    def _draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        wd, ht, p = self.get_allocated_width(), self.get_allocated_height(), self.PAD
        x, y, gw, gh, r = p, p, wd - 2 * p, ht - 2 * p, 22
        style.squircle(cr, x, y, gw, gh, r)
        cr.set_source_rgba(*self.bg_rgb, self.cfg["bg_opacity"] / 100.0 if self.composited else 1)
        cr.fill_preserve()
        if self.border:
            col, op = self.border
            h = col.lstrip("#"); cr.set_line_width(1.5)
            try:
                cr.set_source_rgba(int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, op)
            except ValueError:
                cr.set_source_rgba(0, 0, 0, op)
            cr.stroke()
        else:
            cr.new_path()
        return False

    # ---- show / hide
    def present_at(self, text=""):
        self.cfg = config.load(); self.restyle()
        self.files.exclude = {"." + e.lower().lstrip(".") for e in self.cfg["exclude_ext"].replace(",", " ").split() if e}
        self.entry.set_text(text)
        if self.cfg["files"]:
            self.files.ensure()
        self.show_all(); self._update([]) if not text else self._search()
        self._frame_extents(); self._reposition(True)
        self._shown_at = GLib.get_monotonic_time()
        self.present_with_time(Gdk.CURRENT_TIME)
        self.entry.grab_focus(); self.entry.select_region(0, -1)
        GLib.timeout_add(250, self._ensure_focus, 0)

    def _ensure_focus(self, tries):
        """Opened from the menu-bar icon the window manager may give the focus elsewhere (the icon's click is still
        in flight): ask again, otherwise Esc and a click outside would never reach us."""
        if self.get_visible() and not self.is_active() and tries < 4:
            self.present_with_time(Gdk.CURRENT_TIME); self.entry.grab_focus()
            GLib.timeout_add(250, self._ensure_focus, tries + 1)
        return False

    def hide_now(self):
        self.hide()

    def _focus_out(self, *_):
        if self._sticky and GLib.get_monotonic_time() < self._sticky:
            return False
        if GLib.get_monotonic_time() - self._shown_at > 300000:
            GLib.timeout_add(80, lambda: (self.hide() if not self.is_active() else None, False)[1])
        return False

    # ---- searching
    def _queue(self):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(35, self._search)

    def _search(self):
        self._timer = None
        raw = self.entry.get_text()
        q = raw.strip().lower()
        res = []
        if raw.startswith(">"):
            c = src.command(raw)
            res = [c] if c else []
        elif q:
            b = src.bang(raw, self.cfg["bangs"])
            if b: res.append(b)
            if self.cfg["calc"]:
                c = src.calc(raw) or src.convert(raw)
                if c: res.append(c)
            res += self.apps.search(q, self.usage)
            if self.cfg["system"]: res += src.system(q)
            if self.cfg["windows"]: res += src.windows(q)
            if self.cfg["files"]: res += self.files.search(q)
            res.sort(key=lambda r: -r.score)
            if self.cfg["web"]:   # always keep the last row for the web search, however many apps match
                res = res[: self.cfg["max_results"] - 1] + [src.web(raw.strip(), self.cfg["engine"])]
        self._update(res[: self.cfg["max_results"]])
        return False

    def _update(self, res):
        self.results = res
        for r in self.list.get_children():
            self.list.remove(r)
        fn = "Fn " if self.cfg["fn_keys"] == "fn" else ""
        for i, r in enumerate(res):
            row = Gtk.ListBoxRow(); row.res = r
            row.connect("draw", self._draw_row)
            b = Gtk.Box(spacing=12)
            ic = Gtk.Image(); ic.set_pixel_size(round(32 * self.cfg["scale"] / 100))
            if isinstance(r.icon, str):
                ic.set_from_icon_name(r.icon, Gtk.IconSize.DIALOG)
            else:
                ic.set_from_gicon(r.icon, Gtk.IconSize.DIALOG)
            ic.set_pixel_size(round(32 * self.cfg["scale"] / 100))
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
            t = Gtk.Label(label=r.title, xalign=0, ellipsize=Pango.EllipsizeMode.END); t.get_style_context().add_class("title")
            v.pack_start(t, False, False, 0)
            if r.subtitle:
                s = Gtk.Label(label=r.subtitle, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE); s.get_style_context().add_class("sub")
                v.pack_start(s, False, False, 0)
            k = Gtk.Label(label=r.kind); k.get_style_context().add_class("kind")
            b.pack_start(ic, False, False, 0); b.pack_start(v, True, True, 0)
            if i < 12:
                cap = Gtk.Label(label=f"{fn}F{i + 1}", width_chars=6 if fn else 3, valign=Gtk.Align.CENTER)
                cap.get_style_context().add_class("keycap"); b.pack_end(cap, False, False, 0)
            b.pack_end(k, False, False, 0)
            row.add(b); self.list.add(row)
        has = bool(res)
        self.sep.set_visible(has or bool(self.entry.get_text().strip()))
        self.scroll.set_visible(has)
        self.empty.set_visible(not has and bool(self.entry.get_text().strip()))
        self.list.show_all()
        if has:
            self.list.select_row(self.list.get_row_at_index(0))
        self.resize(self.cfg["width"] + 2 * self.PAD, 1); self._reposition()

    def _move(self, d):
        rows = self.list.get_children()
        if not rows:
            return
        cur = self.list.get_selected_row()
        i = (rows.index(cur) + d) % len(rows) if cur else 0
        self.list.select_row(rows[i])
        a = rows[i].get_allocation(); adj = self.scroll.get_vadjustment()
        adj.clamp_page(a.y, a.y + a.height)

    def _key(self, w, ev):
        k = ev.keyval; ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if k == Gdk.KEY_Escape:
            if self.entry.get_text():
                self.entry.set_text("")
            else:
                self.hide_now()
            return True
        if k in (Gdk.KEY_Down, Gdk.KEY_Tab) or (ctrl and k == Gdk.KEY_n):
            self._move(1); return True
        if k in (Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab) or (ctrl and k == Gdk.KEY_p):
            self._move(-1); return True
        held = ev.state & (Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.MOD4_MASK)
        fkey = Gdk.KEY_F1 <= k <= Gdk.KEY_F12 and not (ctrl or held)
        if fkey or (ctrl and Gdk.KEY_1 <= k <= Gdk.KEY_9):
            rows = self.list.get_children(); i = k - (Gdk.KEY_F1 if fkey else Gdk.KEY_1)
            if i < len(rows):
                self._activate(rows[i]); return True
        return False

    def _activate(self, row=None):
        row = row or self.list.get_selected_row()
        if not row:
            return
        r = row.res
        self.hide_now()
        if r.copy:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(r.copy, -1)
            return
        if r.key:
            self.usage.hit(r.key)
        if r.run:
            GLib.idle_add(lambda: (r.run(), False)[1])


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None
        self.tray = None
        self._cfg_mon = None
        for long, short, desc in (("toggle", 0, "Open or close Glimmer"), ("show", 0, "Open Glimmer"), ("hide", 0, "Close Glimmer"),
                                  ("version", 0, "Show the version"), ("unbind", 0, "Remove the keyboard shortcut"),
                                  ("preview", 0, "Show Glimmer for a few seconds (used by MacMint Settings)"), ("autostart", 0, "Start Glimmer at login"), ("no-autostart", 0, "Do not start Glimmer at login")):
            self.add_main_option(long, 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE, desc, None)
        self.add_main_option("bind", 0, GLib.OptionFlags.NONE, GLib.OptionArg.STRING, "Set the keyboard shortcut, e.g. <Super>space", "ACCEL")
        self.add_main_option("query", 0, GLib.OptionFlags.NONE, GLib.OptionArg.STRING, "Open with this text typed in", "TEXT")

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        try:
            shortcuts.heal()
        except GLib.Error:
            pass
        self._sync_tray()
        os.makedirs(os.path.dirname(config.PATH), exist_ok=True)
        self._cfg_mon = Gio.File.new_for_path(config.PATH).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._cfg_mon.connect("changed", lambda *_: self._sync_tray())

    def _sync_tray(self):
        """A menu-bar icon that shows Glimmer is running (config "tray")."""
        want = config.load()["tray"]
        if self.tray is None:
            if not want:
                return
            try:
                gi.require_version("XApp", "1.0")
                from gi.repository import XApp
            except (ImportError, ValueError):
                return
            self.tray = XApp.StatusIcon()
            self.tray.set_name("glimmer")
            self.tray.set_icon_name("system-search-symbolic")
            self.tray.set_tooltip_text("Glimmer Search")
            self.tray.connect("activate", lambda *_: GLib.timeout_add(120, lambda: (self._win().present_at(), False)[1]))
            menu = Gtk.Menu()
            for text, cb in (("Open Glimmer", lambda *_: self._win().present_at()), ("Quit Glimmer", lambda *_: self.quit())):
                item = Gtk.MenuItem(label=text); item.connect("activate", cb); menu.append(item)
            menu.show_all()
            self.tray.set_secondary_menu(menu)
        self.tray.set_visible(want)

    def _win(self):
        if self.win is None:
            self.win = Launcher(self)
        return self.win

    def do_command_line(self, cl):
        o = cl.get_options_dict().end().unpack()
        if "version" in o:
            cl.print_literal(f"glimmer {__version__}\n"); return 0
        if "bind" in o:
            accel = o["bind"] or config.load()["shortcut"]
            ok, why = shortcuts.bind(accel)
            cl.print_literal(f"shortcut {accel} set\n" if ok else f"shortcut {accel} is already used by: {why}\n"); return 0 if ok else 1
        if "unbind" in o:
            shortcuts.unbind(); cl.print_literal("shortcut removed\n"); return 0
        if "autostart" in o or "no-autostart" in o:
            set_autostart("autostart" in o)
            return 0
        w = self._win()
        if "preview" in o:
            w.preview()
        elif "hide" in o:
            w._sticky = 0; w.hide_now()
        elif "query" in o:
            w.present_at(o["query"])
        elif "show" in o or "toggle" in o or cl.get_arguments()[1:] == [] and False:
            if "toggle" in o and w.get_visible():
                w.hide_now()
            else:
                w.present_at()
        # plain `glimmer` just keeps running in the background
        return 0


def cli(argv):
    """Options that only touch settings: handled here so they never leave a background process behind."""
    args = argv[1:]
    if "--version" in args:
        print(f"glimmer {__version__}"); return 0
    if "--bind" in args:
        i = args.index("--bind")
        accel = args[i + 1] if i + 1 < len(args) else config.load()["shortcut"]
        ok, why = shortcuts.bind(accel)
        print(f"shortcut {accel} set" if ok else f"shortcut {accel} is already used by: {why}"); return 0 if ok else 1
    if "--shortcut" in args:
        b = shortcuts.bound(); print(b[0] if b else ""); return 0
    if "--unbind" in args:
        shortcuts.unbind(); print("shortcut removed"); return 0
    if "--autostart" in args or "--no-autostart" in args:
        set_autostart("--autostart" in args)
        return 0
    return None


def main():
    r = cli(sys.argv)
    if r is not None:
        return r
    return App().run(sys.argv)

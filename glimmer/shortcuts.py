"""One ordinary Cinnamon custom shortcut that runs `glimmer --toggle` (editable in System Settings > Keyboard)."""
import re

import gi
from gi.repository import Gio

BASE = "org.cinnamon.desktop.keybindings"
PATH = "/org/cinnamon/desktop/keybindings/custom-keybindings/"
ID = "glimmer"


def _custom():
    return Gio.Settings.new_with_path(BASE + ".custom-keybinding", f"{PATH}{ID}/")


def bound():
    try:
        return list(_custom().get_strv("binding"))
    except Exception:
        return []


def conflicts(accel):
    """Names of existing shortcuts already using this combination (so we never steal one)."""
    out = []
    src = Gio.SettingsSchemaSource.get_default()
    for sch in (BASE, BASE + ".wm", BASE + ".media-keys", "org.cinnamon.muffin.keybindings"):
        s = src.lookup(sch, True)
        if not s:
            continue
        st = Gio.Settings.new(sch)
        for k in s.list_keys():
            v = st.get_value(k)
            if v.get_type_string() == "as" and accel in list(v.unpack()):
                out.append(f"{sch.rsplit('.', 1)[-1]}/{k}")
    cl = Gio.Settings.new(BASE)
    for cid in cl.get_strv("custom-list"):
        if cid != ID:
            try:
                c = Gio.Settings.new_with_path(BASE + ".custom-keybinding", f"{PATH}{cid}/")
                if accel in c.get_strv("binding"):
                    out.append("custom/" + c.get_string("name"))
            except Exception:
                pass
    return out


MODS = {"Super_L": "Super", "Super_R": "Super", "Alt_L": "Alt", "Alt_R": "Alt",
        "Control_L": "Primary", "Control_R": "Primary", "Shift_L": "Shift", "Shift_R": "Shift"}
KEYS = {"Super": "Super_L", "Alt": "Alt_L", "Primary": "Control_L", "Control": "Control_L", "Shift": "Shift_L"}


def variants(accel):
    """A shortcut made of two modifiers only (Alt+Super) is bound both ways round: Cinnamon sees which key went
    down last, and people press them in either order."""
    m = re.fullmatch(r"<(\w+)>(\w+)", accel)
    if m and m.group(2) in MODS and m.group(1) in KEYS:
        other = f"<{MODS[m.group(2)]}>{KEYS[m.group(1)]}"
        if other != accel:
            return [accel, other]
    return [accel]


def heal():
    """Add the other order to a modifier-only shortcut set by an older version."""
    cur = bound()
    if len(cur) == 1 and len(variants(cur[0])) == 2 and not conflicts(variants(cur[0])[1]):
        _custom().set_strv("binding", variants(cur[0]))
        cl = Gio.Settings.new(BASE)
        ids = list(cl.get_strv("custom-list"))
        cl.set_strv("custom-list", [x for x in ids if x != ID]); cl.set_strv("custom-list", ids)   # make Cinnamon read it
        Gio.Settings.sync()


def bind(accel):
    keys = variants(accel)
    bad = [b for k in keys for b in conflicts(k)]
    if bad:
        return False, ", ".join(bad)
    c = _custom()
    c.set_string("name", "Glimmer"); c.set_string("command", "glimmer --toggle"); c.set_strv("binding", keys)
    cl = Gio.Settings.new(BASE)
    cur = list(cl.get_strv("custom-list"))
    # take it out and put it back: Cinnamon re-reads a shortcut only when the list changes
    cl.set_strv("custom-list", [x for x in cur if x != ID])
    Gio.Settings.sync()
    cl.set_strv("custom-list", [x for x in cur if x != ID] + [ID])
    Gio.Settings.sync()
    return True, ""


def unbind():
    cl = Gio.Settings.new(BASE)
    cl.set_strv("custom-list", [x for x in cl.get_strv("custom-list") if x != ID])
    _custom().reset("binding")
    Gio.Settings.sync()

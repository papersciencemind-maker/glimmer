"""One ordinary Cinnamon custom shortcut that runs `glimmer --toggle` (editable in System Settings > Keyboard)."""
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


def bind(accel):
    bad = conflicts(accel)
    if bad:
        return False, ", ".join(bad)
    c = _custom()
    c.set_string("name", "Glimmer"); c.set_string("command", "glimmer --toggle"); c.set_strv("binding", [accel])
    cl = Gio.Settings.new(BASE)
    cur = list(cl.get_strv("custom-list"))
    if ID not in cur:
        cl.set_strv("custom-list", cur + [ID])
    Gio.Settings.sync()
    return True, ""


def unbind():
    cl = Gio.Settings.new(BASE)
    cl.set_strv("custom-list", [x for x in cl.get_strv("custom-list") if x != ID])
    _custom().reset("binding")
    Gio.Settings.sync()

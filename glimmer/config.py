import json, os

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "glimmer", "config.json")
DEFAULTS = {"files": True, "windows": True, "system": True, "web": True, "calc": True, "max_results": 8,
            "engine": "https://duckduckgo.com/?q={q}", "shortcut": "<Super>space", "width": 680,
            "background": "white", "bg_color": "#ffffff", "bg_opacity": 97, "border": "accent", "border_color": "#0a84ff", "border_opacity": 60,
            "shadow": "macmint", "shadow_size": 5, "shadow_offset": 3, "shadow_opacity": 20, "exclude_ext": "log tmp pyc o bak swp"}


def load():
    c = dict(DEFAULTS)
    try:
        c.update({k: v for k, v in json.load(open(PATH)).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if not str(c["engine"]).startswith("https://") or "{q}" not in c["engine"]:
        c["engine"] = DEFAULTS["engine"]
    if c["background"] not in ("white", "system", "dark", "custom"):
        c["background"] = "white"
    if c["border"] not in ("accent", "custom", "none"):
        c["border"] = "accent"
    c["bg_opacity"] = max(10, min(100, int(c["bg_opacity"])))
    c["border_opacity"] = max(0, min(100, int(c["border_opacity"])))
    if c["shadow"] not in ("macmint", "custom", "off"):
        c["shadow"] = "macmint"
    c["max_results"] = max(3, min(12, int(c["max_results"])))
    return c


def save(c):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(c, open(PATH, "w"), indent=2)

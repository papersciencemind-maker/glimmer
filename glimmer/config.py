import json, os

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "glimmer", "config.json")
DEFAULTS = {"files": True, "windows": True, "system": True, "web": True, "calc": True, "max_results": 8,
            "engine": "https://duckduckgo.com/?q={q}", "shortcut": "<Super>space", "width": 680}


def load():
    c = dict(DEFAULTS)
    try:
        c.update({k: v for k, v in json.load(open(PATH)).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if not str(c["engine"]).startswith("https://") or "{q}" not in c["engine"]:
        c["engine"] = DEFAULTS["engine"]
    c["max_results"] = max(3, min(12, int(c["max_results"])))
    return c


def save(c):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(c, open(PATH, "w"), indent=2)

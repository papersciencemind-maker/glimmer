import json, os

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "glimmer", "config.json")
DEFAULTS = {"files": True, "windows": True, "system": True, "web": True, "calc": True, "max_results": 8,
            "engine": "https://duckduckgo.com/?q={q}", "shortcut": "<Super>space", "width": 680,
            "background": "white", "bg_color": "#ffffff", "bg_opacity": 97, "border": "accent", "border_color": "#0a84ff", "border_opacity": 60,
            "exclude_ext": "log tmp pyc o bak swp", "tray": True, "fn_keys": "plain", "scale": 100, "top": 28, "bangs": {}}

# "yt cats" searches YouTube for cats: a short keyword, a space, then what to look for
BANGS = {
    "yt": ("YouTube", "https://www.youtube.com/results?search_query={q}"),
    "fb": ("Facebook", "https://www.facebook.com/search/top?q={q}"),
    "g": ("Google", "https://www.google.com/search?q={q}"),
    "gg": ("Google", "https://www.google.com/search?q={q}"),
    "gm": ("Google Maps", "https://www.google.com/maps/search/{q}"),
    "gi": ("Google Images", "https://www.google.com/search?tbm=isch&q={q}"),
    "ddg": ("DuckDuckGo", "https://duckduckgo.com/?q={q}"),
    "bing": ("Bing", "https://www.bing.com/search?q={q}"),
    "wiki": ("Wikipedia", "https://en.wikipedia.org/w/index.php?search={q}"),
    "wk": ("Wikipedia", "https://en.wikipedia.org/w/index.php?search={q}"),
    "wvi": ("Wikipedia (Tiếng Việt)", "https://vi.wikipedia.org/w/index.php?search={q}"),
    "gh": ("GitHub", "https://github.com/search?q={q}"),
    "so": ("Stack Overflow", "https://stackoverflow.com/search?q={q}"),
    "x": ("X", "https://x.com/search?q={q}"),
    "tw": ("X", "https://x.com/search?q={q}"),
    "ig": ("Instagram", "https://www.instagram.com/explore/search/keyword/?q={q}"),
    "tt": ("TikTok", "https://www.tiktok.com/search?q={q}"),
    "rd": ("Reddit", "https://www.reddit.com/search/?q={q}"),
    "li": ("LinkedIn", "https://www.linkedin.com/search/results/all/?keywords={q}"),
    "az": ("Amazon", "https://www.amazon.com/s?k={q}"),
    "sp": ("Shopee", "https://shopee.vn/search?keyword={q}"),
    "mp": ("Spotify", "https://open.spotify.com/search/{q}"),
    "tr": ("Google Translate", "https://translate.google.com/?sl=auto&tl=vi&text={q}&op=translate"),
    "map": ("Google Maps", "https://www.google.com/maps/search/{q}"),
}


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
    if c["fn_keys"] not in ("fn", "plain"):
        c["fn_keys"] = "plain"
    b = dict(BANGS)    # your own keywords in config.json: "bangs": {"nf": ["Netflix", "https://www.netflix.com/search?q={q}"]}; null / "" removes one
    if isinstance(c["bangs"], dict):
        for k, v in c["bangs"].items():
            k = str(k).strip().lower()
            if not k or " " in k:
                continue
            if isinstance(v, str):
                v = (v.split("/")[2] if v.count("/") >= 2 else v, v)
            if isinstance(v, (list, tuple)) and len(v) == 2 and str(v[1]).startswith("https://") and "{q}" in str(v[1]):
                b[k] = (str(v[0]), str(v[1]))
            else:
                b.pop(k, None)
    c["bangs"] = b
    c["bg_opacity"] = max(10, min(100, int(c["bg_opacity"])))
    c["border_opacity"] = max(0, min(100, int(c["border_opacity"])))
    c["max_results"] = max(3, min(12, int(c["max_results"])))
    try:
        c["top"] = max(8, min(50, int(c["top"])))   # where the bar opens: % of the screen height from the top
    except (TypeError, ValueError):
        c["top"] = 28
    try:
        c["scale"] = max(80, min(160, int(c["scale"])))   # size of the search bar text, icons and rows, in percent
    except (TypeError, ValueError):
        c["scale"] = 100
    return c


def save(c):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(c, open(PATH, "w"), indent=2)

"""Where Glimmer's results come from: apps, calculator, windows, files, system actions, web."""
import ast, difflib, json, math, operator, os, re, shutil, subprocess, threading, time
import urllib.request
from urllib.parse import quote_plus

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib

from . import units

DATA = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "glimmer")
USAGE = os.path.join(DATA, "usage.json")


class Result:
    __slots__ = ("title", "subtitle", "icon", "kind", "run", "score", "key", "copy")

    def __init__(self, title, subtitle="", icon="application-x-executable", kind="", run=None, score=0, key=None, copy=None):
        self.title, self.subtitle, self.icon, self.kind, self.run, self.score, self.key, self.copy = \
            title, subtitle, icon, kind, run, score, key, copy


def spawn(argv):
    try:
        subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


# ------------------------------------------------------------------ frecency
class Usage:
    def __init__(self):
        try:
            self.d = json.load(open(USAGE))
        except (OSError, ValueError):
            self.d = {}

    def bonus(self, key):
        n, last = self.d.get(key, (0, 0))
        if not n:
            return 0
        age_days = (time.time() - last) / 86400
        return min(40, 12 * math.log1p(n)) * (0.5 ** (age_days / 14))

    def hit(self, key):
        n, _ = self.d.get(key, (0, 0))
        self.d[key] = (n + 1, time.time())
        try:
            os.makedirs(DATA, exist_ok=True)
            json.dump(self.d, open(USAGE, "w"))
        except OSError:
            pass


# ------------------------------------------------------------------ matching
def match_score(q, text):
    """0 = no match. Prefix > word start > substring > letters in order."""
    t = text.lower()
    if not q or not t:
        return 0
    if t == q:
        return 100
    if t.startswith(q):
        return 90 - min(len(t) - len(q), 30) * 0.3
    if re.search(r"(^|[\s\-_.])" + re.escape(q), t):
        return 70
    if q in t:
        return 50
    it = iter(t)
    if len(q) >= 2 and all(c in it for c in q):
        return 25
    return 0


# ------------------------------------------------------------------ typos and related words
def fuzzy(q, word):
    """0..1: how close a (possibly mistyped) query is to a word, or to the start of it."""
    if len(q) < 4 or not word or q[0] != word[0]:      # typos rarely hit the first letter; this keeps noise out
        return 0
    need = 0.75 if len(q) == 4 else 0.8
    best = 0
    for t in {word, word[:len(q)], word[:len(q) + 1]}:
        sm = difflib.SequenceMatcher(None, q, t)
        if sm.real_quick_ratio() >= need and sm.quick_ratio() >= need:
            best = max(best, sm.ratio())
    return best if best >= need else 0


# what you might type for what you want -> the desktop-entry categories of such apps
CONCEPTS = [
    ("image images photo photos picture pictures pic pics photograph draw drawing paint anh hinh ảnh hình",
     {"graphics", "photography", "rastergraphics", "vectorgraphics", "2dgraphics", "3dgraphics", "imageprocessing", "scanning", "ocr"}),
    ("music song songs audio sound mp3 nhac nhạc", {"audio", "music", "midi", "mixer", "audiovideoediting", "player"}),
    ("video videos movie movies film phim stream", {"video", "tv", "videoconference", "player"}),
    ("browser web internet website mang", {"webbrowser", "network"}),
    ("mail email gmail", {"email"}),
    ("chat message messenger messaging irc", {"instantmessaging", "chat", "ircclient", "videoconference"}),
    ("text editor notepad notes note write writing", {"texteditor"}),
    ("code coding develop developer programming ide debug", {"development", "ide", "debugger", "texteditor"}),
    ("document documents office word excel spreadsheet presentation slides pdf", {"office", "wordprocessor", "spreadsheet", "presentation", "viewer"}),
    ("game games play", {"game"}),
    ("settings setting config preferences system", {"settings", "system", "desktopsettings", "hardwaresettings"}),
    ("monitor disk task performance", {"monitor", "filesystem", "system"}),
    ("file files folder explorer manager", {"filemanager", "filesystem"}),
    ("terminal console shell cmd command", {"terminalemulator"}),
    ("download torrent", {"filetransfer", "p2p"}),
    ("screenshot capture record recorder", {"screencapture", "recorder"}),
    ("calculator calc math", {"calculator"}),
]
CONCEPTS = [(k.split(), c) for k, c in CONCEPTS]


def concept_cats(q):
    out = set()
    for keys, cats in CONCEPTS:
        for k in keys:
            if (len(q) >= 3 and k.startswith(q)) or q == k or fuzzy(q, k):
                out |= cats; break
    return out


# ------------------------------------------------------------------ apps
class Apps:
    def __init__(self):
        self.apps = []
        self.reload()
        try:
            self.mon = Gio.AppInfoMonitor.get()
            self.mon.connect("changed", lambda *_: self.reload())
        except Exception:
            pass

    def reload(self):
        out = []
        for a in Gio.AppInfo.get_all():
            if not a.should_show():
                # GNOME Terminal is marked "GNOME only" but works (and is in the menu) on Cinnamon: keep terminals
                if not (isinstance(a, Gio.DesktopAppInfo) and not a.get_nodisplay() and "TerminalEmulator" in (a.get_categories() or "")):
                    continue
            kw = " ".join(a.get_keywords() or []) if hasattr(a, "get_keywords") else ""
            gen = a.get_generic_name() if hasattr(a, "get_generic_name") else ""
            cats = set((a.get_categories() or "").lower().strip(";").split(";")) if isinstance(a, Gio.DesktopAppInfo) else set()
            desc = set(re.findall(r"[^\W_]{3,}", ((a.get_description() or "") + " " + (gen or "") + " " + kw).lower()))
            out.append((a, a.get_display_name() or "", (gen or "") + " " + kw, (a.get_executable() or ""), cats, desc))
        self.apps = out

    def search(self, q, usage):
        res = []
        want = concept_cats(q)
        for a, name, extra, exe, cats, desc in self.apps:
            s = match_score(q, name)
            if not s:
                s = max(match_score(q, extra) * 0.5, match_score(q, os.path.basename(exe)) * 0.6)
            if not s and len(q) >= 3 and q in desc:
                s = 32                                        # mentioned in its description
            if not s and want & cats:
                s = 30                                        # the kind of app you describe (image -> viewers, editors)
            if s < 30:                                        # a typo: "firefx", "calulator", "terminl"
                words = re.findall(r"[^\W_]+", name.lower()) + [os.path.basename(exe).lower()]
                f = max((fuzzy(q, w) for w in words), default=0)
                s = max(s, 20 + 40 * f if f else 0)
            if not s:
                continue
            key = "app:" + (a.get_id() or name)
            res.append(Result(name, (a.get_description() or "").strip()[:90], a.get_icon() or "application-x-executable", "Application",
                              run=lambda a=a: a.launch([], None), score=s + usage.bonus(key), key=key))
        return res


# ------------------------------------------------------------------ calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.FloorDiv: operator.floordiv}
_NAMES = {"pi": math.pi, "e": math.e, "tau": math.tau}
_FUNCS = {n: getattr(math, n) for n in ("sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "log", "log2", "log10", "exp", "floor", "ceil", "fabs", "radians", "degrees")}
_FUNCS["abs"] = abs; _FUNCS["round"] = round


def _eval(n):
    if isinstance(n, ast.Expression):
        return _eval(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        a, b = _eval(n.left), _eval(n.right)
        if isinstance(n.op, ast.Pow) and abs(b) > 1000:
            raise ValueError("too big")
        return _OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_eval(n.operand))
    if isinstance(n, ast.Name) and n.id in _NAMES:
        return _NAMES[n.id]
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
        return _FUNCS[n.func.id](*[_eval(x) for x in n.args])
    raise ValueError("unsupported")


def calc(q):
    t = q.strip().replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", ".")
    t = re.sub(r"(\d)\s*%\s*of\s*(\d)", r"\1/100*\2", t)
    if not re.search(r"\d", t) or not re.search(r"[-+*/%()]|\bsqrt\b|\bsin\b|\bcos\b|\blog\b", t):
        return None
    if re.fullmatch(r"[\d.\s]+", t):
        return None
    try:
        v = _eval(ast.parse(t, mode="eval"))
    except Exception:
        return None
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        v = round(v, 10); v = int(v) if v == int(v) and abs(v) < 1e15 else v
    s = str(v)
    return Result(s, q.strip() + " =", "accessories-calculator", "Calculator", score=200, key="calc", copy=s)


def convert(q):
    r = units.convert(q)
    if not r:
        return None
    value, unit, source = r
    return Result(f"{value} {unit}", source + " =", "accessories-calculator", "Convert", score=200, key="calc", copy=value)


# ------------------------------------------------------------------ windows
def windows(q):
    if not shutil.which("wmctrl"):
        return []
    try:
        out = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, timeout=1).stdout
    except Exception:
        return []
    res = []
    for ln in out.splitlines():
        p = ln.split(None, 3)
        if len(p) < 4 or p[1] == "-1":
            continue
        title = p[3].split(None, 1)[1] if len(p[3].split(None, 1)) > 1 and p[3].split()[0] == os.uname().nodename else p[3]
        s = match_score(q, title)
        if s:
            res.append(Result(title[:80], "Switch to window", "preferences-system-windows", "Window",
                              run=lambda i=p[0]: spawn(["wmctrl", "-ia", i]), score=s + 5, key="win:" + title))
    return res


# ------------------------------------------------------------------ files
class Files:
    SKIP = {"node_modules", "__pycache__", "venv", ".venv", "site-packages"}
    exclude = set()

    def __init__(self):
        self.items, self.built, self.busy = [], 0, False

    def ensure(self):
        if self.busy or time.time() - self.built < 900:
            return
        self.busy = True
        threading.Thread(target=self._walk, daemon=True).start()

    def _walk(self):
        out, home = [], os.path.expanduser("~")
        for root, dirs, files in os.walk(home):
            depth = root[len(home):].count(os.sep)
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in self.SKIP]
            if depth >= 5:
                dirs[:] = []
            for n in files + dirs:
                if not n.startswith("."):
                    out.append((n, n.lower(), os.path.join(root, n)))
            if len(out) > 300000:
                break
        self.items, self.built, self.busy = out, time.time(), False

    def search(self, q, limit=6):
        if len(q) < 2:
            return []
        self.ensure()
        res = []
        for n, low, path in self.items:
            if q in low and os.path.splitext(low)[1] not in self.exclude:
                s = 40 if low.startswith(q) else 30
                res.append((s - len(low) * 0.05, n, path))
        res.sort(key=lambda r: -r[0])
        home = os.path.expanduser("~")
        out = []
        for s, n, path in res[:limit]:
            isdir = os.path.isdir(path)
            ic = "folder" if isdir else (Gio.content_type_get_icon(Gio.content_type_guess(path, None)[0]) or "text-x-generic")
            out.append(Result(n, "~" + path[len(home):], ic, "Folder" if isdir else "File",
                              run=lambda p=path: spawn(["xdg-open", p]), score=s, key="file:" + path))
        return out


# ------------------------------------------------------------------ system actions
def system_actions():
    gs = lambda *a: subprocess.run(["gsettings", *a], capture_output=True, text=True).stdout.strip()

    def toggle_dark():
        dark = "dark" in gs("get", "org.gnome.desktop.interface", "color-scheme")
        new = "prefer-light" if dark else "prefer-dark"
        for sch in ("org.gnome.desktop.interface", "org.x.apps.portal"):
            subprocess.run(["gsettings", "set", sch, "color-scheme", new], capture_output=True)
        if shutil.which("macmint-apply"):
            spawn(["macmint-apply", "--quiet", "--light" if dark else "--dark"])
    A = [
        ("Lock Screen", "lock screensaver", "system-lock-screen", lambda: spawn(["cinnamon-screensaver-command", "-l"])),
        ("Sleep", "suspend", "system-suspend", lambda: spawn(["systemctl", "suspend"])),
        ("Log Out…", "logout sign out", "system-log-out", lambda: spawn(["cinnamon-session-quit", "--logout"])),
        ("Restart…", "reboot", "system-reboot", lambda: spawn(["cinnamon-session-quit", "--reboot"])),
        ("Shut Down…", "power off", "system-shutdown", lambda: spawn(["cinnamon-session-quit", "--power-off"])),
        ("Toggle Dark Mode", "appearance theme light", "weather-clear-night-symbolic", toggle_dark),
        ("System Settings", "preferences control panel", "preferences-system", lambda: spawn(["cinnamon-settings"])),
    ]
    return A


def system(q):
    res = []
    for title, kw, icon, run in system_actions():
        s = max(match_score(q, title), match_score(q, kw) * 0.6)
        if s:
            res.append(Result(title, "System", icon, "Action", run=run, score=s + 3, key="sys:" + title))
    return res


# ------------------------------------------------------------------ web / command
_fetching = set()


def engine_icon(host):
    """The search engine's own logo: from an installed icon theme, else its site icon (downloaded once and kept)."""
    parts = host.split(".")
    name = parts[-2] if len(parts) > 1 else host          # duckduckgo.com, www.google.com, search.brave.com
    from gi.repository import Gtk
    if Gtk.IconTheme.get_default().has_icon(name):
        return name
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "glimmer", f"site-{host}.ico")
    for path in (f"/usr/share/icons/Papirus/48x48/apps/{name}.svg", cache):
        if os.path.isfile(path):
            return Gio.FileIcon.new(Gio.File.new_for_path(path))
    if host not in _fetching:
        _fetching.add(host)
        threading.Thread(target=_fetch_icon, args=(host, cache), daemon=True).start()
    return "web-browser"


def _fetch_icon(host, cache):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{host}/favicon.ico", headers={"User-Agent": "Glimmer"}), timeout=8) as r:
            data = r.read(500_000)
        from gi.repository import GdkPixbuf
        loader = GdkPixbuf.PixbufLoader(); loader.write(data); loader.close()      # only keep a real picture
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        open(cache, "wb").write(data)
    except Exception:
        pass                                                                        # offline: try again next start


def web(q, engine):
    url = engine.replace("{q}", quote_plus(q))
    host = url.split("/")[2]
    name = {"duckduckgo": "DuckDuckGo", "google": "Google", "bing": "Bing", "brave": "Brave"}.get(host.split(".")[-2], host)
    return Result(f"Search {name} for “{q}”", host, engine_icon(url.split("/")[2]), "Web", run=lambda: spawn(["xdg-open", url]), score=1, key="web")


def bang(raw, bangs):
    """"yt cats": a keyword, a space, then the text: search that site directly."""
    key, _, rest = raw.lstrip().partition(" ")
    rest = rest.strip()
    site = bangs.get(key.lower())
    if not site or not rest:
        return None
    name, tpl = site
    url = tpl.replace("{q}", quote_plus(rest))
    host = url.split("/")[2]
    return Result(f"Search {name} for “{rest}”", host, engine_icon(host), "Web", run=lambda: spawn(["xdg-open", url]),
                  score=250, key="bang:" + key.lower())


def command(q):
    cmd = q[1:].strip()
    if not cmd:
        return None
    term = shutil.which("x-terminal-emulator") or shutil.which("gnome-terminal") or "xterm"
    return Result(f"Run “{cmd}” in a terminal", "Shell command", "utilities-terminal", "Command",
                  run=lambda: spawn([term, "-e", "bash", "-c", cmd + '; echo; read -n1 -r -p "Press any key to close"']), score=300)

"""Unit conversion: "10 km", "72 f to c", "5 cm in inch", "100 km/h sang mph"."""
import re

# kind: {unit shown: (size in the kind's base unit, other spellings)}
_TABLE = {
    "length": {"mm": (0.001, ""), "cm": (0.01, ""), "dm": (0.1, ""), "m": (1, "meter meters metre mét"), "km": (1000, "kilometer kilometers"),
               "inch": (0.0254, 'in inches "'), "ft": (0.3048, "foot feet"), "yd": (0.9144, "yard yards"),
               "mile": (1609.344, "mi miles dặm"), "nmi": (1852, "hải_lý")},
    "mass": {"mg": (0.001, ""), "g": (1, "gr gram grams"), "lạng": (100, "lang"), "kg": (1000, "kgs kilo"), "tấn": (1e6, "t ton tons tonne tan"),
             "oz": (28.349523125, "ounce ounces"), "lb": (453.59237, "lbs pound pounds")},
    "volume": {"ml": (0.001, ""), "cl": (0.01, ""), "l": (1, "lit lít liter liters litre"), "m³": (1000, "m3"), "tsp": (0.00492892159, ""),
               "tbsp": (0.0147867648, ""), "cup": (0.2365882365, "cups"), "fl oz": (0.0295735296, "floz"), "pint": (0.473176473, "pt"),
               "quart": (0.946352946, "qt"), "gal": (3.785411784, "gallon gallons")},
    "speed": {"m/s": (1, ""), "km/h": (1 / 3.6, "kmh kph"), "mph": (0.44704, ""), "knot": (0.514444444, "knots kn")},
    "area": {"cm²": (1e-4, "cm2"), "m²": (1, "m2"), "km²": (1e6, "km2"), "ha": (1e4, "hectare hecta"), "in²": (0.00064516, "in2 sqin"),
             "ft²": (0.09290304, "ft2 sqft"), "mile²": (2589988.110336, "mi2"), "acre": (4046.8564224, "acres")},
    "data": {"B": (1, "byte bytes"), "KB": (1e3, ""), "MB": (1e6, ""), "GB": (1e9, ""), "TB": (1e12, ""),
             "KiB": (1024, ""), "MiB": (1024 ** 2, ""), "GiB": (1024 ** 3, ""), "TiB": (1024 ** 4, "")},
    "time": {"ms": (0.001, ""), "s": (1, "sec secs second seconds giây"), "min": (60, "mins minute minutes phút"),
             "h": (3600, "hr hrs hour hours giờ"), "day": (86400, "days ngày"), "week": (604800, "weeks tuần")},
    "pressure": {"kPa": (1000, ""), "bar": (100000, ""), "psi": (6894.757293, ""), "atm": (101325, "")},
    "energy": {"kJ": (1000, ""), "kcal": (4184, "calo"), "kWh": (3.6e6, "")},
    "power": {"W": (1, ""), "kW": (1000, ""), "hp": (745.699872, "")},
    "temp": {"°C": (1, "c °c độ_c do_c celsius"), "°F": (1, "f °f độ_f do_f fahrenheit"), "K": (1, "kelvin")},
}
# what a bare "10 km" turns into
_OTHER = dict(p.split(">") for p in (
    "mm>inch cm>inch dm>inch m>ft km>mile inch>cm ft>m yd>m mile>km nmi>km mg>g g>oz lạng>g kg>lb tấn>kg oz>g lb>kg "
    "ml>fl_oz cl>ml l>gal m³>l tsp>ml tbsp>ml cup>ml fl_oz>ml pint>l quart>l gal>l m/s>km/h km/h>mph mph>km/h knot>km/h "
    "cm²>in² m²>ft² km²>mile² ha>acre in²>cm² ft²>m² mile²>km² acre>ha B>KB KB>MB MB>GB GB>MB TB>GB KiB>KB MiB>MB GiB>GB TiB>TB "
    "ms>s s>min min>h h>min day>h week>day kPa>psi bar>psi psi>bar atm>bar kJ>kcal kcal>kJ kWh>kJ W>hp kW>hp hp>kW "
    "°C>°F °F>°C K>°C").split())
_OTHER = {k.replace("_", " "): v.replace("_", " ") for k, v in _OTHER.items()}
_UNITS = {}
for _kind, _units in _TABLE.items():
    for _name, (_size, _alias) in _units.items():
        for _a in [_name] + _alias.split():
            _UNITS[_a.replace("_", " ").lower()] = (_kind, _name, _size)

_QUERY = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?|-?[.,]\d+)\s*(\D.*?)\s*$")
_LINK = re.compile(r"^(?:\s*(?:->|→|=)\s*|\s+(?:(?:to|in|sang|ra|qua|bằng)\s+)?)")


def _number(v):
    if v and not 1e-4 <= abs(v) < 1e15:
        return f"{v:.6g}"
    digits = max(0, 6 - len(str(int(abs(v))))) if abs(v) >= 1 else 8
    s = f"{v:.{max(digits, 2)}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _split(rest):
    """"km" -> (km, default target); "cm to inch" -> (cm, inch)."""
    if rest in _UNITS:
        u = _UNITS[rest]
        return u, _UNITS[_OTHER[u[1]].lower()]
    for i in range(1, len(rest)):
        a, link = rest[:i], _LINK.match(rest[i:])
        if a in _UNITS and link:
            b = rest[i + link.end():]
            if b in _UNITS and _UNITS[b][0] == _UNITS[a][0]:
                return _UNITS[a], _UNITS[b]
    return None


def convert(q):
    """(result number, result unit, "10 km") or None."""
    m = _QUERY.match(q.lower())
    if not m:
        return None
    pair = _split(" ".join(m.group(2).split()))
    if not pair:
        return None
    x = float(m.group(1).replace(",", "."))
    (kind, a, size_a), (_, b, size_b) = pair
    if kind == "temp":
        c = (x - 32) / 1.8 if a == "°F" else x - 273.15 if a == "K" else x
        v = c * 1.8 + 32 if b == "°F" else c + 273.15 if b == "K" else c
    else:
        v = x * size_a / size_b
    return _number(v), b, f"{m.group(1)} {a}"

"""The 32 lighting effects. Pure maths: no hardware, no interface."""
import colorsys
import math
import random

# Effect key -> (icon, settings it uses). Names and descriptions are in i18n.py.
EFFECTS = {
    "static": ("●", {"c1"}),
    "gradient": ("◐", {"c1", "c2", "dir"}),
    "breathing": ("◎", {"c1", "speed"}),
    "breathing2": ("◑", {"c1", "c2", "speed"}),
    "heartbeat": ("♥", {"c1", "speed"}),
    "strobe": ("✦", {"c1", "speed"}),
    "cycle": ("↻", {"speed"}),
    "rainbow": ("≋", {"speed", "dir"}),
    "wave": ("∿", {"c1", "c2", "speed", "dir"}),
    "comet": ("➤", {"c1", "c2", "speed", "dir"}),
    "chase": ("⋯", {"c1", "c2", "speed", "dir"}),
    "sparkle": ("✧", {"c1", "c2", "speed"}),
    "fire": ("♨", {"speed"}),
    "aurora": ("❋", {"speed", "dir"}),
    "police": ("◆", {"speed"}),
    "off": ("○", set()),
    "candle": ("✶", {"c1", "speed"}),
    "rainbow_breath": ("◉", {"speed"}),
    "color_steps": ("▦", {"speed"}),
    "gradient_flow": ("⇢", {"c1", "c2", "speed", "dir"}),
    "sunset": ("☀", {"speed", "dir"}),
    "scanner": ("⇆", {"c1", "c2", "speed"}),
    "fill": ("▰", {"c1", "c2", "speed", "dir"}),
    "pulse_wave": ("⊙", {"c1", "c2", "speed"}),
    "collide": ("⇄", {"c1", "c2", "speed"}),
    "meteor_shower": ("⁂", {"c1", "c2", "speed", "dir"}),
    "rain": ("☂", {"c1", "c2", "speed", "dir"}),
    "twinkle_rainbow": ("✺", {"speed"}),
    "lava": ("◍", {"speed"}),
    "ocean": ("≈", {"speed", "dir"}),
    "forest": ("♣", {"speed", "dir"}),
    "lightning": ("ϟ", {"speed"}),
}
STILL = {"static", "gradient", "off"}

# Tabs in the window, eight effects each
CATEGORIES = {
    "basic": ["static", "gradient", "breathing", "breathing2", "heartbeat", "strobe", "candle", "off"],
    "color": ["cycle", "rainbow", "rainbow_breath", "color_steps", "wave", "gradient_flow", "sunset", "aurora"],
    "motion": ["comet", "chase", "scanner", "fill", "pulse_wave", "collide", "meteor_shower", "rain"],
    "special": ["sparkle", "twinkle_rainbow", "fire", "lava", "ocean", "forest", "lightning", "police"],
}

DEFAULT_FX = {"effect": "static", "color1": "#00aaff", "color2": "#ff0080",
              "brightness": 100, "speed": 50, "reverse": False,
              "color1_mode": "fixed", "color2_mode": "fixed", "color_speed": 30}

COLOR_MODES = ("fixed", "cycle", "random")
COLOR_SALT = {"color1": 11, "color2": 29}  # gives the two colors different random sequences

# Never picked at random: a sudden blackout, and two effects that flash hard
RANDOM_EXCLUDE = {"off", "strobe", "police"}

def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(c):
    return "#%02x%02x%02x" % c


def scale(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in c)


def lerp(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def hsv(h, s=1.0, v=1.0):
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h % 1, s, v))


def hash01(i, seed):
    x = math.sin(i * 127.1 + seed * 311.7) * 43758.5453
    return x - math.floor(x)


def vnoise(x, seed):
    """Smooth one-dimensional noise, 0 to 1."""
    i = math.floor(x)
    f = x - i
    u = f * f * (3 - 2 * f)
    return hash01(i, seed) + (hash01(i + 1, seed) - hash01(i, seed)) * u


def resolve_color(fx, key, t):
    """The actual color1 / color2 at time t, following its color mode.
    No device seed here, so all devices change color together."""
    base = hex_to_rgb(fx[key])
    mode = fx.get(f"{key}_mode", "fixed")
    if mode == "fixed":
        return base
    cs = fx.get("color_speed", 30) / 100
    if mode == "cycle":
        h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in base))
        if s < 0.15:  # white and grey have no hue to rotate, so use full color
            s = 1.0
        return hsv(h + t * (0.01 + 0.2 * cs), s, v or 1.0)
    period = 10 - 9 * cs  # random: a new color every 1 to 10 s, fading during the last 30%
    x = t / period
    slot = math.floor(x)
    a, b = hsv(hash01(slot, COLOR_SALT[key])), hsv(hash01(slot + 1, COLOR_SALT[key]))
    f = x - slot
    return lerp(a, b, (f - 0.7) / 0.3) if f > 0.7 else a


def is_animated(fx):
    """The effect itself moves, or a color it uses is cycling or random."""
    if fx["effect"] == "off":
        return False
    uses = EFFECTS[fx["effect"]][1]
    return (fx["effect"] not in STILL
            or ("c1" in uses and fx.get("color1_mode", "fixed") != "fixed")
            or ("c2" in uses and fx.get("color2_mode", "fixed") != "fixed"))


def compute_colors(fx, n, t, seed=0):
    """(r, g, b) for n LEDs at time t. The seed keeps random effects different per device."""
    if n <= 0:
        return []
    eff = fx["effect"]
    if eff == "off":
        return [(0, 0, 0)] * n
    sp = fx["speed"] / 100
    c1, c2 = resolve_color(fx, "color1", t), resolve_color(fx, "color2", t)
    rev = fx.get("reverse", False)

    def pos(i):
        p = i / max(n - 1, 1)
        return 1 - p if rev else p

    if eff == "gradient":
        out = [lerp(c1, c2, pos(i)) for i in range(n)]
    elif eff == "breathing":
        period = 8 - 7 * sp
        out = [scale(c1, 0.5 - 0.5 * math.cos(2 * math.pi * t / period))] * n
    elif eff == "breathing2":
        period = 8 - 7 * sp
        ph = (t / period) % 2
        out = [scale(c1 if ph < 1 else c2, 0.5 - 0.5 * math.cos(2 * math.pi * ph))] * n
    elif eff == "heartbeat":
        ph = (t / (1.8 - 1.0 * sp)) % 1
        k = math.exp(-((ph - 0.05) / 0.05) ** 2) + 0.6 * math.exp(-((ph - 0.25) / 0.05) ** 2)
        out = [scale(c1, 0.06 + 0.94 * min(1, k))] * n
    elif eff == "strobe":
        on = (t * (1 + 11 * sp)) % 1 < 0.35
        out = [c1 if on else (0, 0, 0)] * n
    elif eff == "cycle":
        out = [hsv(t * (0.02 + 0.3 * sp))] * n
    elif eff == "rainbow":
        base = t * (0.05 + 0.6 * sp)
        out = [hsv(pos(i) - base) for i in range(n)]
    elif eff == "wave":
        rate = 0.1 + 1.2 * sp
        out = [lerp(c1, c2, 0.5 + 0.5 * math.sin(2 * math.pi * (pos(i) * 2 - t * rate))) for i in range(n)]
    elif eff == "comet":
        head = (t * (0.15 + 1.2 * sp)) % 1.3 - 0.15
        bg = scale(c2, 0.12)
        out = []
        for i in range(n):
            d = head - pos(i)
            k = (1 - d / 0.3) ** 2 if 0 <= d < 0.3 else 0
            out.append(lerp(bg, c1, k))
    elif eff == "chase":
        step = int(t * (2 + 18 * sp))
        out = [c1 if ((n - 1 - i if rev else i) - step) % 5 < 2 else scale(c2, 0.35) for i in range(n)]
    elif eff == "sparkle":
        rate = 0.25 + 1.5 * sp
        bg = scale(c2, 0.25)
        out = [lerp(bg, c1, max(0.0, 1 - ((t * rate + hash01(i, seed)) % 1) * 6)) for i in range(n)]
    elif eff == "fire":
        rate = 1 + 5 * sp
        out = []
        for i in range(n):
            heat = 0.6 * vnoise(i * 0.35 + t * rate, seed) + 0.4 * vnoise(i * 0.9 - t * rate * 1.7, seed + 7)
            out.append(scale(lerp((190, 12, 0), (255, 160, 20), heat), 0.3 + 0.7 * heat))
    elif eff == "aurora":
        rate = 0.1 + 0.8 * sp
        out = [hsv(0.33 + 0.45 * vnoise(pos(i) * 3 + t * rate, seed), 1,
                   0.35 + 0.65 * vnoise(pos(i) * 2 - t * rate * 0.7, seed + 3)) for i in range(n)]
    elif eff == "police":
        ph = (t / (1.4 - 1.0 * sp)) % 1
        flash = (ph * 6) % 1 < 0.5
        left_on, right_on = ph < 0.5 and flash, ph >= 0.5 and flash
        out = [((255, 0, 0) if left_on else (0, 0, 0)) if i < n / 2 else ((0, 40, 255) if right_on else (0, 0, 0))
               for i in range(n)]
    elif eff == "candle":
        rate = 3 + 12 * sp
        base = 0.6 + 0.4 * vnoise(t * rate, seed)
        out = [scale(c1, base * (0.9 + 0.1 * vnoise(i * 0.7 + t * 5, seed + 1))) for i in range(n)]
    elif eff == "rainbow_breath":
        cyc = t / (8 - 7 * sp)
        out = [hsv(math.floor(cyc) * 0.13, 1, 0.5 - 0.5 * math.cos(2 * math.pi * cyc))] * n
    elif eff == "color_steps":
        out = [hsv(int(t * (0.3 + 3 * sp)) % 6 / 6)] * n
    elif eff == "gradient_flow":
        rate = 0.05 + 0.8 * sp
        out = [lerp(c1, c2, 0.5 - 0.5 * math.cos(2 * math.pi * (pos(i) - t * rate))) for i in range(n)]
    elif eff == "sunset":
        stops = [(255, 90, 0), (255, 40, 120), (120, 30, 200), (255, 90, 0)]
        rate = 0.02 + 0.3 * sp
        out = []
        for i in range(n):
            x = ((pos(i) - t * rate) % 1) * 3
            j = min(int(x), 2)
            out.append(lerp(stops[j], stops[j + 1], x - j))
    elif eff == "scanner":
        ph = (t * (0.2 + 1.5 * sp)) % 2
        head = ph if ph < 1 else 2 - ph
        bg = scale(c2, 0.1)
        out = [lerp(bg, c1, 1 - abs(i / max(n - 1, 1) - head) / 0.12) for i in range(n)]
    elif eff == "fill":
        ph = (t * (0.1 + 0.8 * sp)) % 2
        level = ph if ph < 1 else 2 - ph
        out = [c1 if pos(i) <= level else scale(c2, 0.2) for i in range(n)]
    elif eff == "pulse_wave":
        ph = (t * (0.3 + 1.5 * sp)) % 1
        bg = scale(c2, 0.1)
        out = [lerp(bg, c1, (1 - abs(abs(i / max(n - 1, 1) - 0.5) * 2 - ph) / 0.2) * (1 - ph * 0.5)) for i in range(n)]
    elif eff == "collide":
        ph = (t * (0.2 + 1.2 * sp)) % 1
        burst = max(0.0, (ph - 0.85) / 0.15)
        out = []
        for i in range(n):
            p = i / max(n - 1, 1)
            if p < 0.5:
                d = ph * 0.5 - p
                col = scale(c1, (1 - d / 0.15) ** 2 if 0 <= d < 0.15 else 0)
            else:
                d = p - (1 - ph * 0.5)
                col = scale(c2, (1 - d / 0.15) ** 2 if 0 <= d < 0.15 else 0)
            out.append(lerp(col, (255, 255, 255), burst * max(0.0, 1 - abs(p - 0.5) / 0.2)))
    elif eff in ("meteor_shower", "rain"):
        drops, tail = (3, 0.18) if eff == "meteor_shower" else (6, 0.08)
        rate = 0.15 + 1.2 * sp
        heads = [(t * rate * (0.8 + 0.4 * hash01(j, seed)) + hash01(j * 3 + 1, seed)) % 1.4 - 0.2 for j in range(drops)]
        bg = scale(c2, 0.08)
        out = []
        for i in range(n):
            k = 0
            for h in heads:
                d = h - pos(i)
                if 0 <= d < tail:
                    k = max(k, (1 - d / tail) ** 2)
            out.append(lerp(bg, c1, k))
    elif eff == "twinkle_rainbow":
        rate = 0.25 + 1.5 * sp
        out = []
        for i in range(n):
            v = t * rate + hash01(i, seed)
            cyc = math.floor(v)
            out.append(hsv(hash01(i * 13 + cyc, seed + 5), 1, max(0.0, 1 - (v - cyc) * 4)))
    elif eff == "lava":
        rate = 0.2 + 1.2 * sp
        out = []
        for i in range(n):
            v = vnoise(i * 0.15 + t * rate, seed)
            col = lerp((120, 0, 30), (255, 60, 0), v / 0.75)
            out.append(lerp(col, (255, 170, 0), (v - 0.75) / 0.25) if v > 0.75 else col)
    elif eff == "ocean":
        rate = 0.1 + 0.9 * sp
        out = []
        for i in range(n):
            v1 = vnoise(pos(i) * 4 + t * rate, seed)
            v2 = vnoise(pos(i) * 7 - t * rate * 1.3, seed + 2)
            out.append(hsv(0.48 + 0.14 * v1, 0.85 + 0.15 * v1, 0.4 + 0.6 * v2))
    elif eff == "forest":
        rate = 0.08 + 0.7 * sp
        out = [hsv(0.2 + 0.14 * vnoise(pos(i) * 3 + t * rate, seed), 1,
                   0.3 + 0.7 * vnoise(pos(i) * 5 - t * rate * 0.8, seed + 4)) for i in range(n)]
    elif eff == "lightning":
        slot_f = t * (0.5 + 2 * sp)
        slot = math.floor(slot_f)
        local = slot_f - slot
        strike = hash01(slot, seed) > 0.55 and (local < 0.05 or 0.09 < local < 0.13)
        start = hash01(slot * 3 + 2, seed) * 0.6
        out = [(235, 240, 255) if strike and start <= i / max(n - 1, 1) <= start + 0.4 else (4, 8, 36)
               for i in range(n)]
    else:
        out = [c1] * n
    return [scale(c, fx["brightness"] / 100) for c in out]


def random_fx(current=None):
    """A different effect with two colors that are far apart. Brightness is left alone."""
    h1 = random.random()
    h2 = (h1 + random.uniform(0.33, 0.67)) % 1
    return {"effect": random.choice([k for k in EFFECTS if k not in RANDOM_EXCLUDE and k != current]),
            "color1": rgb_to_hex(hsv(h1)), "color2": rgb_to_hex(hsv(h2)),
            "speed": random.randint(30, 70), "reverse": random.random() < 0.5}

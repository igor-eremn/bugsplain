"""Where things go in a 1920x1080 frame, and whether they overlap.

A scene is a dictionary of elements. Each has a kind `k`, a position `x`, `y` and a color `c`.
"""
import math
import textwrap
from functools import lru_cache

from .. import fonts
from ..errors import BugsplainError

W, H = 1920, 1080
PANEL = (60, 130, 770)  # x, y, width
BOTTOM = 950            # of the code and the diagram. Captions go below.
DIAGRAM = (880, 1860)   # left and right edge
CODE_SIZE, ROW, MAX_ROWS = 23, 36, 21
LABEL_H = 38


def text(x, y, words, size, color, kind="sans", weight=400, align=0):
    """`y` is the baseline. `align`: 0 starts at x, 1 is centered on it."""
    return dict(k="text", x=x, y=y, t=words, size=size, c=color, font=kind, weight=weight, align=align)


def rect(x, y, w, h, color, alpha=1.0, round_=0):
    return dict(k="rect", x=x, y=y, w=w, h=h, c=color, o=alpha, r=round_)


def title(words, theme):
    if fonts.width(words, "sans", 46, 600) > W - 120:
        raise BugsplainError("The title is too long for one line.")
    return {"title": text(60, 84, words, 46, theme["text"], weight=600)}


def logo(theme):
    """In the top right corner."""
    mark = theme["logo"]
    return dict(k="image", x=W - 60 - mark["w"], y=74 - mark["h"] / 2, w=mark["w"], h=mark["h"], path=mark["path"],
                key=mark["key"], c=theme["text"])


def caption(words, theme):
    lines = textwrap.wrap(words, 10_000)
    if fonts.width(lines[0], "sans", 36, 500) > 1560:
        parts = lines[0].split()
        lines = min(([" ".join(parts[:i]), " ".join(parts[i:])] for i in range(1, len(parts))),
                    key=lambda pair: max(fonts.width(line, "sans", 36, 500) for line in pair), default=lines)
    if max(fonts.width(line, "sans", 36, 500) for line in lines) > 1560:
        raise BugsplainError(f"This caption is too long for two lines, split the beat: {words}")
    return {f"caption {i}": text(W / 2, 1035 - (len(lines) - 1 - i) * 48, line, 36, theme["text"], weight=500, align=1)
            for i, line in enumerate(lines)}


# --- code ---


def wrap(line, limit):
    """Rows for one line of code. A continued row is indented further."""
    indent = len(line) - len(line.lstrip())
    rows = []
    while len(line) > limit:
        cut = line.rfind(" ", indent + 5, limit + 1)
        cut = cut if cut > 0 else limit
        rows.append(line[:cut].rstrip())
        line = " " * (indent + 4) + line[cut:].lstrip()
    return rows + [line]


def code_panel(lines, current, function, theme, top=None, added=()):
    """The function around line `current`. `top` is the first line shown before, kept if it still works.
    Returns the elements and the first line shown."""
    first, last = function
    code = textwrap.dedent("\n".join(line.expandtabs(4) for line in lines[first - 1:last])).split("\n")
    limit = int((PANEL[2] - 30) / fonts.width("m", "mono", CODE_SIZE))
    rows = {first + i: wrap(line.rstrip(), limit) for i, line in enumerate(code)}

    def bottom(top):
        """The last line that fits if `top` is the first."""
        used = 0
        for number in range(top, last + 1):
            used += len(rows[number])
            if used > MAX_ROWS:
                return number - 1
        return last

    if bottom(first) == last:
        top = first
    elif top is None or not (first <= top <= current <= bottom(top)):
        top = max(first, current)
        while top > first and (bottom(top - 1) == last or sum(len(rows[n]) for n in range(top - 1, current)) <= MAX_ROWS // 2):
            top -= 1

    x, y, width = PANEL
    out, at = {}, y + 20
    for number in range(top, max(top, bottom(top)) + 1):
        height = len(rows[number]) * ROW
        color = theme["code"]
        if number in added:
            color = theme["good"]
            out[f"added {number}"] = rect(x, at, width, height, color, 0.14)
        if number == current:
            color = theme["current"]
            out["band"] = rect(x, at, width, height, color, 0.14)
        for i, row in enumerate(rows[number][:MAX_ROWS]):
            out[f"code {number}.{i}"] = text(x + 20, at + 26 + i * ROW, row, CODE_SIZE, color, "mono")
        at += height
    return {"panel": rect(x, y, width, at + 20 - y, theme["panel"], 1.0, 16), **out}, top


# --- shapes ---


def arrow_shape(e):
    """Start, control point and tip of the drawn curve, and its direction at the tip."""
    x, y, th = e["x"], e["y"], e["th"]
    tx, ty = x + e["d"] * math.cos(th), y + e["d"] * math.sin(th)
    cx = (x + tx) / 2 - math.sin(th) * e["b"] * 2
    cy = (y + ty) / 2 + math.cos(th) * e["b"] * 2
    q = math.dist((cx, cy), (x, y)) or 1
    start = (x + e["r"] * (cx - x) / q, y + e["r"] * (cy - y) / q)
    q = math.dist((tx, ty), (cx, cy)) or 1
    dx, dy = (tx - cx) / q, (ty - cy) / q
    return start, (cx, cy), (tx - e["g"] * dx, ty - e["g"] * dy), (dx, dy)


def loop_shape(e):
    """Center and radius of the circle for a node that points at itself."""
    return (e["x"], e["y"] - e["r"] * 1.65), e["r"] * 0.9


def curve(e):
    """Points along an arrow or a loop."""
    return points_along(tuple(e.items()))


@lru_cache(1000)  # asked again for every text that might touch it
def points_along(items, count=60):
    e = dict(items)
    if e["k"] == "loop":
        (cx, cy), r = loop_shape(e)
        return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in (math.tau * i / count for i in range(count))]
    (x, y), (cx, cy), (tx, ty), _ = arrow_shape(e)
    return [((1 - u) ** 2 * x + 2 * u * (1 - u) * cx + u * u * tx, (1 - u) ** 2 * y + 2 * u * (1 - u) * cy + u * u * ty)
            for u in (i / count for i in range(count + 1))]


# --- overlaps ---


def box(e):
    """Left, top, right, bottom of an element."""
    if e["k"] == "text":
        width = fonts.width(e["t"], e["font"], e["size"], e["weight"])
        left = e["x"] - width / 2 * e["align"]
        return left, e["y"] - e["size"] * 0.78, left + width, e["y"] + e["size"] * 0.22
    if e["k"] == "label":
        return e["x"] - e["w"] / 2, e["y"] - LABEL_H / 2, e["x"] + e["w"] / 2, e["y"] + LABEL_H / 2
    if e["k"] == "node":
        return e["x"] - e["r"], e["y"] - e["r"], e["x"] + e["r"], e["y"] + e["r"]
    return e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]


def hits(a, e, margin=0):
    """Whether the box `a` touches the element `e`."""
    left, top, right, bottom = a[0] - margin, a[1] - margin, a[2] + margin, a[3] + margin
    if e["k"] in ("arrow", "loop"):
        return any(left < x < right and top < y < bottom for x, y in curve(e))
    if e["k"] == "node":
        x, y = min(max(e["x"], left), right), min(max(e["y"], top), bottom)
        return math.dist((x, y), (e["x"], e["y"])) < e["r"]
    b = box(e)
    return left < b[2] and b[0] < right and top < b[3] and b[1] < bottom


def line_crosses(label, e):
    """Whether the thin line from a label to its node runs through a word."""
    left, top, right, bottom = box(e)
    points = ((label["x"] + (label["nx"] - label["x"]) * u / 30, label["y"] + (label["ny"] - label["y"]) * u / 30)
              for u in range(31))
    return any(left < x < right and top < y < bottom for x, y in points)


def overlaps(scene):
    """Pairs of elements where a text is covered or covers something. Empty when the frame is readable."""
    found = set()
    for key, e in scene.items():
        if e["k"] in ("text", "label") and e["t"].strip():
            own = box(e)
            if own[0] < 0 or own[1] < 0 or own[2] > W or own[3] > H:
                found.add((key, "edge of the frame"))
            for other, o in scene.items():
                if other != key and o["k"] != "rect" and o.get("t", "x").strip() and (
                        hits(own, o) or e["k"] == "label" and o["k"] == "text" and line_crosses(e, o)):
                    found.add(tuple(sorted((key, other))))
    return sorted(found)

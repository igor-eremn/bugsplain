"""Moves one scene into the next, and draws the result with skia."""
import math
from functools import lru_cache

import skia

from .. import fonts
from .layout import H, LABEL_H, W, arrow_shape, loop_shape

ORDER = {"rect": 0, "image": 1, "text": 1, "arrow": 2, "loop": 2, "node": 3, "label": 4}


def between(before, after, u):
    """The elements on the way from one scene to the next, `u` from 0 to 1. Each gets an `alpha`.
    The same id moves and recolors, a new id fades in, a missing one fades out."""
    if u >= 1:
        return [{**e, "alpha": 1} for e in after.values()]
    out = []
    for key, e in after.items():
        old = before.get(key)
        speed = min(1, u * 3) if key.startswith("caption") else u  # captions keep up with the voice
        if old and old["k"] == e["k"] and old.get("t") == e.get("t"):
            out.append({**mix(old, e, u), "alpha": 1})
        else:  # new text waits until the text that was there is gone
            waits = old or key.startswith(("code", "added", "caption", "fixed", "slide"))
            out.append({**e, "alpha": max(0, 2 * speed - 1) if waits else u})
    for key, e in before.items():
        new = after.get(key)
        if not new or new["k"] != e["k"] or new.get("t") != e.get("t"):
            speed = min(1, u * 3) if key.startswith("caption") else u
            out.append({**e, "alpha": max(0, 1 - 2 * speed)})
    return [e for e in out if e["alpha"] > 0]


def mix(a, b, u):
    out = dict(b)
    # An arrow that turns grows late and shrinks early, so that it's short while it swings and stays in the frame.
    grown = u if b["k"] != "arrow" or a["th"] == b["th"] else u * u if b["d"] > a["d"] else u * (2 - u)
    for key, end in b.items():
        start = a[key]
        if start == end:
            continue
        if key == "c":
            out[key] = "#" + "".join(f"{round(x + (y - x) * u):02x}" for x, y in zip(rgb(start), rgb(end)))
        elif key == "th":  # the short way around, and a flip always goes over the top
            turn = (end - start + math.pi) % math.tau - math.pi
            if abs(abs(turn) - math.pi) < 0.05:
                turn = min((math.pi, -math.pi), key=lambda t: math.sin(start + t / 2))
            out[key] = start + turn * u
        elif key in ("d", "b"):
            out[key] = start + (end - start) * grown
        else:
            out[key] = start + (end - start) * u
    return out


def rgb(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def paint(color, alpha=1.0, stroke=0):
    made = skia.Paint(AntiAlias=True, Color=skia.Color(*rgb(color), round(255 * alpha)))
    if stroke:
        made.setStyle(skia.Paint.kStroke_Style)
        made.setStrokeWidth(stroke)
        made.setStrokeCap(skia.Paint.kRound_Cap)
    return made


def shape(canvas, points, how):
    path = skia.Path()
    path.addPoly([skia.Point(*p) for p in points], True)
    canvas.drawPath(path, how)


def write(canvas, words, x, y, font, how, align=1):
    canvas.drawString(words, x - font.measureText(words) / 2 * align, y, font, how)


def head(canvas, tip, direction, how):
    (x, y), (dx, dy) = tip, direction
    shape(canvas, [(x, y), (x - 22 * dx - 12 * dy, y - 22 * dy + 12 * dx), (x - 22 * dx + 12 * dy, y - 22 * dy - 12 * dx)], how)


def draw(canvas, elements, theme):
    canvas.clear(skia.Color(*rgb(theme["background"])))
    for e in elements:  # behind everything, so that a line to a far label never covers a node or a text
        if e["k"] == "label":
            canvas.drawLine(e["x"], e["y"], e["nx"], e["ny"], paint(e["c"], 0.6 * e.get("alpha", 1), 2))
    for e in sorted(elements, key=lambda e: ORDER[e["k"]]):
        draw_element(canvas, e, theme)


@lru_cache
def image(path, key):
    return skia.Image.open(path)


def draw_element(canvas, e, theme):
    kind, x, y = e["k"], e["x"], e["y"]

    def ink(color=e["c"], alpha=1.0, stroke=0):
        return paint(color, alpha * e.get("alpha", 1), stroke)

    if kind == "rect":
        canvas.drawRoundRect(skia.Rect.MakeXYWH(x, y, e["w"], e["h"]), e["r"], e["r"], ink(alpha=e["o"]))
    elif kind == "text":
        write(canvas, e["t"], x, y, fonts.font(e["font"], e["size"], e["weight"]), ink(), e["align"])
    elif kind == "image":
        canvas.drawImageRect(image(e["path"], e["key"]), skia.Rect.MakeXYWH(x, y, e["w"], e["h"]),
                             skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), ink())
    elif kind == "node":
        canvas.drawCircle(x, y, e["r"], ink(theme["background"]))
        canvas.drawCircle(x, y, e["r"], ink(alpha=0.2))
        canvas.drawCircle(x, y, e["r"], ink(stroke=4))
        write(canvas, e["t"], x, y + e["size"] * 0.36, fonts.font("sans", e["size"], 600), ink(theme["text"]))
    elif kind == "label":
        canvas.drawRoundRect(skia.Rect.MakeXYWH(x - e["w"] / 2, y - LABEL_H / 2, e["w"], LABEL_H), 10, 10, ink())
        write(canvas, e["t"], x, y + 8, fonts.font("mono", 22, 700), ink(theme["background"]))
    elif kind == "arrow":
        start, control, (tx, ty), (dx, dy) = arrow_shape(e)
        path = skia.Path()
        path.moveTo(*start)
        path.quadTo(*control, tx - 14 * dx, ty - 14 * dy)
        canvas.drawPath(path, ink(stroke=5))
        head(canvas, (tx, ty), (dx, dy), ink())
    elif kind == "loop":
        (cx, cy), r = loop_shape(e)
        far, near = y - cy, e["r"] + 6
        meet = math.degrees(math.acos((far * far + r * r - near * near) / (2 * far * r)))  # where it reaches the node
        back = math.degrees(22 / r)  # length of the arrowhead along the circle
        canvas.drawArc(skia.Rect.MakeXYWH(cx - r, cy - r, 2 * r, 2 * r), 90 + meet, 360 - 2 * meet - back, False,
                       ink(stroke=5))
        tip, tail = ((cx + r * math.cos(a), cy + r * math.sin(a)) for a in map(math.radians, (90 - meet, 90 - meet - back)))
        length = math.dist(tip, tail)
        head(canvas, tip, ((tip[0] - tail[0]) / length, (tip[1] - tail[1]) / length), ink())


def picture(scene, theme):
    surface = skia.Surface(W, H)
    draw(surface.getCanvas(), list(scene.values()), theme)
    return surface.makeImageSnapshot()

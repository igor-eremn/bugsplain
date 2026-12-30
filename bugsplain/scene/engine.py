"""Draws one scene with skia."""
import math

import skia

from .. import fonts
from .layout import H, LABEL_H, W, arrow_shape, loop_shape

ORDER = {"rect": 0, "text": 1, "arrow": 2, "loop": 2, "node": 3, "label": 4}


def paint(color, alpha=1.0, stroke=0):
    made = skia.Paint(AntiAlias=True, Color=skia.Color(*(int(color[i:i + 2], 16) for i in (1, 3, 5)), round(255 * alpha)))
    if stroke:
        made.setStyle(skia.Paint.kStroke_Style)
        made.setStrokeWidth(stroke)
        made.setStrokeCap(skia.Paint.kRound_Cap)
    return made


def shape(canvas, points, how):
    path = skia.Path()
    path.addPoly([skia.Point(*p) for p in points], True)
    canvas.drawPath(path, how)


def write(canvas, words, x, y, font, color, align=1):
    canvas.drawString(words, x - font.measureText(words) / 2 * align, y, font, paint(color))


def head(canvas, tip, direction, color):
    (x, y), (dx, dy) = tip, direction
    shape(canvas, [(x, y), (x - 22 * dx - 12 * dy, y - 22 * dy + 12 * dx), (x - 22 * dx + 12 * dy, y - 22 * dy - 12 * dx)],
          paint(color))


def draw(canvas, scene, theme):
    canvas.clear(skia.Color(*(int(theme["background"][i:i + 2], 16) for i in (1, 3, 5))))
    labels = [e for e in scene.values() if e["k"] == "label"]
    for e in labels:  # behind everything, so that a line to a far label never covers a node or a text
        canvas.drawLine(e["x"], e["y"], e["nx"], e["ny"], paint(e["c"], 0.6, 2))
    for e in sorted(scene.values(), key=lambda e: ORDER[e["k"]]):
        draw_element(canvas, e, theme)


def draw_element(canvas, e, theme):
    kind, x, y, color = e["k"], e["x"], e["y"], e["c"]
    if kind == "rect":
        canvas.drawRoundRect(skia.Rect.MakeXYWH(x, y, e["w"], e["h"]), e["r"], e["r"], paint(color, e["o"]))
    elif kind == "text":
        write(canvas, e["t"], x, y, fonts.font(e["font"], e["size"], e["weight"]), color, e["align"])
    elif kind == "node":
        canvas.drawCircle(x, y, e["r"], paint(theme["background"]))
        canvas.drawCircle(x, y, e["r"], paint(color, 0.2))
        canvas.drawCircle(x, y, e["r"], paint(color, 1, 4))
        write(canvas, e["t"], x, y + e["size"] * 0.36, fonts.font("sans", e["size"], 600), theme["text"])
    elif kind == "label":
        canvas.drawRoundRect(skia.Rect.MakeXYWH(x - e["w"] / 2, y - LABEL_H / 2, e["w"], LABEL_H), 10, 10, paint(color))
        write(canvas, e["t"], x, y + 8, fonts.font("mono", 22, 700), theme["background"])
    elif kind == "arrow":
        start, control, (tx, ty), (dx, dy) = arrow_shape(e)
        path = skia.Path()
        path.moveTo(*start)
        path.quadTo(*control, tx - 14 * dx, ty - 14 * dy)
        canvas.drawPath(path, paint(color, 1, 5))
        head(canvas, (tx, ty), (dx, dy), color)
    elif kind == "loop":
        (cx, cy), r = loop_shape(e)
        far, near = y - cy, e["r"] + 6
        meet = math.degrees(math.acos((far * far + r * r - near * near) / (2 * far * r)))  # where it reaches the node
        back = math.degrees(22 / r)  # length of the arrowhead along the circle
        canvas.drawArc(skia.Rect.MakeXYWH(cx - r, cy - r, 2 * r, 2 * r), 90 + meet, 360 - 2 * meet - back, False,
                       paint(color, 1, 5))
        tip, tail = ((cx + r * math.cos(a), cy + r * math.sin(a)) for a in map(math.radians, (90 - meet, 90 - meet - back)))
        length = math.dist(tip, tail)
        head(canvas, tip, ((tip[0] - tail[0]) / length, (tip[1] - tail[1]) / length), color)


def picture(scene, theme):
    surface = skia.Surface(W, H)
    draw(surface.getCanvas(), scene, theme)
    return surface.makeImageSnapshot()

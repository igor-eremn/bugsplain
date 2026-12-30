"""Draws the linked list of one trace step. Every node, link and value comes from the step."""
import math

from .. import fonts
from ..errors import BugsplainError
from .layout import BOTTOM, DIAGRAM, box, curve, hits, line_crosses, text

MAX_NODES = 10  # in one row
SMALL = 22


def number(node):
    return int(node[1:])


def place(start, shown):
    """A fixed place for every node: each list as it was at `start` in a row, and later nodes in a row below."""
    rows, seen = [], set()
    heads = [value["ref"] for value in start["vars"].values() if isinstance(value, dict)]
    for node in [*heads, *sorted(start["heap"], key=number)]:
        row = []
        while node in start["heap"] and node not in seen:
            seen.add(node)
            row.append(node)
            node = start["heap"][node]["next"]
        rows.append(row)
    rows.append(sorted({node for step in shown for node in step["heap"]} - seen, key=number))
    rows = [row for row in rows if row]
    rows[2:] = [sum(rows[2:], [])] if len(rows) > 2 else []  # three rows fit
    longest = max(map(len, rows), default=0)
    if longest > MAX_NODES:
        raise BugsplainError(f"{longest} nodes in a row are too many to draw, {MAX_NODES} fit. Use a smaller failing input.")
    gap = min(180, 720 / max(1, longest - 1))
    left = sum(DIAGRAM) / 2 - gap * (longest - 1) / 2
    heights = {1: (470,), 2: (390, 730), 3: (290, 535, 780)}.get(len(rows), ())
    return {node: {"x": left + i * gap, "y": heights[r], "r": min(44, gap * 0.31),
                   "row": r, "slot": i, "first": i == 0, "last": i == len(row) - 1}
            for r, row in enumerate(rows) for i, node in enumerate(row)}


def show(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, dict):
        return value["ref"]
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, str) and len(value) > 24:
        value = value[:23] + "…"
    return f'"{value}"' if isinstance(value, str) else str(value)


def diagram(step, places, start, theme, highlight=(), wrong=()):
    def color(name, normal):
        return theme["bad"] if name in wrong else theme["current"] if name in highlight else normal

    heap = step["heap"]
    scene = values_line(step, color, theme)
    for node, content in heap.items():
        p = places[node]
        words = show(content["val"]).strip('"')
        size = 36 * p["r"] / 44
        while size > 14 and fonts.width(words, "sans", size, 600) > p["r"] * 1.6:
            size -= 1
        while len(words) > 1 and fonts.width(words, "sans", size, 600) > p["r"] * 1.7:
            words = words[:-2] + "…"
        scene[f"node {node}"] = dict(k="node", x=p["x"], y=p["y"], r=p["r"], t=words, size=size,
                                     c=color(node, theme["code"]))
    for node, content in heap.items():
        if content["next"] in heap:
            scene[f"arrow {node}"] = link(node, content["next"], heap, places, link_color(node, step, start, theme))
    for node, content in heap.items():
        if content["next"] not in heap:
            dead_end(scene, node, content["next"], places[node], link_color(node, step, start, theme), theme)
    for name, value in step["vars"].items():
        if isinstance(value, dict) and value["ref"] in heap:
            label(scene, name, places[value["ref"]], color(name, theme["group_a"]))
    return scene


def values_line(step, color, theme):
    """Plain values, null pointers and invalid pointers, written out under the diagram."""
    rows, x = [[]], DIAGRAM[0]
    for name, value in step["vars"].items():
        if isinstance(value, dict) and value["ref"] != "invalid":
            continue
        words = f"{name} = {show(value)}"
        width = fonts.width(words, "mono", SMALL)
        if x + width > DIAGRAM[1] and rows[-1]:
            rows.append([])
            x = DIAGRAM[0]
        rows[-1].append((name, x, words))
        x += width + 40
    return {f"value {name}": text(x, BOTTOM - 15 - (len(rows) - 1 - i) * 34, words, SMALL,
                                  color(name, theme["code"]), "mono")
            for i, row in enumerate(rows) for name, x, words in row}


def link_color(node, step, start, theme):
    before = start["heap"].get(node)
    return theme["group_b"] if before and before["next"] != step["heap"][node]["next"] else theme["code"]


def arrow(source, end, color, bend=0.0, gap=None):
    dx, dy = end[0] - source["x"], end[1] - source["y"]
    return dict(k="arrow", x=source["x"], y=source["y"], d=math.hypot(dx, dy), th=math.atan2(dy, dx), b=bend,
                r=source["r"] + 4, g=source["r"] + 6 if gap is None else gap, c=color)


def link(node, target, heap, places, color):
    a, b = places[node], places[target]
    if node == target:
        return dict(k="loop", x=a["x"], y=a["y"], r=a["r"], c=color)
    end = (b["x"], b["y"])
    span = abs(a["slot"] - b["slot"])
    if a["row"] == b["row"]:
        # A negative bend goes over the top to the right and underneath to the left, so the two never cross.
        if span == 1:
            return arrow(a, end, color, -26 if heap[target]["next"] == node else 0)
        clear = a["r"] + 86  # room for a label between the arrow and the nodes it passes
        return arrow(a, end, color, -clear * span * span / (4 * (span - 1)))
    others = [p for n, p in places.items() if n in heap and n not in (node, target)]
    bends = [arrow(a, end, color, bend) for bend in (0, 60, -60, 120, -120, 180, -180)]
    return max(bends, key=lambda e: min(12, min((math.dist(q, (p["x"], p["y"])) - p["r"] for p in others for q in curve(e)),
                                                default=12)))


def free(scene, area, margin):
    inside = area[0] > DIAGRAM[0] - 30 and area[2] < DIAGRAM[1] + 30 and area[1] > 110 and area[3] < BOTTOM
    return inside and not any(hits(area, e, margin) for e in scene.values())


def dead_end(scene, node, target, p, color, theme):
    """A short arrow to the word null or invalid, on a side where there is room."""
    words = "null" if target is None else "invalid"
    tint = theme["code"] if target is None else theme["bad"]
    half = fonts.width(words, "mono", SMALL) / 2
    sides = [(1, 0)] * p["last"] + [(-1, 0)] * p["first"] + [(0, 1), (0, -1)]
    for dx, dy in sides:
        far = p["r"] + (34 if dx else 28)
        at = (p["x"] + dx * (far + 8 + half), p["y"] + dy * (far + 14))
        word = text(at[0], at[1] + 7, words, SMALL, tint, "mono", align=1)
        if free(scene, box(word), 4):
            break
    end = (p["x"] + dx * far, p["y"] + dy * far)
    scene[f"arrow {node}"] = arrow(p, end, color, gap=0)
    scene[f"end {node}"] = word


def label(scene, name, p, color):
    """A pointer's name near its node: above, then below, then beside, then diagonal, then further out."""
    width = fonts.width(name, "mono", SMALL, 700) + 28
    near, side = p["r"] + 48, p["r"] + 24 + width / 2
    spots = [(0, -near), (0, near)] + [(side, 0)] * p["last"] + [(-side, 0)] * p["first"]
    corner = width / 2 + 34  # clear of the word null, which is centered on the node
    spots += [(dx * corner, dy * near) for dy in (1, -1) for dx in (1, -1)]
    spots += [(dx * corner, sign * (near + 46 * i)) for i in range(1, 6) for sign in (-1, 1) for dx in (0, 1, -1)]
    made = []
    for dx, dy in spots:
        e = dict(k="label", x=p["x"] + dx, y=p["y"] + dy, w=width, t=name, c=color, nx=p["x"], ny=p["y"], nr=p["r"])
        made.append(e)
        if free(scene, box(e), 4) and not any(line_crosses(e, o) for o in scene.values() if o["k"] == "text"):
            break
    else:
        e = made[0]  # nothing is free, and overlaps() will report it
    scene[f"pointer {name}"] = e

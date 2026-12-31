"""Slides about anything: a title, points, numbers, a flow, a code change or a question."""
from .. import fonts
from ..errors import BugsplainError
from .layout import BOTTOM, CODE_SIZE, H, ROW, W, rect, text

LEFT, WIDE = 160, W - 320
MIDDLE = (130 + BOTTOM) / 2  # between the heading and the caption


def fit(words, width, size, rows, weight=500):
    """The words on at most `rows` lines."""
    lines = [""]
    for word in str(words).split():
        longer = f"{lines[-1]} {word}".strip()
        if fonts.width(longer, "sans", size, weight) <= width:
            lines[-1] = longer
        else:
            lines.append(word)
    if len(lines) > rows or any(fonts.width(line, "sans", size, weight) > width for line in lines):
        raise BugsplainError(f"This is too long for a slide, make it shorter: {str(words)[:80]}")
    return lines


def few(items, most, what):
    if len(items) > most:
        raise BugsplainError(f"{len(items)} {what} are too many for one slide, {most} fit. Use another beat.")


def block(key, lines, x, y, size, color, weight=500, align=0):
    """Lines of text with their middle at `y`."""
    gap = size * 1.3
    top = y - gap * (len(lines) - 1) / 2 + size * 0.35
    return {f"slide {key}.{i}": text(x, top + i * gap, line, size, color, weight=weight, align=align)
            for i, line in enumerate(lines)}


def slide(show, theme):
    """The elements of one slide. `shown` is how many of its items are there already."""
    out = KINDS[show["kind"]](show, theme)
    if show.get("source"):
        source = fit(show["source"], WIDE, 24, 1)[0]
        right = W - 60 - (theme["logo"]["w"] + 30 if theme["logo"] else 0)
        out["slide source"] = text(right - fonts.width(source, "sans", 24), 80, source, 24, theme["code"])
    return out


def title(show, theme):
    out = block("title", fit(show["title"], WIDE, 96, 2, 700), W / 2, MIDDLE - 40, 96, theme["text"], 700, 1)
    if show.get("sub"):
        out |= block("sub", fit(show["sub"], WIDE, 44, 1), W / 2, MIDDLE + 130, 44, theme["group_a"], align=1)
    return out


def points(show, theme):
    items = show["points"]
    few(items, 6, "points")
    row = min(150, 760 / len(items))
    out = {}
    for i, item in enumerate(items):
        lines, y = fit(item, WIDE - 60, 44, 2), MIDDLE + (i - (len(items) - 1) / 2) * row
        if i < show["shown"]:
            out[f"slide dot {i}"] = rect(LEFT, y - 9, 18, 18, theme["group_a"], round_=9)
            out |= block(f"point {i}", lines, LEFT + 60, y, 44, theme["text"])
    return out


def numbers(show, theme):
    items = show["numbers"]
    few(items, 4, "numbers")
    width = min(520, (WIDE + 40) / len(items) - 40)
    left = W / 2 - (len(items) * (width + 40) - 40) / 2
    widest = max(fonts.width(str(value), "sans", 100, 700) for value, _ in items)
    size = max(56, min(100, int(100 * (width - 40) / widest)))
    out = {}
    for i, (value, label) in enumerate(items):
        x = left + i * (width + 40)
        value, label = fit(value, width - 40, size, 1, 700), fit(label, width - 50, 34, 2)
        if i < show["shown"]:
            out[f"slide card {i}"] = rect(x, MIDDLE - 170, width, 340, theme["panel"], round_=24)
            out |= block(f"value {i}", value, x + width / 2, MIDDLE - 45, size, theme["current"], 700, 1)
            out |= block(f"label {i}", label, x + width / 2, MIDDLE + 85, 34, theme["code"], align=1)
    return out


def flow(show, theme):
    items = show["flow"]
    few(items, 5, "boxes")
    gap = 90
    width = min(400, (W - 160 + gap) / len(items) - gap)
    left = W / 2 - (len(items) * (width + gap) - gap) / 2
    out = {}
    for i, item in enumerate(items):
        x, lines = left + i * (width + gap), fit(item, width - 40, 34, 3)
        if i < show["shown"]:
            out[f"slide box {i}"] = rect(x, MIDDLE - 100, width, 200, theme["panel"], round_=20)
            out |= block(f"step {i}", lines, x + width / 2, MIDDLE, 34, theme["text"], align=1)
            if i:
                out[f"slide arrow {i}"] = dict(k="arrow", x=x - gap, y=MIDDLE, th=0.0, d=gap, b=0, r=10, g=10,
                                               c=theme["group_b"])
    return out


def code(show, theme):
    lines = show["code"].rstrip().expandtabs(4).split("\n")
    few(lines, 20, "lines of code")
    size = next((s for s in (32, 28, CODE_SIZE) if max(fonts.width(line, "mono", s) for line in lines) <= WIDE - 60), None)
    if not size:
        raise BugsplainError(f"This line of code is too long for a slide: {max(lines, key=len)[:80]}")
    row = ROW * size / CODE_SIZE
    top = MIDDLE - row * len(lines) / 2
    out = {"slide panel": rect(LEFT, top - 24, WIDE, row * len(lines) + 48, theme["panel"], round_=16)}
    for i, line in enumerate(lines):
        color = {"+": theme["good"], "-": theme["bad"]}.get(line[:1])
        if color:
            out[f"slide change {i}"] = rect(LEFT, top + i * row, WIDE, row, color, 0.14)
        out[f"slide code {i}"] = text(LEFT + 30, top + i * row + row * 0.7, line, size, color or theme["code"], "mono")
    return out


def question(show, theme):
    options = show.get("options", [])
    few(options, 4, "options")
    height = 200 + 100 * len(options)
    top = MIDDLE - height / 2
    out = {"slide edge": rect(LEFT, top, 10, height, theme["current"], round_=5),
           **block("question", fit(show["question"], WIDE - 80, 60, 2, 700), LEFT + 60, top + 80, 60, theme["text"], 700)}
    for i, option in enumerate(options):
        y, lines = top + 225 + i * 100, fit(option, WIDE - 180, 38, 1)
        if i < show["shown"]:
            out[f"slide option {i}"] = rect(LEFT + 60, y - 38, WIDE - 60, 76, theme["panel"], round_=16)
            out |= block(f"option {i}", lines, LEFT + 95, y, 38, theme["current"])
    return out


KINDS = {"title": title, "points": points, "numbers": numbers, "flow": flow, "code": code, "question": question}

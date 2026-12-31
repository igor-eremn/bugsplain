"""Finds fonts on this computer and measures text. Every size here is in pixels."""
from functools import lru_cache

import skia

from .errors import BugsplainError

FAMILIES = {"sans": ("Inter", "Helvetica Neue", "Arial"), "mono": ("JetBrains Mono", "Menlo", "DejaVu Sans Mono")}
chosen = None


@lru_cache
def installed():
    manager = skia.FontMgr()
    return {manager.getFamilyName(i) for i in range(manager.countFamilies())}


def use(family):
    """Use this font for all text except code. None goes back to the usual ones."""
    global chosen
    if family != chosen:
        chosen = family
        font.cache_clear()
        width.cache_clear()


def find(kind):
    if kind == "sans" and chosen:
        return chosen
    return next((family for family in FAMILIES[kind] if family in installed()), None)


@lru_cache(None)
def font(kind, size, weight=400):
    family = find(kind)
    if not family:
        raise BugsplainError(f"No usable font found. Install one of these: {', '.join(FAMILIES[kind])}.")
    style = skia.FontStyle(weight, skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant)
    made = skia.Font(skia.FontMgr().matchFamilyStyle(family, style), size)
    made.setEdging(skia.Font.Edging.kAntiAlias)
    made.setSubpixel(True)
    return made


@lru_cache(None)
def width(text, kind, size, weight=400):
    return font(kind, size, weight).measureText(text)

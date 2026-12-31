"""Profiles: the colors, font, logo and voice of a video. A profile only has to say what is different from midnight."""
import hashlib
import re
from pathlib import Path

import skia
import yaml

from . import fonts
from .errors import BugsplainError, check_known

BUILT_IN = Path(__file__).parent.parent / "profiles"
HOME = Path.home() / ".config" / "bugsplain" / "profiles"
SURFACES = ("background", "panel")
INKS = ("text", "code", "group_a", "group_b", "good", "bad", "current")
OTHER = {"font": None, "logo": None, "voice": "af_heart", "speed": 0.97}
CONTRAST = 3  # the least that WCAG asks for large text
LOGO = (300, 48)  # the most it may take


def folders():
    return Path(".bugsplain") / "profiles", HOME, BUILT_IN


def load(name):
    path = next((folder / f"{name}.yaml" for folder in folders() if (folder / f"{name}.yaml").is_file()), None)
    if not path or not re.fullmatch(r"\w[\w.-]*", name):
        known = sorted({p.stem for folder in folders() for p in folder.glob("*.yaml")})
        raise BugsplainError(f"There is no profile `{name}`. Known: {', '.join(known)}. Your own go in {HOME}.")
    where = f"In the profile {name},"
    own = read(path, where)
    profile = {**OTHER, **read(BUILT_IN / "midnight.yaml", where), **own}
    for key in SURFACES + INKS:
        if not isinstance(profile[key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", profile[key]):
            raise BugsplainError(f'{where} `{key}` has to be a color such as "#FFCC00", in quotes.')
    for ink in INKS:
        for surface in SURFACES:
            ratio = contrast(profile[ink], profile[surface])
            if ratio < CONTRAST:
                raise BugsplainError(f"{where} `{ink}` {profile[ink]} is hard to read on `{surface}` {profile[surface]}: "
                                     f"the contrast is {ratio:.1f}, it needs {CONTRAST}.")
    if type(profile["speed"]) not in (int, float) or not 0.5 <= profile["speed"] <= 2:
        raise BugsplainError(f"{where} `speed` has to be a number from 0.5 to 2.")
    if profile["font"] and profile["font"] not in fonts.installed():
        raise BugsplainError(f"{where} the font {profile['font']} isn't installed on this computer.")
    if profile["logo"]:
        profile["logo"] = load_logo(path.parent / Path(profile["logo"]).expanduser(), where)
    return profile


def read(path, where):
    try:
        found = yaml.safe_load(path.read_text())
    except yaml.YAMLError as error:
        raise BugsplainError(f"{where} the YAML isn't valid: {error}") from None
    if not isinstance(found, dict):
        raise BugsplainError(f"{where} there are no settings.")
    check_known(found, SURFACES + INKS + tuple(OTHER), where)
    return found


def load_logo(path, where):
    image = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(path.read_bytes())) if path.is_file() else None
    if not image:
        raise BugsplainError(f"{where} the logo {path} isn't a PNG or JPEG picture.")
    scale = min(LOGO[0] / image.width(), LOGO[1] / image.height())
    return {"path": str(path.resolve()), "key": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
            "w": round(image.width() * scale), "h": round(image.height() * scale)}


def contrast(one, two):
    """How different two colors are to the eye, from 1 to 21, as WCAG defines it."""
    def light(color):
        parts = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    low, high = sorted((light(one), light(two)))
    return (high + 0.05) / (low + 0.05)

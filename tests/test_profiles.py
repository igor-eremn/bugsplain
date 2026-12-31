import json
import subprocess

import pytest
import skia

from bugsplain import fonts, profiles, render, voice
from bugsplain.cli import main
from bugsplain.errors import BugsplainError
from bugsplain.scene import layout
from test_slides import STORY
from test_voice import Speaker


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A project folder and a home folder with nothing in them."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(profiles, "HOME", tmp_path / "home")
    (tmp_path / "home").mkdir()
    yield tmp_path / "home"
    fonts.use(None)


def write(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.yaml").write_text(text)


def logo(path, width=400, height=100):
    surface = skia.Surface(width, height)
    surface.getCanvas().clear(skia.ColorYELLOW)
    surface.makeImageSnapshot().save(str(path))


def test_a_company_profile_changes_only_what_it_sets(home):
    write(home, "acme", 'background: "#101820"\ncurrent: "#FFCC00"\nvoice: am_michael\nspeed: 1.1')
    acme, plain = profiles.load("acme"), profiles.load("midnight")
    assert (acme["background"], acme["current"], acme["voice"], acme["speed"]) == ("#101820", "#FFCC00", "am_michael", 1.1)
    assert acme["text"] == plain["text"] and plain["voice"] == "af_heart"


def test_the_project_comes_before_the_home_folder(home, tmp_path):
    write(home, "acme", 'text: "#EEEEEE"')
    write(tmp_path / ".bugsplain" / "profiles", "acme", 'text: "#DDDDDD"')
    assert profiles.load("acme")["text"] == "#DDDDDD"


@pytest.mark.parametrize("text, message", [
    ('backgroud: "#000000"', "backgroud.*background"),
    ('text: yellow', "text.*#"),
    ('text: "#222222"', "text.*hard to read"),
    ('background: "#FFFFFF"\npanel: "#EEEEEE"', "hard to read"),
    ("logo: missing.png", "missing.png"),
    ("font: Comic Papyrus", "Comic Papyrus.*installed"),
    ("speed: fast", "speed"),
    ("- a list", "acme"),
])
def test_a_wrong_profile_says_what_to_fix(text, message, home):
    write(home, "acme", text)
    with pytest.raises(BugsplainError, match=message):
        profiles.load("acme")


def test_unknown_profile_lists_the_known_ones(home):
    write(home, "acme", 'text: "#EEEEEE"')
    with pytest.raises(BugsplainError, match="acme.*midnight"):
        profiles.load("nope")
    with pytest.raises(BugsplainError, match="no profile"):
        profiles.load("../acme")


def test_a_light_profile_works_when_its_colors_can_be_read(home):
    write(home, "paper", "\n".join(['background: "#FFFFFF"', 'panel: "#F2F2F2"', 'text: "#111111"', 'code: "#333333"',
                                   'group_a: "#1F5FBF"', 'group_b: "#A34B00"', 'good: "#1B7F3B"', 'bad: "#C02020"', 'current: "#7A5B00"']))
    assert profiles.load("paper")["background"] == "#FFFFFF"


def test_logo_and_profile_named_in_the_story(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(voice, "speaker", lambda name, speed: used.append((name, speed)) or Speaker())
    used = []
    logo(home / "logo.png")
    write(home, "acme", 'background: "#101820"\nlogo: logo.png\nfont: Arial\nvoice: am_michael\nspeed: 1.1')
    folder = tmp_path / ".bugsplain" / "night"
    write(folder, "story", STORY.replace("title: Last night\n", "title: Last night\nprofile: acme\n", 1))
    video = render.Video(folder, None)
    for scene in video.scenes:
        assert (scene["logo"]["w"], scene["logo"]["h"]) == (192, 48)
        assert layout.overlaps(scene) == []
    assert main(["render", "night", "--yes"]) == 0
    assert used == [("am_michael", 1.1)]
    corner = subprocess.run(["ffmpeg", "-v", "error", "-ss", "2", "-i", str(folder / "out.mp4"), "-vf", "crop=2:2:1800:70", "-frames:v", "1",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    assert corner[0] > 200 and corner[1] > 200 and corner[2] < 90  # the logo is in the video
    main(["render", "night", "--yes", "--profile", "midnight", "--voice", "af_sky"])
    assert used[-1] == ("af_sky", 0.97)


def test_a_new_logo_is_drawn_again(home, tmp_path):
    write(home, "acme", "logo: logo.png")
    folder = tmp_path / ".bugsplain" / "night"
    write(folder, "story", STORY)
    logo(home / "logo.png")
    first = render.Video(folder, "acme").key
    logo(home / "logo.png", 404)
    assert render.Video(folder, "acme").key != first

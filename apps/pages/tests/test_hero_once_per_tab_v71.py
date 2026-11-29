"""ILE-7.1 — the home's opening is shown once per tab.

The published technical-storage information (apps/legal/content/cookies/) names one sessionStorage key for the home:
«ile.hero.discovered», value «1», «so that the opening animation of the home page is shown once per tab». ILE-7.0
rewrote the hero and its entrance became CSS alone: the key was no longer written, and the notice described a storage
the site did not use. The behaviour is restored, never the notice edited (a prescribed legal text):

* static/js/src/hero.js writes the key once the opening has played — never under reduced motion, where nothing plays;
* static/js/src/head/head.js reads it BEFORE the first paint (the render-blocking script) and sets html.is-seen-hero;
* the hero's sheet sets the entrance's three clocks to zero there, exactly as reduced motion does: every keyframe ends
  in the frame it starts in, and nothing is ever held hidden.

The browser's side — the same tab, another tab, reduced motion — is in test_browser.py.
"""

from __future__ import annotations

import re

import pytest
from django.conf import settings

ROOT = settings.BASE_DIR
KEY = "ile.hero.discovered"
CLOCKS = ("--motion-enter", "--motion-enter-stagger", "--motion-drift")


def _read(*parts: str) -> str:
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def test_the_key_is_read_before_the_first_paint_and_written_by_the_hero_alone():
    head = _read("static", "js", "src", "head", "head.js")
    built = _read("static", "js", "head.js")
    hero = _read("static", "js", "src", "hero.js")
    assert f'sessionStorage.getItem("{KEY}")' in head, "the render-blocking script reads the key"
    assert KEY in built and "is-seen-" in built, "and its build does (npm run build:js)"
    assert f'setItem("{KEY}"' not in head, "the head script never writes it"
    assert f'const SEEN_KEY = "{KEY}";' in hero and 'sessionStorage.setItem(SEEN_KEY, "1")' in hero
    remember = hero.split("function rememberOpening()", 1)[1].split("\n}\n", 1)[0]
    assert remember.index("reducedMotion()") < remember.index("setItem"), "nothing played: nothing is stored"
    assert "try {" in remember and "catch" in remember, "storage refused: the page works, the opening may play again"


def test_seen_before_the_hero_is_drawn_at_rest_by_three_zero_clocks():
    sheet = re.sub(r"/\*.*?\*/", "", _read("apps", "pages", "static", "pages", "css", "hero-brand.css"), flags=re.S)
    rule = re.search(r"\.is-seen-hero \.hb \{([^}]*)\}", sheet)
    assert rule, "the hero's sheet answers html.is-seen-hero"
    for clock in CLOCKS:
        assert re.search(rf"{clock}: 0ms;", rule.group(1)), clock
    # every animation of the hero runs on those clocks alone: a literal duration would escape the rule (and reduced
    # motion)
    declarations = re.findall(r"\banimation(?:-delay|-duration)?:\s*([^;]+);", sheet)
    assert declarations, "the entrance is the sheet's"
    for declaration in declarations:
        assert "var(--motion-" in declaration, declaration
        assert not re.search(r"\b\d+(?:\.\d+)?m?s\b", re.sub(r"var\([^)]*\)", "", declaration)), declaration


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_published_notice_names_the_key_the_site_uses(lang):
    notice = _read("apps", "legal", "content", "cookies", f"{lang}.txt")
    assert f"### {KEY} (sessionStorage)" in notice, lang

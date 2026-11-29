"""
ILE-7.2 — «Area privati»: the categories' search and filters in a browser (the owner's corrective mandate of 29 Nov
2026, §14). Chromium, both directions: the tools appear once the module runs; a family's chip keeps that family alone
and says how many categories are shown; a word (accents folded) keeps the categories whose name holds it; nothing
found says so and offers one button that clears everything and gives the field the focus back; the chips are reached
and pressed from the keyboard; the page never scrolls sideways; reduced motion changes nothing of the result.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

STATE = """() => ({
  tools: !document.querySelector('[data-filtro-tools]').hidden,
  shown: document.querySelectorAll('[data-categoria]:not([hidden])').length,
  families: [...document.querySelectorAll('[data-famiglia]:not([hidden])')].map((f) => f.dataset.famiglia),
  status: document.querySelector('[data-filtro-status]').hidden ? '' : document.querySelector('[data-filtro-status]').textContent,
  empty: !document.querySelector('[data-filtro-empty]').hidden,
  pressed: [...document.querySelectorAll('[data-filtro-chip]')].map((b) => b.getAttribute('aria-pressed')),
  filtered: document.querySelector('[data-categories]').hasAttribute('data-filtered'),
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
})"""
#: a word of one family's categories, typed without its accent where it has one, and how many names hold it
WORDS = {"fr": ("etudes", 1), "it": ("lavoro", 3), "ar": ("العمل", 3)}


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        try:
            instance = p.chromium.launch()
        except Exception as exc:  # pragma: no cover - browser not installed
            pytest.skip(f"Chromium not available: {exc}")
        yield instance
        instance.close()


@pytest.mark.parametrize("lang", ["fr", "it", "ar"])
@pytest.mark.parametrize("width", [390, 1440])
def test_a_category_is_found_by_its_family_or_by_a_word(browser, live_server, seeded, lang, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server.url}/{lang}/parcours/", wait_until="networkidle")
        rest = page.evaluate(STATE)
        assert rest["tools"] and rest["shown"] == 14 and len(rest["families"]) == 3 and not rest["filtered"], rest
        assert rest["status"] == "" and not rest["empty"] and rest["over"] <= 0, rest
        # a family's chip: that family alone, the count said
        page.locator("[data-filtro-chip='work']").click()
        chip = page.evaluate(STATE)
        assert chip["families"] == ["work"] and chip["shown"] == 6 and chip["filtered"], chip
        assert chip["pressed"] == ["false", "true", "false", "false"] and "6" in chip["status"], chip
        assert chip["over"] <= 0, chip
        # every category again, then a word
        page.locator("[data-filtro-chip='']").click()
        word, expected = WORDS[lang]
        page.fill("[data-filtro-search]", word)
        found = page.evaluate(STATE)
        assert found["shown"] == expected and str(expected) in found["status"] and not found["empty"], (word, found)
        # nothing found: said, with one way back
        page.fill("[data-filtro-search]", "zzzzzz")
        none = page.evaluate(STATE)
        assert none["shown"] == 0 and none["families"] == [] and none["empty"] and none["status"], none
        page.locator("[data-filtro-reset]").click()
        back = page.evaluate(STATE)
        assert back["shown"] == 14 and back["status"] == "" and not back["empty"] and not back["filtered"], back
        assert page.evaluate("document.activeElement.matches('[data-filtro-search]')"), "the field has the focus back"
        assert page.input_value("[data-filtro-search]") == ""
        assert errors == []
    finally:
        context.close()


def test_the_chips_are_pressed_from_the_keyboard_and_reduced_motion_changes_nothing(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/parcours/", wait_until="networkidle")
        page.focus("[data-filtro-search]")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.dataset.filtroChip") == "", "the first chip follows the field"
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.dataset.filtroChip") == "study_family"
        ring = page.evaluate(
            "(() => { const cs = getComputedStyle(document.activeElement);"
            " return cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2; })()"
        )
        assert ring, "the chip shows the keyboard where it is"
        page.keyboard.press("Enter")
        state = page.evaluate(STATE)
        assert state["families"] == ["study_family"] and state["shown"] == 4, state
        assert state["pressed"] == ["false", "false", "true", "false"], state
        assert page.evaluate(MOVING) == 0, "under reduced motion nothing moves"
        box = page.evaluate(
            "(() => { const r = document.activeElement.getBoundingClientRect(); return [r.width, r.height]; })()"
        )
        assert box[0] >= 44 and box[1] >= 40, box
    finally:
        context.close()


MOVING = """() => document.getAnimations().filter((a) => a.effect && a.effect.target
  && a.effect.target.matches('[data-filtro-item]')).length"""


def test_the_address_names_the_family_and_a_link_opens_the_page_on_it(browser, live_server, seeded):
    """The home's explorer leads to /parcours/#privati-work …: the page opens on that family. A chip pressed afterwards
    rewrites the address in place — no new history entry, no jump — and «every category» clears it; a family chosen
    with a chip rearranges the list in motion (the items glide), a family chosen by the address at load does not."""
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/parcours/#privati-study_family", wait_until="networkidle")
        state = page.evaluate(STATE)
        assert state["families"] == ["study_family"] and state["shown"] == 4, state
        assert state["pressed"] == ["false", "false", "true", "false"], state
        assert page.evaluate(MOVING) == 0, "at load the list is where it is"
        length = page.evaluate("history.length")
        page.locator("[data-filtro-chip='work']").click()
        assert page.evaluate(MOVING) > 0, "a chosen family arrives in motion"
        assert page.evaluate("location.hash") == "#privati-work" and page.evaluate("history.length") == length
        page.locator("[data-filtro-chip='']").click()
        assert page.evaluate("location.hash") == "" and page.evaluate(STATE)["shown"] == 14
        assert page.evaluate("history.length") == length
    finally:
        context.close()


def test_without_javascript_every_category_is_there_and_no_tool_is_drawn(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/parcours/", wait_until="load")
        assert page.locator("[data-categoria]").count() == 14
        assert page.locator("[data-categoria]:visible").count() == 14
        assert page.locator("[data-filtro-tools]:visible").count() == 0
        assert page.locator("[data-filtro-status]:visible").count() == 0
    finally:
        context.close()

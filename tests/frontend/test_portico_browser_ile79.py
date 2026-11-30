"""
ILE-7.9 — the letterhead's panels in a browser (Chromium). The owner's directive of 30 Nov 2026, §2 and §10:
«transizioni coordinate dei mega menu … passaggio fluido tra contenuti … evidenziazione dinamica … mantieni reduced
motion, progressive enhancement, accessibilità, CSP e performance».

What is held here:
  * a fine pointer opens a door; the scene (nav/scena.js, through the engine's one door) is fetched once, never from the
    keyboard and never under reduced motion;
  * the plate of a group comes under the row the hand reaches and glides to the next (Element.prototype.animate is
    counted where the move is made, not timed), mirrored in Arabic;
  * a door change leaves the old content as an inert copy that goes away: once settled, nothing is left — no copy, no
    inline style on the stage, nothing running;
  * the keyboard model is the one it was (Enter opens, ArrowDown reaches the first row, Escape closes and gives the
    focus back to the door);
  * under reduced motion the panel opens and switches at once, with nothing animated;
  * the phone's sheet holds the same groups and the same feature card; every photograph loads, with no console error
    and no failed request (the CSP included).
The labels' contrast in every state of these panels is measured by tests/frontend/test_contrast_states_browser_ile77.py
(it opens every door of the letterhead and measures each new kind of link in it).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

DOOR = ".site-header button.main-nav__door"
COUNT = """() => { window.__moves = 0; window.__ghosts = 0;
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (...args) { if (this.closest && this.closest('.portico')) window.__moves += 1; return animate.apply(this, args); };
  new MutationObserver((records) => { for (const record of records) for (const node of record.addedNodes)
    if (node.classList && node.classList.contains('portico__ghost')) window.__ghosts += 1; })
    .observe(document.body, {childList: true, subtree: true}); }"""
LEFT = """() => ({ghosts: document.querySelectorAll('.portico__ghost').length,
  styled: [...document.querySelectorAll('.portico[style*="opacity"], .portico[style*="transform"], .portico__ghost')].length,
  running: document.getAnimations().filter((a) => a.playState === 'running' && a.effect && a.effect.target
    && a.effect.target.closest && a.effect.target.closest('.portico')).length})"""
PLATE = """(id) => { const panel = document.getElementById(id); const plate = panel.querySelector('.portico__plate.is-on');
  if (!plate) return null; const link = panel.querySelector('.portico__link:hover') || document.activeElement;
  const a = plate.getBoundingClientRect(); const b = link.getBoundingClientRect();
  return {dx: Math.abs(a.left - b.left), dy: Math.abs(a.top - b.top), dw: Math.abs(a.width - b.width)}; }"""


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


def _page(browser, url, *, width=1440, height=900, motion="no-preference", touch=False):
    context = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion=motion, has_touch=touch
    )
    page = context.new_page()
    seen = {"errors": [], "scripts": [], "failed": []}
    page.on("pageerror", lambda error: seen["errors"].append(str(error)))
    page.on("console", lambda message: seen["errors"].append(message.text) if message.type == "error" else None)
    page.on("response", lambda r: seen["failed"].append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on(
        "response",
        lambda r: seen["scripts"].append(r.url.split("?")[0].rsplit("/", 1)[-1]) if r.url.endswith(".js") else None,
    )
    page.goto(url, wait_until="networkidle")
    page.evaluate("async () => { await document.fonts.ready }")
    page.evaluate(COUNT)
    return context, page, seen


def _settle(page, ms=900):
    page.wait_for_timeout(ms)
    page.wait_for_function("() => !document.querySelector('.portico__ghost')", timeout=3000)


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_pointer_opens_glides_switches_and_leaves_nothing(browser, live_server, seeded, phase3_open, lang):
    context, page, seen = _page(browser, f"{live_server.url}/{lang}/")
    try:
        doors = page.locator(DOOR)
        first = doors.nth(0)
        first.hover()
        page.wait_for_function(
            "(d) => document.querySelector(d).getAttribute('aria-expanded') === 'true'", arg=DOOR, timeout=3000
        )
        page.wait_for_function("() => document.querySelector('nav[data-scena]')", timeout=5000)
        assert sum(name.startswith("scena-") for name in seen["scripts"]) == 1, seen["scripts"]
        panel_id = first.get_attribute("aria-controls")
        _settle(page, 500)
        rows = page.locator(f"#{panel_id} .portico__link")
        rows.nth(0).hover()
        page.wait_for_timeout(500)
        got = page.evaluate(PLATE, panel_id)
        assert got and got["dx"] <= 2 and got["dy"] <= 2 and got["dw"] <= 2, got
        before = page.evaluate("window.__moves")
        rows.nth(1).hover()
        page.wait_for_timeout(700)
        assert page.evaluate("window.__moves") > before, "the plate did not glide"
        got = page.evaluate(PLATE, panel_id)
        assert got and got["dx"] <= 2 and got["dy"] <= 2, got

        # a door change: the old content leaves as an inert copy, gone once settled
        second = doors.nth(1)
        second.hover()
        page.wait_for_function(
            "(d) => document.querySelectorAll(d)[1].getAttribute('aria-expanded') === 'true'", arg=DOOR, timeout=3000
        )
        assert first.get_attribute("aria-expanded") == "false"
        _settle(page)
        assert page.evaluate("window.__ghosts") >= 1
        assert page.evaluate(LEFT) == {"ghosts": 0, "styled": 0, "running": 0}
        opened = page.locator(f"#{second.get_attribute('aria-controls')}")
        assert opened.is_visible() and page.locator(".portico__plate.is-on").count() == 0
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        assert second.get_attribute("aria-expanded") == "false"
        assert not seen["errors"] and not seen["failed"], seen
    finally:
        context.close()


def test_the_keyboard_model_is_kept_and_fetches_no_scene(browser, live_server, seeded, phase3_open):
    context, page, seen = _page(browser, f"{live_server.url}/it/")
    try:
        door = page.locator(DOOR).nth(0)
        door.focus()
        page.keyboard.press("Enter")
        page.wait_for_timeout(400)
        assert door.get_attribute("aria-expanded") == "true"
        page.keyboard.press("ArrowDown")
        assert page.evaluate("document.activeElement.classList.contains('portico__link')")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        assert door.get_attribute("aria-expanded") == "false"
        assert page.evaluate("document.activeElement === document.querySelector('" + DOOR + "')")
        assert not any(name.startswith("scena-") for name in seen["scripts"]), seen["scripts"]
    finally:
        context.close()


def test_under_reduced_motion_the_panels_open_and_switch_at_once(browser, live_server, seeded, phase3_open):
    context, page, seen = _page(browser, f"{live_server.url}/it/", motion="reduce")
    try:
        doors = page.locator(DOOR)
        doors.nth(0).hover()
        page.wait_for_function(
            "(d) => document.querySelector(d).getAttribute('aria-expanded') === 'true'", arg=DOOR, timeout=3000
        )
        doors.nth(1).hover()
        page.wait_for_function(
            "(d) => document.querySelectorAll(d)[1].getAttribute('aria-expanded') === 'true'", arg=DOOR, timeout=3000
        )
        page.wait_for_timeout(150)
        assert page.evaluate("window.__moves") == 0 and page.evaluate("window.__ghosts") == 0
        assert page.evaluate(LEFT)["running"] == 0
        assert not any(name.startswith("scena-") for name in seen["scripts"]), seen["scripts"]
    finally:
        context.close()


def test_every_photograph_of_the_panels_loads(browser, live_server, seeded, phase3_open):
    context, page, seen = _page(browser, f"{live_server.url}/it/")
    try:
        doors = page.locator(DOOR)
        for n in range(doors.count()):
            door = doors.nth(n)
            if not door.is_visible():
                continue
            door.click()
            page.wait_for_timeout(500)
            panel = door.get_attribute("aria-controls")
            page.wait_for_function(
                "(id) => { const i = document.querySelector('#' + id + ' img.portico__photo'); return i && i.complete && i.naturalWidth > 0; }",
                arg=panel,
                timeout=5000,
            )
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)
        assert not seen["errors"] and not seen["failed"], seen
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_phone_sheet_holds_the_same_groups_and_feature(browser, live_server, seeded, phase3_open, lang):
    context, page, seen = _page(browser, f"{live_server.url}/{lang}/", width=390, height=844, touch=True)
    try:
        page.locator("a.nav-toggle[data-overlay-open]").click()
        page.wait_for_timeout(500)
        summaries = page.locator("#nav-sheet summary.nav-sheet__row")
        for n in range(summaries.count()):
            summaries.nth(n).click()
            page.wait_for_timeout(350)
            details = page.locator("#nav-sheet details.nav-sheet__door").nth(n)
            # a panel of two groups shows both headings (Privati, Aziende, Chi siamo); a panel of one group (the
            # institutions', the universities') has its rows alone, as in the bar
            groups = details.locator("ul.portico__entries")
            titles = details.locator(".portico__group-title")
            assert groups.count() in (1, 2) and titles.count() == (groups.count() if groups.count() == 2 else 0)
            assert all(titles.nth(k).is_visible() for k in range(titles.count()))
            assert details.locator(".portico__link").count() >= 2
            feature = details.locator("a.nav-sheet__feature")
            assert feature.count() == 1
            feature.scroll_into_view_if_needed()
            page.wait_for_function(
                "(n) => { const i = document.querySelectorAll('#nav-sheet details.nav-sheet__door')[n].querySelector('img.nav-sheet__photo');"
                " return i && i.complete && i.naturalWidth > 0; }",
                arg=n,
                timeout=5000,
            )
            box = feature.bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= 390, box
            summaries.nth(n).click()
            page.wait_for_timeout(250)
        assert not seen["errors"] and not seen["failed"], seen
    finally:
        context.close()

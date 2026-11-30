"""
ILE-7.7 — no label ever goes out (the owner's directive of 30 Nov 2026, §2: «durante il passaggio del mouse su alcuni
pulsanti il testo diventa poco visibile … Non deve mai accadere che il colore del testo o dell'icona diventi simile a
quello dello sfondo. Verifica anche la leggibilità durante le transizioni, non soltanto nello stato finale … Verifica
il contrasto effettivo con Playwright, includendo hover, tastiera, touch e reduced motion»).

What was wrong (measured before the correction on 24 pages, 4 478 states): the base sheet painted every hovered link
in the light ground's accent at a specificity above a component's own ink — «Vedi l'area» in the mega-menu read 1.60:1
on its night tile, the promoter's address 2.05:1, and the home's two calls, whose sheet restated a light ink for a pill
that had become paper, 1.02:1: white on white.

What is held here, in a real browser, on the public pages a visitor meets first — buttons, calls, the hero's doors,
the cards' links, chips and filters, the menu and what it opens, the language switch, the questionnaire's start:

  * in NO state is a label closer than 3:1 to what is painted behind it — at rest, under the pointer AT 25 %, 50 %
    and 75 % OF ITS TRANSITION and at its end, under the press, under the keyboard's focus, and in the state a
    finger's tap leaves once what it set off has settled;
  * a state the person causes never reads worse than WCAG AA unless the element's rest state already does;
  * the keyboard's focus draws a ring;
  * the same under reduced motion, and on an Arabic page.

The measure is the page's own paint (tests/frontend/contrast.py): gradients, overlays, pseudo-elements and inherited
colours are all counted, and a transition is set to a fraction of its time rather than waited for.
"""

from __future__ import annotations

import datetime as dt

import pytest

from tests.frontend import contrast

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

DESKTOP = (1440, 900)
PHONE = (390, 844)
#: the pages of the first visit, gate G3 closed (production today)
PAGES = [
    "/it/",
    "/it/parcours/",
    "/it/entreprises/",
    "/it/le-projet/",
    "/it/contact/",
    "/it/orientation/",
    "/it/cooperation-internationale/",
    "/it/collaboration/institutions/",
]
OPEN_PAGES = ["/it/", "/it/parcours/", "/it/parcours/salaried_work/", "/it/faq/", "/it/institutions/"]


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


@pytest.fixture
def phase3_live(set_flag, monkeypatch):
    """Gate G3 open for the live server without freezegun (a frozen monotonic clock stalls Playwright)."""
    from core import clock, flags

    monkeypatch.setattr(clock, "now", lambda: dt.datetime(2026, 10, 3, 10, 0, tzinfo=dt.UTC))
    set_flag("phase3_public", True, enabled_from=dt.datetime(2026, 10, 2, tzinfo=dt.UTC))
    flags.invalidate()
    yield
    flags.invalidate()


def _measure(browser, base, paths, size, *, motion="no-preference", touch=False, menus=False):
    context = browser.new_context(
        viewport={"width": size[0], "height": size[1]},
        device_scale_factor=1,
        reduced_motion=motion,
        has_touch=touch,
        is_mobile=touch,
    )
    context.add_init_script(contrast.NO_NAVIGATION)
    seen: set[str] = set()
    bad: list[str] = []
    errors: list[str] = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        for path in paths:
            page.goto(base + path, wait_until="networkidle")
            bad += contrast.failures(page, path, size, seen, touch=touch)
            if menus:
                # what a click opens in the letterhead: each door's panel, the language switch
                openers = page.locator('.site-header [popovertarget], .site-header button[aria-expanded="false"]')
                for n in range(openers.count()):
                    opener = openers.nth(n)
                    if not opener.is_visible():
                        continue
                    opener.click()
                    page.wait_for_timeout(450)
                    bad += contrast.failures(page, f"{path} ▸ menu {n + 1}", size, seen, touch=touch)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(250)
    finally:
        context.close()
    return bad, len(seen), errors


def test_no_label_goes_out_at_rest_under_the_pointer_in_a_transition_under_the_press_or_the_keyboard(
    browser, live_server, seeded
):
    bad, kinds, errors = _measure(browser, live_server.url, PAGES, DESKTOP)
    assert bad == [], "\n".join(bad)
    assert kinds >= 45, f"only {kinds} kinds of interactive element were found: the pages did not render"
    assert errors == []


def test_what_the_menus_open_is_legible_in_every_state(browser, live_server, seeded):
    bad, kinds, errors = _measure(browser, live_server.url, ["/it/"], DESKTOP, menus=True)
    assert bad == [], "\n".join(bad)
    assert kinds >= 20 and errors == []


def test_with_the_pathways_gate_open_the_same_holds(browser, live_server, seeded, phase3_live):
    bad, kinds, errors = _measure(browser, live_server.url, OPEN_PAGES, DESKTOP)
    assert bad == [], "\n".join(bad)
    assert kinds >= 45 and errors == []


def test_on_an_arabic_page_the_same_holds(browser, live_server, seeded):
    bad, kinds, errors = _measure(browser, live_server.url, ["/ar/", "/ar/parcours/", "/ar/entreprises/"], DESKTOP)
    assert bad == [], "\n".join(bad)
    assert kinds >= 25 and errors == []


def test_under_reduced_motion_every_state_lands_legible(browser, live_server, seeded):
    bad, kinds, errors = _measure(browser, live_server.url, ["/it/", "/it/entreprises/"], DESKTOP, motion="reduce")
    assert bad == [], "\n".join(bad)
    assert kinds >= 20 and errors == []


def test_under_a_finger_a_tap_leaves_every_label_legible(browser, live_server, seeded):
    """A phone: no pointer hovers, and a tap must not leave a control in a state that reads worse than at rest."""
    bad, kinds, errors = _measure(
        browser, live_server.url, ["/it/", "/it/entreprises/", "/it/orientation/"], PHONE, touch=True
    )
    assert bad == [], "\n".join(bad)
    assert kinds >= 20 and errors == []


def test_the_measure_itself_sees_a_label_that_goes_out(browser, live_server, seeded):
    """The helper is not blind: a link given a colour next to its ground's under the pointer is reported — the defect
    this module exists for, reproduced on the hero's text links (a style rule added through the CSSOM, which the CSP
    allows)."""
    context = browser.new_context(viewport={"width": DESKTOP[0], "height": DESKTOP[1]}, device_scale_factor=1)
    context.add_init_script(contrast.NO_NAVIGATION)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/", wait_until="networkidle")
        page.evaluate(
            """() => { const sheet = new CSSStyleSheet();
              sheet.replaceSync('a.hb__link:hover, a.hb__link:hover * { color: rgb(250, 250, 248) }');
              document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet]; }"""
        )
        bad = contrast.failures(page, "/it/", DESKTOP, set())
        assert any("[hover]" in line and "a.hb__link" in line for line in bad), bad[:5]
    finally:
        context.close()

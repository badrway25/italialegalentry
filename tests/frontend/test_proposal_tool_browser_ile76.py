"""
ILE-7.6 — the collaboration pages' «compose your proposal» in a browser (Chromium, both directions, both pages). A row is
ticked with the pointer or the space bar; the panel counts, lists the chosen rows as removable chips (in the page's own
order), removes one, clears all, composes the mail to the site's one address (subject and body in the page's language) and
copies the list; reduced motion changes nothing of the result; without script the band is the plain list with the note;
no horizontal overflow, no console error. The composer is the businesses' one (static/js/src/aziende.js).
"""

from __future__ import annotations

import os
from urllib.parse import parse_qs, unquote, urlparse

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

PATHS = {"institution": "collaboration/institutions/", "university": "collaboration/universites-formation/"}
# three rows ticked out of the list's order, and the same three in the list's order
PICK = {"institution": ("exchange", "professional", "pilot"), "university": ("titles", "language", "vocational")}
ORDER = {"institution": ("professional", "pilot", "exchange"), "university": ("language", "vocational", "titles")}

STATE = """() => ({
  rows: document.querySelectorAll('#domaines .imprese-aree__voce').length,
  ticked: [...document.querySelectorAll('#domaines [data-aziende-area]')].filter((b) => b.checked).map((b) => b.id),
  count: document.querySelector('#domaines [data-aziende-count]').textContent.trim(),
  chips: [...document.querySelectorAll('#domaines [data-aziende-chosen] button')].map((b) => b.getAttribute('aria-label')),
  empty: !document.querySelector('#domaines [data-aziende-empty]').hidden,
  full: !document.querySelector('#domaines [data-aziende-full]').hidden,
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  note: !!document.querySelector('#domaines p[data-notice]') && document.querySelector('#domaines p[data-notice]').offsetHeight > 0,
})"""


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


def _until(page, check, ms=3000):
    """Poll a condition from Python: the page's CSP forbids the string evaluation of `wait_for_function`."""
    waited = 0
    while not check():
        assert waited < ms, "the condition never held"
        page.wait_for_timeout(50)
        waited += 50


@pytest.mark.parametrize("kind", ["institution", "university"])
@pytest.mark.parametrize("lang", ["it", "ar"])
@pytest.mark.parametrize("width", [390, 1440])
def test_a_proposal_is_composed_listed_removed_cleared_and_mailed(browser, live_server, seeded, lang, kind, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{live_server.url}/{lang}/{PATHS[kind]}", wait_until="networkidle")
        rest = page.evaluate(STATE)
        assert rest["rows"] == 6 and rest["ticked"] == [] and rest["empty"] and not rest["full"], rest
        assert rest["over"] <= 0 and rest["note"], rest
        assert page.locator("#domaines .imprese-aree__selezione-testo").is_visible()
        # ticks with the pointer; the chips follow the list's order, not the order of the ticks
        for key in PICK[kind]:
            page.locator(f"#dominio-{key}").click()
        ticked = page.evaluate(STATE)
        assert ticked["ticked"] == [f"dominio-{k}" for k in ORDER[kind]], ticked
        assert len(ticked["chips"]) == 3 and ticked["full"] and not ticked["empty"] and "3" in ticked["count"], ticked
        assert ticked["over"] <= 0
        # the mail: the site's one address, the audience's subject, the rows one per line, in the page's language
        href = page.get_attribute("#domaines [data-aziende-mail]", "href")
        parsed = urlparse(href)
        query = parse_qs(parsed.query)
        root = page.locator("#domaines [data-aziende]")
        assert parsed.path == root.get_attribute("data-email") and "@" in parsed.path
        assert query["subject"][0] == root.get_attribute("data-subject")
        lines = unquote(parsed.query.split("body=", 1)[1]).split("\n")
        labels = [" ".join(page.locator(f"label[for='dominio-{k}']").inner_text().split()) for k in ORDER[kind]]
        assert lines[0] == root.get_attribute("data-intro") and lines[1] == "" and lines[-2] == ""
        assert lines[-1] == root.get_attribute("data-outro")
        assert [line[2:] for line in lines if line.startswith("- ")] == labels, lines
        # remove one with the chip's own button, named «Retirer : …»
        page.locator("#domaines [data-aziende-chosen] button").first.click()
        removed = page.evaluate(STATE)
        assert removed["ticked"] == [f"dominio-{k}" for k in ORDER[kind][1:]] and len(removed["chips"]) == 2, removed
        # clear all: the panel says its call again and the focus is on its title
        page.locator("#domaines [data-aziende-clear]").click()
        cleared = page.evaluate(STATE)
        assert cleared["ticked"] == [] and cleared["empty"] and not cleared["full"] and cleared["chips"] == []
        assert cleared["count"] == rest["count"]
        assert page.evaluate("document.activeElement.id") == "proposta-selezione"
        assert errors == []
    finally:
        context.close()


@pytest.mark.parametrize("kind", ["institution", "university"])
def test_the_tool_is_used_with_the_keyboard_alone_and_under_reduced_motion(browser, live_server, seeded, kind):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/{PATHS[kind]}", wait_until="networkidle")
        first = page.locator("#domaines [data-aziende-area]").first
        first.focus()
        ring = page.evaluate(
            "(() => { const cs = getComputedStyle(document.activeElement.parentElement.querySelector('.imprese-aree__spunta'));"
            " return cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2; })()"
        )
        assert ring, "the tick shows the keyboard where it is"
        page.keyboard.press("Space")
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        page.keyboard.press("Space")
        state = page.evaluate(STATE)
        assert len(state["ticked"]) == 2 and "2" in state["count"], state
        # the chip's button: Enter removes it and the focus goes to the next chip
        page.locator("#domaines [data-aziende-chosen] button").first.focus()
        page.keyboard.press("Enter")
        assert len(page.evaluate(STATE)["ticked"]) == 1
        assert page.evaluate("document.activeElement.closest('[data-aziende-chosen]') !== null")
        assert (
            page.evaluate(
                "document.getAnimations().filter((a) => a.effect && a.effect.target && a.effect.target.closest('#domaines')).length"
            )
            == 0
        ), "under reduced motion nothing moves"
        for sel in ("#domaines [data-aziende-clear]", "#domaines [data-aziende-chosen] button"):
            assert page.locator(sel).first.bounding_box()["height"] >= 40, sel
    finally:
        context.close()


def test_the_list_is_copied_and_the_panel_says_so(browser, live_server, seeded):
    context = browser.new_context(
        viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"]
    )
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/{PATHS['institution']}", wait_until="networkidle")
        page.locator("#dominio-forum").click()
        assert page.locator("#domaines [data-aziende-copy]").is_visible()
        page.locator("#domaines [data-aziende-copy]").click()
        _until(page, lambda: page.locator("#domaines [data-aziende-count]").inner_text().strip() == "Elenco copiato")
        text = page.evaluate("navigator.clipboard.readText()")
        assert text.splitlines()[0] == "Buongiorno, desideriamo proporre una collaborazione sui seguenti ambiti:"
        assert "- Il Forum Vénétie–Maroc" in text.splitlines() and text.splitlines()[-1] == "Cordiali saluti"
        _until(page, lambda: "1" in page.locator("#domaines [data-aziende-count]").inner_text(), 5000)
    finally:
        context.close()


@pytest.mark.parametrize("kind", ["institution", "university"])
def test_without_javascript_the_band_is_the_plain_list_with_the_note(browser, live_server, seeded, kind):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/{PATHS[kind]}", wait_until="load")
        assert page.locator("#domaines .imprese-aree__voce:visible").count() == 6
        assert (
            page.locator("#domaines .imprese-aree__casella:visible, #domaines .imprese-aree__spunta:visible").count()
            == 0
        )
        assert (
            page.locator("#domaines .imprese-aree__selezione:visible, #domaines [data-aziende-dock]:visible").count()
            == 0
        )
        assert page.locator("#domaines p[data-notice]:visible").count() == 1
        assert page.locator("#formulaire:visible").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_on_a_phone_the_count_stays_in_view_while_rows_are_ticked(browser, live_server, seeded, lang):
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/{lang}/{PATHS['institution']}", wait_until="networkidle")
        bar = "#domaines [data-aziende-dock]"
        assert page.locator(bar).is_hidden(), "nothing chosen: no bar"
        first = page.locator("#domaines [data-aziende-area]").first
        first.scroll_into_view_if_needed()
        first.check()
        _until(
            page,
            lambda: (
                page.locator(bar).is_visible() and page.locator(bar).evaluate("(e) => e.getAnimations().length") == 0
            ),
        )
        box = page.locator(bar).bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 844, box
        assert page.locator("#domaines [data-aziende-dock-count]").inner_text().strip() == (
            page.locator("#domaines [data-aziende-count]").inner_text().strip()
        )
        page.locator("#domaines [data-aziende-clear]").click()
        assert page.locator(bar).is_hidden()
    finally:
        context.close()

"""
ILE-7.2 — «Area aziende», «compose your request», in a browser (Chromium, both directions). The groups' chips keep one
group; an area is ticked with the pointer or the space bar; the panel counts, lists the chosen areas as removable chips
(in the owner's order), removes one, clears all, composes the mail to the site's one address and copies the list; reduced
motion changes nothing of the result; without script the band is the plain list with the owner's call and note.
"""

from __future__ import annotations

import os
from urllib.parse import parse_qs, unquote, urlparse

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

STATE = """() => ({
  shown: [...document.querySelectorAll('#aree [data-filtro-item]')].filter((e) => !e.hidden).length,
  ticked: [...document.querySelectorAll('#aree [data-aziende-area]')].filter((b) => b.checked).map((b) => b.id),
  count: document.querySelector('[data-aziende-count]').textContent.trim(),
  chips: [...document.querySelectorAll('[data-aziende-chosen] button')].map((b) => b.getAttribute('aria-label')),
  empty: !document.querySelector('[data-aziende-empty]').hidden,
  full: !document.querySelector('[data-aziende-full]').hidden,
  pressed: [...document.querySelectorAll('#aree [data-filtro-chip]')].map((b) => b.getAttribute('aria-pressed')),
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  note: !!document.querySelector('#aree p[data-notice]') && document.querySelector('#aree p[data-notice]').offsetHeight > 0,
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


@pytest.mark.parametrize("lang", ["it", "ar"])
@pytest.mark.parametrize("width", [390, 1440])
def test_the_areas_are_filtered_ticked_listed_removed_cleared_and_mailed(browser, live_server, seeded, lang, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server.url}/{lang}/entreprises/", wait_until="networkidle")
        rest = page.evaluate(STATE)
        assert rest["shown"] == 11 and rest["ticked"] == [] and rest["empty"] and not rest["full"], rest
        assert rest["pressed"] == ["true", "false", "false", "false"] and rest["over"] <= 0 and rest["note"], rest
        # the owner's call is drawn once: in the panel, not under the statement, while the script runs
        assert page.locator(".imprese-aree__invito").is_hidden()
        assert page.locator(".imprese-aree__selezione-testo").is_visible()
        # a group keeps its areas
        page.locator("[data-filtro-chip='conformita']").click()
        group = page.evaluate(STATE)
        assert group["shown"] == 4 and group["pressed"] == ["false", "false", "true", "false"], group
        assert page.evaluate("location.hash") == "#aree-conformita"
        page.locator("[data-filtro-chip='']").click()
        assert page.evaluate(STATE)["shown"] == 11
        # ticks, with the pointer; the chips follow the list's (the owner's) order, not the order of the ticks
        page.locator("#area-scadenze").click()
        page.locator("#area-nulla-osta").click()
        page.locator("#area-formazione").click()
        ticked = page.evaluate(STATE)
        assert ticked["ticked"] == ["area-nulla-osta", "area-formazione", "area-scadenze"], ticked
        assert len(ticked["chips"]) == 3 and ticked["full"] and not ticked["empty"], ticked
        assert "3" in ticked["count"], ticked
        order = page.evaluate("[...document.querySelectorAll('[data-aziende-chosen] li')].length")
        assert order == 3 and ticked["over"] <= 0
        # the mail: the site's one address, the subject of the contact page, the areas one per line
        href = page.get_attribute("[data-aziende-mail]", "href")
        assert href.startswith("mailto:")
        parsed = urlparse(href)
        query = parse_qs(parsed.query)
        assert "@" in parsed.path and query["subject"][0].startswith("Italy Legal Entry — ")
        lines = unquote(parsed.query.split("body=", 1)[1]).split("\n")
        labels = [
            " ".join(page.locator(f"label[for='area-{k}']").inner_text().split())
            for k in ("nulla-osta", "formazione", "scadenze")
        ]
        assert [line[2:] for line in lines if line.startswith("- ")] == labels, lines
        assert lines[0] and lines[-1] and lines[1] == "" and lines[-2] == ""
        # remove one, with the chip's own button (named «Retirer : …»)
        page.locator("[data-aziende-chosen] button").first.click()
        removed = page.evaluate(STATE)
        assert removed["ticked"] == ["area-formazione", "area-scadenze"] and len(removed["chips"]) == 2, removed
        # clear all: the panel says the call again
        page.locator("[data-aziende-clear]").click()
        cleared = page.evaluate(STATE)
        assert cleared["ticked"] == [] and cleared["empty"] and not cleared["full"] and cleared["chips"] == []
        assert cleared["count"] == rest["count"], "back to the count of nothing chosen"
        assert page.evaluate("document.activeElement.id") == "aree-selezione"
        assert errors == []
    finally:
        context.close()


def test_the_tool_is_used_with_the_keyboard_alone(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/entreprises/", wait_until="networkidle")
        page.locator("[data-filtro-chip='']").focus()
        for _ in range(3):
            page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.dataset.filtroChip") == "formazione"
        page.keyboard.press("Enter")
        assert page.evaluate(STATE)["shown"] == 3
        page.keyboard.press("Tab")  # the first visible area's checkbox
        assert page.evaluate("document.activeElement.id") == "area-formazione"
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
        assert state["ticked"] == ["area-formazione", "area-internazionalizzazione"], state
        assert page.evaluate("document.querySelectorAll('.imprese-aree__voce:not([hidden])').length") == 3
        # the chip's button: focus, Enter removes it and the focus goes to the next chip
        page.locator("[data-aziende-chosen] button").first.focus()
        page.keyboard.press("Enter")
        after = page.evaluate(STATE)
        assert after["ticked"] == ["area-internazionalizzazione"], after
        assert page.evaluate("document.activeElement.closest('[data-aziende-chosen]') !== null")
        assert (
            page.evaluate(
                "document.getAnimations().filter((a) => a.effect && a.effect.target && a.effect.target.closest('#aree')).length"
            )
            == 0
        ), "under reduced motion nothing moves"
        for sel in ("[data-aziende-clear]", "[data-aziende-chosen] button", ".imprese-aree .filtro__chip"):
            box = page.locator(sel).first.bounding_box()
            assert box["height"] >= 40, (sel, box)
    finally:
        context.close()


def _until(page, check, ms=3000):
    """Poll a condition from Python: the page's CSP forbids the string evaluation of `wait_for_function`."""
    waited = 0
    while not check():
        assert waited < ms, "the condition never held"
        page.wait_for_timeout(50)
        waited += 50


def test_the_list_is_copied_and_the_panel_says_so(browser, live_server, seeded):
    context = browser.new_context(
        viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"]
    )
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/entreprises/", wait_until="networkidle")
        page.locator("#area-requisiti").click()
        assert page.locator("[data-aziende-copy]").is_visible()
        page.locator("[data-aziende-copy]").click()
        _until(page, lambda: page.locator("[data-aziende-count]").inner_text().strip() == "Elenco copiato")
        text = page.evaluate("navigator.clipboard.readText()")
        assert "- Verifica dei requisiti aziendali e documentali." in text.splitlines()
        _until(page, lambda: "1" in page.locator("[data-aziende-count]").inner_text(), 5000)
    finally:
        context.close()


def test_the_address_opens_the_band_on_a_group(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/entreprises/#aree-formazione", wait_until="networkidle")
        state = page.evaluate(STATE)
        assert state["shown"] == 3 and state["pressed"] == ["false", "false", "false", "true"], state
    finally:
        context.close()


def test_without_javascript_the_band_is_the_plain_list_with_the_call_and_the_note(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/entreprises/", wait_until="load")
        assert page.locator(".imprese-aree__voce:visible").count() == 11
        assert page.locator(".imprese-aree__casella:visible, .imprese-aree__spunta:visible").count() == 0
        assert page.locator(".imprese-aree__selezione:visible, [data-filtro-tools]:visible").count() == 0
        assert page.locator(".imprese-aree__invito:visible").count() == 1
        assert page.locator("p[data-notice='company-areas']:visible").count() == 1
    finally:
        context.close()


BAR = """() => { const bar = document.querySelector('[data-aziende-dock]'); const r = bar.getBoundingClientRect();
  return {shown: !bar.hidden && getComputedStyle(bar).display !== 'none', top: r.top, bottom: r.bottom,
          view: window.innerHeight, moving: bar.getAnimations().length,
          count: bar.querySelector('[data-aziende-dock-count]').textContent.trim(),
          panel: document.querySelector('[data-aziende-count]').textContent.trim(),
          panelTop: document.querySelector('[data-aziende-panel]').getBoundingClientRect().top,
          title: document.querySelector('#aree-selezione').getBoundingClientRect().top,
          over: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }"""


@pytest.mark.parametrize("lang", ["it", "ar"])
@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_on_a_phone_the_count_stays_in_view_while_areas_are_ticked(browser, live_server, seeded, lang, motion):
    """The lane's QA: at 390 the panel stands some 1 300 px below the first rows. With the first tick a one-line bar
    comes to the foot of the view — the panel's own count and the way to the selection — and leaves with the last."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, reduced_motion=motion)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server.url}/{lang}/entreprises/", wait_until="networkidle")
        assert not page.evaluate(BAR)["shown"], "nothing chosen: no bar"
        first = page.locator("[data-aziende-area]").first
        first.scroll_into_view_if_needed()
        first.check()
        if motion == "reduce":
            assert page.evaluate(BAR)["moving"] == 0, "under reduced motion the bar is simply there"
        _until(page, lambda: page.evaluate(BAR)["shown"] and page.evaluate(BAR)["moving"] == 0)
        state = page.evaluate(BAR)
        assert 0 <= state["top"] and state["bottom"] <= state["view"], state
        assert state["count"] == state["panel"] != "" and state["over"] <= 0, state
        assert state["panelTop"] > state["view"], "the panel itself is below the view: the bar is why the count is seen"
        page.locator("[data-aziende-area]").nth(1).check()
        assert page.evaluate(BAR)["count"] == page.evaluate(BAR)["panel"] and "2" in page.evaluate(BAR)["count"]
        # the way to the selection: the panel's title comes into view
        page.locator(".imprese-aree__barra-vai").click()
        _until(page, lambda: 0 <= page.evaluate(BAR)["title"] < page.evaluate(BAR)["view"], 5000)
        assert page.evaluate("location.hash") == "#aree-selezione"
        # the last tick released: no bar
        page.locator("[data-aziende-clear]").click()
        assert not page.evaluate(BAR)["shown"]
        assert errors == []
    finally:
        context.close()


def test_beside_the_panel_there_is_no_bar(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/entreprises/", wait_until="networkidle")
        page.locator("#area-requisiti").click()
        assert "1" in page.locator("[data-aziende-count]").inner_text()
        assert not page.evaluate(BAR)["shown"], "from 64 rem the panel stands beside the list"
    finally:
        context.close()

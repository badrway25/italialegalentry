"""
ILE-7.2 — «Chi siamo» becomes a page one moves in (the owner's directive of 29 Nov 2026, 18:15: «pages become useful,
interactive digital tools, not simple informational pages»; his mandate of the same day, §14 «Chi siamo»: «a modern
editorial composition … and the presentation of the multidisciplinary dimension»).

Two tools, both made of pieces the design system already had:

* «il sommario» — the page's own index under the head (the Forum's local index, the same drawing): the chapters as
  anchors, the one being read marked by the library's scroll-spy (static/js/src/sezioni/spia.js); sticky under the
  letterhead from 64 rem, a row that scrolls sideways on a phone. Every link names a part that is on the page in the
  current gate state — the spy needs them all, and a visitor never follows a link to nothing.
* the four competences — the ones the owner's own sentence names («competenze giuridiche, tecnologiche, formative e
  interculturali») — as the library's index, form «tabs» (components/sezioni/indice.html): each says WHERE a visitor
  meets that competence on the site today and leads there only while that page is public. No glyph (the page's cap of
  loose icons), no claim about a service, no invented fact.

Without script the index is a list of anchors and the four panels are all shown.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import translation

from cms.forbidden import scan
from pages import content

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

ROOT = Path(settings.BASE_DIR)
SHEET = ROOT / "apps" / "pages" / "static" / "pages" / "css" / "_projet.css"
ENTRY = ROOT / "apps" / "pages" / "static" / "pages" / "css" / "projet.css"
CHI = ["#chi-siamo", "#chi-origini", "#chi-competenze", "#chi-missione-visione", "#chi-valori"]
OWNER_IT = (
    "Il progetto adotta un approccio multidisciplinare, valorizzando le competenze giuridiche, tecnologiche, "
    "formative e interculturali."
)
NAMES_IT = ["Competenze giuridiche", "Competenze tecnologiche", "Competenze formative", "Competenze interculturali"]


def _main(client, lang: str) -> BeautifulSoup:
    response = client.get(f"/{lang}/le-projet/")
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    return BeautifulSoup(html.split('<main id="main-content"', 1)[1].split("</main>", 1)[0], "html.parser")


# ---------------------------------------------------------------------------------------------------- the page's index
@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_index_names_only_parts_that_are_on_the_page_with_the_gate_closed(client, seeded, lang):
    main = _main(client, lang)
    nav = main.select_one("nav.chi-sommario[data-sec-js='spia']")
    assert nav is not None and main.select_one(f"#{nav['aria-labelledby']}").get_text(strip=True)
    links = [a["href"] for a in nav.select("a.chi-sommario__voce")]
    assert links[:5] == CHI, "the owner's sequence first, in the page's order"
    assert len(links) == len(set(links)) and "#project-presentation" not in links, "«En bref» is Phase 3's"
    for href in links:
        assert main.select_one(href) is not None, (lang, href, "a link to nothing")
    assert all(a.get_text(strip=True) for a in nav.select("a"))
    assert not nav.select("svg"), "a list of names"


@pytest.mark.django_db
def test_with_the_gate_open_the_index_gains_the_chapters_that_appear(client, seeded, phase3_open, legal_published):
    main = _main(client, "it")
    links = [a["href"] for a in main.select("nav.chi-sommario a")]
    assert links[:5] == CHI and "#project-presentation" in links and links[-1] == "#project-spaces"
    for href in links:
        assert main.select_one(href) is not None, href
    # the chapter whose prescribed heading is a title in capitals is named by the index's own short label
    why = main.select_one("nav.chi-sommario a[href='#project-why']")
    assert why.get_text(strip=True) == "Perché questo progetto" and not why.get("lang")


# ---------------------------------------------------------------------------------------------------- the competences
@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_four_competences_are_the_ones_the_owner_names(client, seeded, lang):
    main = _main(client, lang)
    block = main.select_one("section.chi-competenze#chi-competenze")
    assert block is not None and block.find_parent(class_="chi-presentazione__split") is not None
    assert block.select_one("h3#chi-competenze-title").get_text(strip=True)
    index = block.select_one(".indice.indice--tabs[data-sec-js='indice']")
    assert index is not None and index.select_one(".indice__lista")["aria-label"]
    with translation.override(lang):
        names = [str(name) for _key, name, *_rest in content.CHI_SIAMO_COMPETENCES]
        lines = [str(line) for _key, _name, line, *_rest in content.CHI_SIAMO_COMPETENCES]
    assert [a.get_text(strip=True) for a in index.select("a.indice__voce")] == names
    panels = index.select("section.indice__pannello")
    assert [p.select_one("h4.indice__titolo").get_text(strip=True) for p in panels] == names, "h4s under the block's h3"
    assert [p.select_one(".indice__corpo > p").get_text(strip=True) for p in panels] == lines
    assert [a["href"] for a in index.select("a.indice__voce")] == [f"#{p['id']}" for p in panels]
    assert not block.select("svg"), "no glyph: the page's cap of loose icons"
    assert scan(block.get_text(" ", strip=True)) == []


@pytest.mark.django_db
def test_the_italian_names_are_the_words_of_the_owner_s_sentence(client, seeded):
    main = _main(client, "it")
    assert OWNER_IT in main.get_text(" ", strip=True), "the owner's sentence, character for character"
    block = main.select_one("#chi-competenze")
    assert [a.get_text(strip=True) for a in block.select("a.indice__voce")] == NAMES_IT
    for name in NAMES_IT:
        assert name.split(" ", 1)[1] in OWNER_IT, name


@pytest.mark.django_db
def test_a_competence_leads_only_to_a_page_that_is_public(client, seeded):
    """Gate G3 closed (production today): the universities' space answers 404, so the training competence says its
    line and offers no link — never a dead link; the three others lead to pages that answer."""
    block = _main(client, "it").select_one("#chi-competenze")
    links = {p["id"]: [a["href"] for a in p.select(".indice__link a")] for p in block.select(".indice__pannello")}
    assert links["chi-competenza-formation"] == [], links
    assert links["chi-competenza-juridiques"] == ["/it/parcours/"]
    assert links["chi-competenza-technologiques"] == ["/it/orientation/"]
    assert links["chi-competenza-interculturelles"] == ["/it/cooperation-internationale/"]
    for hrefs in links.values():
        for href in hrefs:
            assert client.get(href).status_code == 200, href


@pytest.mark.django_db
def test_with_the_gate_open_every_competence_has_its_place(client, seeded, phase3_open, legal_published):
    block = _main(client, "it").select_one("#chi-competenze")
    hrefs = [a["href"] for a in block.select(".indice__link a")]
    assert len(hrefs) == 4 and "/it/universites-et-formation/" in hrefs
    for href in hrefs:
        assert client.get(href).status_code == 200, href


# ---------------------------------------------------------------------------------------------------- the sheet
def test_the_sheet_draws_the_index_sticky_from_64_rem_and_imports_the_tabs_alone():
    css = re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8"), flags=re.S)
    bar = re.search(r"\.chi-sommario \{([^}]*)\}", css).group(1)
    assert "position: sticky" in bar and "inset-block-start: var(--header-h-scrolled)" in bar
    assert re.search(r"@media \(max-width: 63\.99rem\) \{\s*\.chi-sommario \{ position: static; \}", css)
    assert "html:has(.chi-sommario) { scroll-padding-block-start:" in css, "a followed anchor lands under the two bars"
    assert ".chi-sommario__voce[aria-current]" in css and ".chi-sommario__voce:focus-visible" in css
    rules = "\n".join(
        body
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        if "chi-sommario" in sel or "chi-competenze" in sel
    )
    sizes = re.findall(r"font-size:\s*([^;]+);", rules)
    assert sizes and all(size.startswith("var(--t-") for size in sizes), sizes
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", rules) and "text-transform" not in rules
    assert not re.search(r"\b(?:margin|padding|border|inset)-(?:left|right)\b", rules)
    # the library's index, the tabs alone (the base partial: the home bundles the same), before the page's own rules
    imports = re.findall(r'@import url\("([^"]+)"\);', ENTRY.read_text(encoding="utf-8"))
    assert imports == ["../../css/v5/_sec-indice-base.css", "_projet.css"], imports


# ---------------------------------------------------------------------------------------------------- in a browser
SPY = """() => ({current: [...document.querySelectorAll('.chi-sommario__voce[aria-current]')].map((a) => a.getAttribute('href')),
  position: getComputedStyle(document.querySelector('.chi-sommario')).position,
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth})"""
TABS = """() => ({tabs: document.querySelectorAll('.chi-competenze [role=tab]').length,
  selected: [...document.querySelectorAll('.chi-competenze [role=tab]')].map((t) => t.getAttribute('aria-selected')),
  buttons: document.querySelectorAll('.chi-competenze .indice__apri').length,
  open: [...document.querySelectorAll('.chi-competenze .indice__apri')].map((b) => b.getAttribute('aria-expanded'))})"""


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


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_index_marks_the_part_being_read_and_the_tabs_answer_the_keyboard(browser, live_server, seeded, lang):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server.url}/{lang}/le-projet/", wait_until="networkidle")
        assert page.evaluate(SPY)["position"] == "sticky"
        page.evaluate("document.getElementById('chi-valori').scrollIntoView({block: 'center'})")
        # polled from here: the page's policy (script-src 'self') refuses the string a wait_for_function would evaluate
        # (the shell scrolls smoothly: the parts crossed on the way take the mark in turn — wait for the one aimed at)
        for _attempt in range(60):
            if page.evaluate(SPY)["current"] == ["#chi-valori"]:
                break
            page.wait_for_timeout(100)
        state = page.evaluate(SPY)
        assert state["current"] == ["#chi-valori"] and state["over"] <= 0, state
        # a followed link is current at once, and its part lands under the letterhead and the index, never behind them
        page.locator(".chi-sommario__voce[href='#chi-origini']").click()
        page.wait_for_timeout(900)
        assert page.evaluate(SPY)["current"] == ["#chi-origini"]
        top = page.evaluate("document.getElementById('chi-origini').getBoundingClientRect().top")
        bar = page.evaluate("document.querySelector('.chi-sommario').getBoundingClientRect().bottom")
        assert top >= bar - 1, (top, bar)
        # the competences: the tabs pattern — the first chosen, the arrows move down and up the list in every language
        tabs = page.evaluate(TABS)
        assert tabs["tabs"] == 4 and tabs["selected"] == ["true", "false", "false", "false"], tabs
        page.locator(".chi-competenze [role=tab]").first.focus()
        page.keyboard.press("ArrowDown")
        assert page.evaluate(TABS)["selected"] == ["false", "true", "false", "false"]
        page.keyboard.press("End")
        assert page.evaluate(TABS)["selected"] == ["false", "false", "false", "true"]
        page.keyboard.press("Home")
        assert page.evaluate(TABS)["selected"] == ["true", "false", "false", "false"]
        assert errors == []
    finally:
        context.close()


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
def test_on_a_phone_the_index_scrolls_sideways_and_one_competence_opens_at_a_time(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/le-projet/", wait_until="networkidle")
        state = page.evaluate(SPY)
        assert state["position"] == "static" and state["over"] <= 0, state
        row = page.evaluate(
            "(() => { const l = document.querySelector('.chi-sommario__lista'); return [l.scrollWidth, l.clientWidth]; })()"
        )
        assert row[0] > row[1], "the row scrolls inside itself; the page does not"
        tabs = page.evaluate(TABS)
        assert tabs["tabs"] == 0 and tabs["buttons"] == 4 and tabs["open"] == ["false"] * 4, tabs
        page.locator(".chi-competenze .indice__apri").nth(1).tap()
        assert page.evaluate(TABS)["open"] == ["false", "true", "false", "false"]
        page.locator(".chi-competenze .indice__apri").nth(3).tap()
        assert page.evaluate(TABS)["open"] == ["false", "false", "false", "true"]
    finally:
        context.close()


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
def test_without_javascript_the_index_is_a_list_of_anchors_and_every_competence_is_shown(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/le-projet/", wait_until="load")
        assert page.locator(".chi-sommario__voce").count() >= 6
        assert page.locator(".chi-sommario__voce[aria-current]").count() == 0
        shown = page.evaluate(
            "[...document.querySelectorAll('.chi-competenze .indice__corpo')]"
            ".filter((p) => p.getBoundingClientRect().height > 0 && getComputedStyle(p).visibility === 'visible').length"
        )
        assert shown == 4
    finally:
        context.close()

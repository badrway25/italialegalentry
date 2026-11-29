"""
ILE-7.1 — the FAQ's help card never jumps on a phone.

Below 64 rem the FAQ's guide dissolves into the desk's grid: the search and the themes above the questions, the way to a
person («Vous n'avez pas trouvé de réponse ?») AFTER them — while in the document the card stands BEFORE the questions
(it is the guide's foot). A first paint that fell between the two drew the card under the search, and the questions
then pushed it down the page: a layout shift of 0.12–0.14 on a phone, one load in a few dozen — where the parser yields
is the machine's load (found by tests/frontend/test_pages_browser_v522_p2.py, red twice in three runs of a loaded
release gate; the card's rectangle was the shift's one source).

The repair is the sheet's: below 64 rem the card is not drawn until the column it follows is whole — its last element,
a sentinel, is parsed. From 64 rem the card is the sticky guide's foot, in document order, and needs nothing.

Held here: the sentinel is the LAST element of the questions' column in both states of the page (the questions, the
search's results); the rule stands in the sheet's phone block and nowhere else, in the source and in the built bundle;
and — in a browser, on a document written in two parts — the card is not drawn while the column is missing and is
drawn under the questions once the page is whole, while on a desktop it is drawn from the first part on.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

ROOT = Path(settings.BASE_DIR)
SOURCE = ROOT / "apps" / "cms" / "static" / "cms" / "_faq-v2.css"
BUILT = ROOT / "static" / "css" / "dist" / "cms" / "faq.css"
RULE = ".faq-banco__griglia:not(:has(.faq-colonna__fine)) .faq-aiuto"


@pytest.fixture
def get(client, seeded, phase3_open, legal_published):
    def fetch(path: str) -> BeautifulSoup:
        response = client.get(path)
        assert response.status_code == 200, (path, response.status_code)
        return BeautifulSoup(response.content.decode("utf-8"), "html.parser")

    return fetch


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/fr/faq/", "/ar/faq/", "/fr/faq/?q=visa", "/fr/faq/?q=zzzzzzzz"])
def test_the_sentinel_is_the_last_element_of_the_column_in_every_state(get, path):
    soup = get(path)
    grids = soup.select(".faq-banco__griglia")
    assert len(grids) == 1, path
    column = grids[0].select_one(":scope > .faq-colonna")
    last = column.find_all(recursive=False)[-1]
    assert last.name == "span" and last.get("class") == ["faq-colonna__fine"] and last.has_attr("hidden"), last
    assert not last.get_text(strip=True) and len(soup.select(".faq-colonna__fine")) == 1
    card = grids[0].select_one(".faq-guida > .faq-aiuto")
    assert card is not None, "the card is the guide's foot — before the column in the document"
    assert card.sourceline < column.sourceline


def test_the_rule_stands_in_the_phone_block_and_nowhere_else():
    source = re.sub(r"/\*.*?\*/", "", SOURCE.read_text(encoding="utf-8"), flags=re.S)
    block = re.search(r"@media \(max-width: 63\.99rem\) \{(.*?)\n\}", source, flags=re.S)
    assert block and f"{RULE} {{ display: none; }}" in block.group(1)
    assert ".faq-aiuto { order: 2; }" in block.group(1), "the reorder the guard answers for"
    assert source.count("faq-colonna__fine") == 1
    built = BUILT.read_text(encoding="utf-8")
    assert built.count("faq-colonna__fine") == 1
    phone = re.search(r"@media\s*\(max-width:\s*63\.99rem\)\{((?:[^{}]|\{[^{}]*\})*)\}", built)
    assert phone and RULE + "{display:none}" in phone.group(1), "npm run build:css"


# ---- in a browser: a document written in two parts ------------------------------------------------------------------
WRITE_FIRST = """async ([html, cut]) => {
  document.open(); document.write(html.slice(0, cut));
  // the head's classic script holds the parser, and its sheets block the paint: wait for the card and for every sheet
  for (let i = 0; i < 200; i++) {
    const links = [...document.querySelectorAll('link[rel=stylesheet]')];
    if (document.querySelector('.faq-aiuto') && links.length && links.every((l) => l.sheet)) break;
    await new Promise((r) => setTimeout(r, 50));
  }
  const card = document.querySelector('.faq-aiuto'), box = card.getBoundingClientRect();
  return {column: !!document.querySelector('.faq-colonna'), display: getComputedStyle(card).display, height: box.height};
}"""
WRITE_REST = """async ([html, cut]) => {
  document.write(html.slice(cut)); document.close();
  for (let i = 0; i < 200 && !document.querySelector('.faq-colonna__fine'); i++) await new Promise((r) => setTimeout(r, 50));
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const card = document.querySelector('.faq-aiuto').getBoundingClientRect();
  const list = document.querySelector('.faq-lista').getBoundingClientRect();
  return {display: getComputedStyle(document.querySelector('.faq-aiuto')).display, height: card.height,
          top: card.top, listTop: list.top, listBottom: list.bottom,
          sentinel: document.querySelectorAll('.faq-colonna__fine').length};
}"""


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
def gate_open(seeded):
    """Gate G3 open for the live server without freezing time (Playwright needs a real clock)."""
    from core import flags
    from core.models import FeatureFlag

    FeatureFlag.objects.update_or_create(
        key="phase3_public", defaults={"enabled": True, "enabled_from": None, "enabled_until": None}
    )
    flags.invalidate()
    yield
    flags.invalidate()


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_the_card_waits_for_its_column_on_a_phone_and_never_on_a_desktop(
    browser, live_server, client, gate_open, legal_published, lang
):
    html = client.get(f"/{lang}/faq/").content.decode("utf-8")
    cut = html.index('<div class="faq-colonna">')  # the guide is whole, the questions are not there yet
    assert html.index('class="faq-aiuto"') < cut
    for width, height, phone in ((390, 844, True), (768, 1024, True), (1440, 900, False)):
        context = browser.new_context(viewport={"width": width, "height": height})
        try:
            page = context.new_page()
            page.goto(f"{live_server.url}/robots.txt", wait_until="load")  # a light page of the same origin
            first = page.evaluate(WRITE_FIRST, [html, cut])
            assert not first["column"], "the first part ends before the column"
            if phone:
                assert first["display"] == "none" and first["height"] == 0, (lang, width, "the card waits", first)
            else:
                assert first["display"] != "none" and first["height"] > 0, (lang, width, "the guide's foot", first)
            whole = page.evaluate(WRITE_REST, [html, cut])
            assert whole["sentinel"] == 1 and whole["display"] != "none" and whole["height"] > 0, (lang, width, whole)
            if phone:
                assert whole["top"] >= whole["listBottom"] - 1, (lang, width, "after the questions", whole)
            else:
                assert whole["top"] < whole["listBottom"], (lang, width, "beside the questions", whole)
        finally:
            context.close()

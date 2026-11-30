"""
ILE-7.2 — «Area privati» as a services portal (the owner's corrective mandate of 29 Nov 2026, §14: «the 14 categories,
a search, filters»): the categories' ledger gains a search field and the three families as filter chips.

Held in the rendered HTML, the module's source and the built sheet (the tools were judged in a real browser — the
stills of C:/tmp/ile_v5_council/release/ILE-7.2/; their behaviour is in test_pathways_tools_browser_ile72.py):

* progressive enhancement: the tools, the count and the «nothing found» line are `hidden` in the markup, and no
  category or family is — without the script the page is the plain ledger, whole;
* four chips — every category, then the families by their own names, in the page's language — and one field with its
  label; nothing is a form: no action, no method, nothing posted;
* the script is linked on BOTH states of the page (gate G3 closed and open); it fetches nothing and stores nothing;
* the icon is the registry's, the sheet's rules are tokens and logical properties; no forbidden formulation.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import translation

from cms.forbidden import scan
from pathways import categories

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
SOURCE = ROOT / "static" / "js" / "src" / "filtro.js"  # the shared filter (also the businesses' areas, the news)
SHEET = ROOT / "static" / "css" / "v5" / "_filtro.css"
PAGE_SHEET = ROOT / "apps" / "pathways" / "static" / "pathways" / "_privati.css"


def _block(client, lang: str) -> BeautifulSoup:
    response = client.get(f"/{lang}/parcours/")
    assert response.status_code == 200
    soup = BeautifulSoup(response.content.decode(), "html.parser")
    block = soup.select_one("section.privati")
    assert block is not None
    return block


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_without_the_script_the_page_is_the_plain_ledger_whole(client, lang):
    block = _block(client, lang)
    tools = block.select_one("[data-filtro-tools]")
    assert tools is not None and tools.has_attr("hidden"), "the tools are the script's"
    assert block.select_one("[data-filtro-status]").has_attr("hidden")
    assert block.select_one("[data-filtro-empty]").has_attr("hidden")
    assert len(block.select("[data-categoria]")) == len(categories.CATEGORIES) == 14
    assert not block.select("[data-categoria][hidden], [data-famiglia][hidden]"), "nothing is hidden by the server"
    assert not block.select("[data-categories][data-filtered]")


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_four_chips_and_one_labelled_field_in_the_page_s_language(client, lang):
    block = _block(client, lang)
    chips = block.select("[data-filtro-chip]")
    assert [chip["data-filtro-chip"] for chip in chips] == ["", *[family.key for family in categories.FAMILIES]]
    assert [chip["aria-pressed"] for chip in chips] == ["true", "false", "false", "false"]
    assert all(chip.name == "button" and chip["type"] == "button" for chip in chips)
    with translation.override(lang):
        names = [str(family.label) for family in categories.FAMILIES]
    assert [chip.get_text(strip=True) for chip in chips[1:]] == names, "the families by their own names"
    assert chips[0].get_text(strip=True) and chips[0].get_text(strip=True) not in names
    group = block.select_one(".filtro__chips")
    assert group["role"] == "group" and group["aria-label"]
    field = block.select_one("input[data-filtro-search]")
    assert field["type"] == "search" and field["placeholder"] and field["autocomplete"] == "off"
    label = field.find_parent("label")
    assert label is not None and label.select_one(".visually-hidden").get_text(strip=True), "the field is named"
    assert block.find("form") is None and not field.has_attr("name"), "nothing is posted"
    status = block.select_one("[data-filtro-status]")
    assert status["role"] == "status" and "{n}" in status["data-many"] and status["data-none"]
    assert block.select_one("[data-filtro-reset]").name == "button"
    assert scan(block.get_text(" ", strip=True)) == []


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_a_category_without_a_page_opens_on_the_two_ways_that_exist_today(client, lang):
    """The owner's mandate of 28 Nov 2026 §13: «each category must be able to grow towards … access to the orientation;
    a request for assistance». With gate G3 closed no category has a page of its own: each is a native disclosure
    (<details name>: one open at a time, no script) on the orientation questionnaire — which answers — and a message to
    the site's ONE public address whose subject names the audience and the category, in the page's language. Nothing
    about the category's law is said, nothing is announced, and no glyph is added (the chevron is the sheet's)."""
    from urllib.parse import unquote

    block = _block(client, lang)
    rows = block.select("li[data-categoria] > details.privati__dettaglio")
    assert len(rows) == 14, "gate G3 closed: no category has a page of its own"
    assert {details["name"] for details in rows} == {"privati-categoria"}
    with translation.override(lang):
        audience = translation.gettext("Particuliers")
    recipients = set()
    for details in rows:
        label = details.select_one("summary [data-filtro-label]").get_text(strip=True)
        assert len(details.select("svg")) == 1, "the category's glyph, nothing else"
        orientation, mail = details.select("p.privati__azioni > a.privati__azione")
        assert orientation["href"] == f"/{lang}/orientation/" and orientation.get_text(strip=True)
        to, _sep, query = mail["href"][len("mailto:") :].partition("?subject=")
        assert mail["href"].startswith("mailto:") and "@" in to and mail.get_text(strip=True)
        assert unquote(query) == f"Italy Legal Entry — {audience} — {label}", (lang, label)
        recipients.add(to)
    assert len(recipients) == 1, "no second address"
    assert client.get(f"/{lang}/orientation/").status_code == 200
    assert scan(block.get_text(" ", strip=True)) == []


def test_the_filter_searches_a_category_s_name_never_its_actions():
    """Every row offers the questionnaire: a search for «questionnaire» must not answer with all fourteen. An item that
    holds a [data-filtro-label] is searched by that part alone (static/js/src/filtro.js)."""
    source = SOURCE.read_text(encoding="utf-8")
    assert 'element.querySelector("[data-filtro-label]") || element' in source
    partial = (ROOT / "templates" / "pathways" / "_categorie.html").read_text(encoding="utf-8")
    assert partial.count('class="privati__etichetta" data-filtro-label') == 2, "the linked row and the disclosure"


def test_the_script_is_linked_on_both_states_of_the_page(client, phase3_open, legal_published):
    html = client.get("/it/parcours/").content.decode()
    assert '<script type="module" src="/static/js/dist/filtro.js' in html, "gate G3 open"
    interim = (ROOT / "templates" / "pathways" / "index_interim.html").read_text(encoding="utf-8")
    assert "js/dist/filtro.js" in interim, "gate G3 closed"
    assert (ROOT / "static" / "js" / "dist" / "filtro.js").exists(), "npm run build:js"


def test_closed_state_links_the_script_too(client):
    html = client.get("/it/parcours/").content.decode()
    assert "page-pathways--interim" in html and '<script type="module" src="/static/js/dist/filtro.js' in html


def test_the_module_fetches_nothing_stores_nothing_and_writes_only_hidden():
    source = SOURCE.read_text(encoding="utf-8")
    code = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "import(", "Storage", "document.cookie"):
        assert forbidden not in code, forbidden
    # RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: «the selection of categories» moves). Was: the
    # module writes no style at all. Now: it writes ONE property — the window (a clip) of the plate in flight, on a copy
    # of the row that IT creates and removes on arrival — and nothing on any element of the page; still no markup
    # injected, no class toggled on the page's own nodes.
    assert "innerHTML" not in code and "classList" not in code
    assert code.count(".style.") == 1 == code.count('veil.style.setProperty("clip-path"'), "the window, only"
    assert "veil.remove()" in code and 'removeAttribute("data-filtro-arriving")' in code, "nothing is left"
    assert 'veil.setAttribute("inert", "")' in code and 'veil.setAttribute("aria-hidden", "true")' in code
    assert '"data-filtro-chip", "data-filtro-anchor", "aria-pressed"' in code, "the copy is not a second set of chips"
    assert "item.element.hidden = !on" in code and "box.hidden = kept.get(box) === 0" in code
    assert "tools.hidden = false" in code, "the tools appear only once the module runs"
    assert '.normalize("NFD")' in code, "accents folded: «etudes» finds «Études»"
    assert not re.search(r"https?://", source)


def test_the_sheet_draws_the_tools_in_tokens_and_logical_properties():
    css = re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8"), flags=re.S)
    tools = "\n".join(
        f"{selector}{{{body}}}"
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        if re.search(r"filtro__", selector)
    )
    assert ".filtro__strumenti[hidden]" in tools, "a grid would defeat the attribute"
    assert '.filtro__chip[aria-pressed="true"]' in tools and ".filtro__chip:focus-visible" in tools
    assert ".filtro__cerca:focus-within" in tools, "the field's ring is its pill's"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", tools), "tokens only"
    sizes = re.findall(r"font-size:\s*([^;]+);", tools)
    assert sizes and all(size.startswith("var(--t-") for size in sizes), ("type by token", sizes)
    assert not re.search(r"\b(?:margin|padding|border|inset)-(?:left|right)\b|\btext-align:\s*(?:left|right)", tools)
    assert "text-transform" not in tools
    # the shared partial is the page sheet's import (never main.css's), and the page keeps only its own answer
    entry = (ROOT / "apps" / "pathways" / "static" / "pathways" / "index.css").read_text(encoding="utf-8")
    assert '@import url("../css/v5/_filtro.css");' in entry
    assert "_filtro" not in (ROOT / "static" / "css" / "main.css").read_text(encoding="utf-8")
    page = re.sub(r"/\*.*?\*/", "", PAGE_SHEET.read_text(encoding="utf-8"), flags=re.S)
    assert "filtro__" not in page and ".privati__registro[data-filtered]" in page


def test_the_ledger_speaks_the_shared_filter_s_contract(client):
    """ONE module for every list a reader searches (static/js/src/filtro.js): the ledger names its root, its list, its
    groups and its items by the contract's attributes, and each family's chip names the family's anchor — the address
    the home's explorer leads to (#privati-work …)."""
    block = _block(client, "it")
    root = block.select_one("[data-filtro]")
    assert root is not None and root.select_one("[data-filtro-list]") is not None
    assert [g["data-filtro-group"] for g in root.select("[data-filtro-group]")] == [f.key for f in categories.FAMILIES]
    assert len(root.select("[data-filtro-group] [data-filtro-item]")) == 14
    anchors = [chip.get("data-filtro-anchor", "") for chip in root.select("[data-filtro-chip]")]
    assert anchors == ["", *[f"privati-{f.key}" for f in categories.FAMILIES]]
    for anchor in anchors[1:]:
        assert root.select_one(f"#{anchor}") is not None, "the anchor is the family's own heading"
    from pages import content

    # the home's explorer («explore by goal») leads to these anchors: (label, tag, url name, anchor, icon)
    led = [
        anchor for _label, _tag, url_name, anchor, _icon in content.HERO_FINDER["rows"] if url_name == "pathways:index"
    ]
    assert led and set(led) <= set(anchors[1:]), (led, anchors)

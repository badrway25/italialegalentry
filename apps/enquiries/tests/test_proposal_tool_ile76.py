# ruff: noqa: E501  (the owner's Italian sentences are asserted whole, on one line each)
"""
ILE-7.6 — the two collaboration pages as a tool, «compose your proposal» (the owner's directive of 29 Nov 2026: «pages
become useful, interactive digital tools»). Between the head and the form section, ONE band: the areas a proposal can be
about are rows of real checkboxes beside the panel «Votre sélection» (count, removable chips, a mail to the site's one
address, a copy of the list) — the businesses' composer and its script (static/js/src/aziende.js), not a second one.

Held here: the markup in four languages × both pages × gate G2 closed (the band) / open (the page as it was, no band) ×
gate G3 closed/open (server), the module and
the sheet (static). The tool is judged in a browser in tests/frontend/test_proposal_tool_browser_ile76.py. Nothing is a
form: no <form> of the band, no name attribute, nothing posted, stored or fetched; without the script the band is the plain
list of areas, the statement, the mandatory note — and the form section below is exactly what it was.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.urls import reverse
from django.utils import translation

from cms import forbidden

from .conftest import INSTITUTION_URL, UNIVERSITY_URL, collaboration_payload, honeypot

ROOT = Path(settings.BASE_DIR)
SOURCE = ROOT / "static" / "js" / "src" / "aziende.js"
SHEET = ROOT / "apps" / "enquiries" / "static" / "enquiries" / "proposta.css"
TOOL_SHEET = ROOT / "apps" / "ecosystem" / "static" / "ecosystem" / "_aziende.css"

PAGES = {"institution": "collaboration/institutions/", "university": "collaboration/universites-formation/"}
KEYS = {
    "institution": ["professional", "economic", "training", "pilot", "forum", "exchange"],
    "university": ["language", "civic", "culture", "vocational", "titles", "training"],
}
# the owner's rows in Italian, character for character: the existing strings in their reviewed translations, then the new ones
IT_ROWS = {
    "institution": [
        ("Cooperazione professionale", "Favorire il dialogo tra professionisti abilitati, ciascuno nel rispetto del proprio quadro giuridico."),
        ("Cooperazione economica", "Avvicinare i fabbisogni delle imprese e i percorsi di mobilità regolare."),
        ("Cooperazione formativa", "Agevolare l’accesso alle informazioni e alle opportunità formative promosse da enti qualificati."),
        ("Progetto pilota", "Il progetto pilota Vénétie–Maroc"),
        ("Il Forum Vénétie–Maroc", "Uno spazio di dialogo istituzionale tra i due territori."),
        ("Scambio istituzionale", "Un primo scambio con il team del progetto."),
    ],
    "university": [
        ("Lingua italiana", ""),
        ("Educazione civica: diritti e doveri", ""),
        ("Contesto culturale e integrazione", ""),
        ("Formazione professionale", ""),
        ("Riconoscimento dei titoli e delle qualifiche", ""),
        ("Cooperazione formativa", ""),
    ],
}  # fmt: skip
NEW_STRINGS_IT = {
    "title": "Gli ambiti della proposta",
    "lead": "Indicare gli ambiti su cui verte la proposta: compongono il messaggio da inviare.",
    "intro": "Buongiorno, desideriamo proporre una collaborazione sui seguenti ambiti:",
}
NOTE_IT = "Nessun partner, incontro o accordo è presentato senza autorizzazione scritta."


def _page(client, lang: str, kind: str):
    response = client.get(f"/{lang}/{PAGES[kind]}")
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    return html, BeautifulSoup(html, "html.parser")


def _band(soup: BeautifulSoup):
    band = soup.select_one("section#domaines")
    assert band is not None
    return band


def _state(request, g2: str, g3: str):
    request.getfixturevalue("seeded")
    if g2 == "open":
        request.getfixturevalue("legal_published")
    request.getfixturevalue("phase3_open" if g3 == "open" else "before_phase3")
    return request.getfixturevalue("client")


# ---- data ----------------------------------------------------------------------------------------------------------
def test_the_rows_are_the_briefs_six_and_six_in_order_and_a_register_s_glyphs_are_all_or_none():
    from enquiries import proposal_areas

    for kind, keys in KEYS.items():
        rows = proposal_areas.AREAS[kind]
        assert [r["key"] for r in rows] == keys
        assert all(str(r["title"]) for r in rows)
    assert all(str(r["line"]) and r["icon"] for r in proposal_areas.INSTITUTION_AREAS)
    assert not any(r["line"] or r["icon"] for r in proposal_areas.UNIVERSITY_AREAS)
    assert [r["icon"] for r in proposal_areas.INSTITUTION_AREAS][:5] == [
        "briefcase", "building", "presentation", "factory", "handshake",
    ]  # fmt: skip


# ---- the markup, in four languages × the gates ------------------------------------------------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize("g3", ["closed", "open"])
@pytest.mark.parametrize("g2", ["closed", "open"])
@pytest.mark.parametrize("kind", ["institution", "university"])
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_band_stands_above_the_closed_form_and_an_open_form_s_page_is_as_it_was(request, lang, kind, g2, g3):
    client = _state(request, g2, g3)
    html, soup = _page(client, lang, kind)
    form_section = soup.select_one("section#formulaire")
    if g2 == "open":
        # the form is published: the page keeps its approved composition (the formwork starts in the first screen at
        # 1440; the content pages' grammar) and draws NONE of the tool — the form is the one way to propose
        assert soup.select_one("section#domaines") is None and not soup.select("[data-aziende], .proposta-luoghi")
        assert "proposta.css" not in html and "cooperazione.css" not in html and "aziende.js" not in html
        assert form_section.select_one("form[method=post]") is not None and not form_section.select("[data-gate]")
        assert len(soup.select("h1")) == 1 and len(soup.select("main .btn--primary")) <= 1
        return
    band = _band(soup)
    assert band.find_next("section", id="formulaire") is form_section, "the band stands right above the form's section"
    assert band.find_previous("h1") is not None and len(soup.select("h1")) == 1
    assert band["data-ground"] == "paper" and "night" not in band["data-ground"]
    assert not soup.select("[data-ground=night]"), "no night band on this short page"
    assert len(band.select("h2")) == 1 and band.select_one("h2")["id"] == "domaines-titre"
    assert band.select_one("h3#proposta-selezione").get_text(strip=True)
    root = band.select_one("[data-aziende]")
    assert root is not None and all(
        root.get(a) for a in ("data-email", "data-subject", "data-intro", "data-outro", "data-copied")
    )
    # the rows, in order, each a labelled checkbox, none hidden by the server, nothing named
    items = band.select("ul.imprese-aree__lista > li")
    assert [li["data-area"] for li in items] == KEYS[kind] and not band.select("li[hidden]")
    for li in items:
        box = li.select_one("input[type=checkbox]")
        label = li.select_one("label.imprese-aree__nome")
        assert box["id"] == label["for"] == f"dominio-{li['data-area']}" and label.get_text(strip=True)
        assert box.has_attr("data-aziende-area") and not box.has_attr("name") and not box.has_attr("checked")
        line = li.select_one(".proposta__riga")
        assert (line is not None) == (kind == "institution")
        assert (li.select_one(".imprese-aree__segno") is not None) == (kind == "institution")
        if line is not None:
            assert box["aria-describedby"] == line["id"]
    # the panel: the script's parts are `hidden`, the empty state speaks and leads to the form section
    panel = band.select_one("[data-aziende-panel]")
    count = panel.select_one("[data-aziende-count]")
    assert (
        count["role"] == "status" and "{n}" in count["data-many"] and count.get_text(strip=True) == count["data-none"]
    )
    assert panel.select_one("[data-aziende-full]").has_attr("hidden")
    assert panel.select_one("[data-aziende-copy]").has_attr("hidden")
    assert band.select_one("[data-aziende-dock]").has_attr("hidden")
    empty = panel.select_one("[data-aziende-empty]")
    assert not empty.has_attr("hidden") and empty.select_one("a.btn--secondary")["href"] == "#formulaire"
    assert not band.select(".btn--primary"), "the page's one primary is the form's submit"
    assert panel.select_one("template[data-aziende-model]") and not band.select("form, [name], textarea, select")
    # the mandatory note: always visible, never inside a disclosure, never an alert
    note = band.select_one("p.imprese-aree__nota")
    assert note is not None and not note.find_parent(attrs={"hidden": True}) and not band.select("details, summary")
    assert not note.has_attr("role") and note.find_parent(attrs={"role": "alert"}) is None
    assert html.count('src="/static/js/dist/aziende.js') == 1 and "filtro.js" not in html
    assert "style=" not in html.split("<main", 1)[1].split("</main>", 1)[0]
    # the band's words are clean
    text = " ".join(band.get_text(" ").split())
    assert forbidden.scan(text) == [], (lang, kind)
    # the form section is as it was while gate G2 is closed: the notice, no form
    assert form_section.select_one("[data-gate=forms-closed]") is not None and not form_section.select("form")
    assert len(soup.select("main .btn--primary")) <= 1


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["institution", "university"])
def test_the_rows_and_the_owner_s_sentences_in_italian_character_for_character(client, seeded, kind):
    _, soup = _page(client, "it", kind)
    band = _band(soup)
    rows = [
        (li.select_one("label").get_text(strip=True), (li.select_one(".proposta__riga") or li).get_text(strip=True) if kind == "institution" else "")
        for li in band.select("ul.imprese-aree__lista > li")
    ]  # fmt: skip
    assert rows == IT_ROWS[kind]
    assert band.select_one("h2").get_text(strip=True) == NEW_STRINGS_IT["title"]
    assert band.select_one(".testa__lead").get_text(strip=True) == NEW_STRINGS_IT["lead"]
    assert band.select_one("[data-aziende]")["data-intro"] == NEW_STRINGS_IT["intro"]
    assert band.select_one("[data-aziende-panel] h3").get_text(strip=True) == "La tua selezione"
    assert band.select_one("p.imprese-aree__nota").get_text(strip=True) == NOTE_IT
    assert band.select_one("[data-aziende-empty] p").get_text(strip=True) == (
        "Per un confronto istituzionale o una proposta di cooperazione, scrivici."
    )
    assert band.select_one("[data-aziende-empty] a").get_text(strip=True) == "Contattaci"


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "en", "ar"])
@pytest.mark.parametrize("kind", ["institution", "university"])
def test_every_row_is_translated_in_every_language(client, seeded, lang, kind):
    """No row falls back to French outside French: each title (and line) differs from the French one."""
    _, fr = _page(client, "fr", kind)
    _, soup = _page(client, lang, kind)
    fr_rows = [li.get_text(" ", strip=True) for li in _band(fr).select("ul.imprese-aree__lista > li")]
    rows = [li.get_text(" ", strip=True) for li in _band(soup).select("ul.imprese-aree__lista > li")]
    assert len(rows) == 6
    if lang != "fr":
        proper = {"Le Forum Vénétie–Maroc"}  # the Forum's name is a proper name, kept as written
        assert all(row != fr_row for row, fr_row in zip(rows, fr_rows, strict=True) if fr_row not in proper), rows


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
@pytest.mark.parametrize("kind", ["institution", "university"])
def test_the_mail_is_the_site_s_one_address_with_the_audience_s_subject(client, seeded, lang, kind):
    _, soup = _page(client, lang, kind)
    band = _band(soup)
    root = band.select_one("[data-aziende]")
    notice = soup.select_one("section#formulaire [data-gate=forms-closed] a[href^='mailto:']")
    assert notice is not None, "gate G2 is closed here: the notice names the address"
    assert root["data-email"] == notice["href"].removeprefix("mailto:").split("?")[0] == notice.get_text(strip=True)
    assert root["data-email"].count("@") == 1
    audience = "Organismes et institutions" if kind == "institution" else "Universités et organismes de formation"
    with translation.override(lang):
        label = str(translation.gettext(audience))
    assert root["data-subject"] == f"Italy Legal Entry — {label}"
    link = band.select_one("a[data-aziende-mail]")
    assert link["href"] == f"mailto:{root['data-email']}?subject={quote(root['data-subject'])}"
    assert "btn--secondary" in link["class"] and "btn--primary" not in link["class"]
    assert root["data-outro"] == _gettext(lang, "Cordialement")


def _gettext(lang: str, text: str) -> str:
    with translation.override(lang):
        return str(translation.gettext(text))


@pytest.mark.django_db
@pytest.mark.parametrize("g3", ["closed", "open"])
@pytest.mark.parametrize("kind", ["institution", "university"])
def test_the_places_of_the_cooperation_are_real_links_that_answer(request, kind, g3):
    client = _state(request, "closed", g3)
    _, soup = _page(client, "it", kind)
    section = soup.select_one("section.proposta-luoghi")
    assert section is not None and section.select_one("h2").get_text(strip=True) == "I luoghi della cooperazione"
    links = [a["href"] for a in section.select("a.coop-luogo")]
    with translation.override("it"):
        assert links[0] == reverse("pages:cooperation"), "the first tile is the cooperation page itself"
    assert len(links) == len(set(links)) and len(links) >= 3
    for href in links:
        assert client.get(href).status_code == 200, href
    # the cooperation page draws the same list after its own tile: one source
    from pages import services as pages_services

    with translation.override("it"):
        assert [p["url"] for p in pages_services.cooperation_places()] == links[1:]
    assert section.find_previous("section", id="formulaire") is not None, "after the form's section"


@pytest.mark.django_db
@pytest.mark.parametrize("url", [INSTITUTION_URL, UNIVERSITY_URL])
def test_a_post_with_gate_g2_closed_is_still_refused(client, seeded, url):
    response = client.post(url, honeypot(collaboration_payload()))
    assert response.status_code == 403


# ---- the module and the sheet ---------------------------------------------------------------------------------------
def _css(path: Path) -> str:
    return re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)


def test_the_one_script_still_fetches_nothing_stores_nothing_and_writes_no_markup():
    code = re.sub(r"/\*.*?\*/", "", SOURCE.read_text(encoding="utf-8"), flags=re.S)
    code = re.sub(r"(?m)^\s*//[^\n]*|(?<=[;{}\s])//[^\n]*", "", code)
    for banned in (
        "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "import(", "localStorage", "sessionStorage",
        "document.cookie", "indexedDB", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
        "new Function", ".submit(", "FormData", ".animate(", "requestAnimationFrame", "moto/engine",
    ):  # fmt: skip
        assert banned not in code, banned
    # there is ONE composer: no second script of the same kind came with the proposal band
    assert not [
        p.name for p in (ROOT / "static" / "js" / "src").glob("*.js") if p.name.startswith(("proposta", "proposal"))
    ]


def test_the_sheet_reuses_the_composer_s_rules_and_uses_tokens_and_logical_properties():
    raw = SHEET.read_text(encoding="utf-8")
    css = _css(SHEET)
    assert '@import url("../ecosystem/_aziende.css");' in raw and '@import url("../css/v5/_sezioni.css");' in raw
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css), "tokens only"
    assert "clamp(" not in css and "text-transform" not in css and "backdrop-filter" not in css
    sizes = re.findall(r"font-size:\s*([^;]+);", css)
    assert sizes and all(size.startswith("var(--t-") for size in sizes), sizes
    assert not re.search(r"(?<![a-z-])(margin|padding|border)-(left|right)\b|(?<![a-z-])(left|right):", css)
    assert not re.search(r"text-align:\s*(left|right)", css)
    assert "@keyframes" not in css and "animation:" not in css and not re.search(r"\btranslate[XY(]|transform:", css)
    known = (ROOT / "static" / "css" / "v5" / "tokens.css").read_text(encoding="utf-8")
    for var in set(re.findall(r"var\((--[a-z0-9-]+)", css)):
        assert f"{var}:" in known, var
    assert ".btn--primary" not in css and "text-on-night" not in css and "line-night" not in css
    # the rules of the composer are not copied: the tick, the chips and the bar are drawn by _aziende.css alone
    for owned in ("imprese-aree__spunta::after", "imprese-aree__barra:not", "imprese-aree__scelte {"):
        assert owned in _css(TOOL_SHEET) and owned not in css, owned
    assert "html.js .proposta" in css, "the light ground restates only what the composer drew for the night"
    assert (ROOT / "static" / "css" / "dist" / "enquiries" / "proposta.css").exists(), "npm run build:css"
    assert "proposta" not in (ROOT / "static" / "css" / "main.css").read_text(encoding="utf-8")

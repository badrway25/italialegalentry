"""
ILE-6.2C — «Area aziende» (owner's mandate of 28 Nov 2026): the Espace Entreprises' new band.

Under the entrance, before the prescribed quotation, one band on the night: the owner's title and text, the eleven areas in
one raised sheet (two columns, one glyph each, no numeral), the mandatory note as a formal paragraph, and one call to
action that leads to the page's own «Recueil des besoins» section. What the page already showed is kept (the prescribed
title and introduction, the quotation, the three moments, the form block, the further links).

The Italian is the owner's wording, character for character; French, English and Arabic are the team's translations,
checked against the forbidden formulations. Presentation is judged in Chromium (the lane's stills).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings

from cms import forbidden, locked_content
from core import icons
from ecosystem import services

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
SHEET = ROOT / "apps" / "ecosystem" / "static" / "ecosystem" / "_companies.css"

TITLE_IT = "Mobilità internazionale e soluzioni per le imprese."
LEAD_IT = (
    "Italy Legal Entry si rivolge alle imprese italiane ed estere interessate all’assunzione di lavoratori stranieri, "
    "alla mobilità internazionale del personale e allo sviluppo di opportunità di cooperazione economica. "
    "L’obiettivo è facilitare la comprensione delle procedure, degli adempimenti e delle opportunità previste dalla "
    "normativa italiana ed europea."
)
AREAS_IT = (
    "Assunzioni nell’ambito del decreto flussi, in quota e fuori quota.",
    "Assistenza nella predisposizione delle domande di nulla osta al lavoro.",
    "Verifica dei requisiti aziendali e documentali.",
    "Lavoro stagionale e non stagionale.",
    "Carta Blu UE e lavoratori altamente qualificati.",
    "Formazione professionale nei Paesi di origine.",
    "Mobilità internazionale del personale.",
    "Monitoraggio delle scadenze e delle procedure.",
    "Assistenza in caso di rigetti, dinieghi e ritardi.",
    "Adempimenti successivi all’ingresso.",
    "Internazionalizzazione delle imprese.",
)
NOTE_IT = (
    "Le prestazioni professionali riservate saranno svolte da professionisti abilitati. Italy Legal Entry non svolge "
    "direttamente attività di ricerca, selezione o intermediazione del personale; tali attività potranno essere "
    "sviluppate attraverso collaborazioni con operatori debitamente autorizzati."
)
CTA_IT = (
    "Sei un’azienda interessata ad assumere personale straniero? Contattaci per una valutazione delle tue esigenze."
)


def _main(html: str) -> BeautifulSoup:
    return BeautifulSoup(html.split('<main id="main-content"', 1)[1].split("</main>", 1)[0], "html.parser")


def _text(node) -> str:
    return " ".join(node.get_text(" ").split())


@pytest.fixture
def closed(client, seeded, legal_published):
    """Gate G3 closed, as production is."""

    def fetch(lang: str) -> BeautifulSoup:
        response = client.get(f"/{lang}/entreprises/")
        assert response.status_code == 200
        return _main(response.content.decode("utf-8"))

    return fetch


@pytest.fixture
def opened(client, seeded, phase3_open, legal_published):
    def fetch(lang: str) -> BeautifulSoup:
        response = client.get(f"/{lang}/entreprises/")
        assert response.status_code == 200
        return _main(response.content.decode("utf-8"))

    return fetch


def _band(soup: BeautifulSoup):
    band = soup.select_one("section#aree.sez.imprese-aree")
    assert band is not None
    return band


# ---- the owner's Italian, verbatim -------------------------------------------------------------------------------------
def test_the_band_says_the_owners_italian_word_for_word(closed):
    band = _band(closed("it"))
    assert _text(band.select_one("h2#aree-header")) == TITLE_IT
    assert _text(band.select_one(".testa__lead")) == LEAD_IT
    assert [_text(li.select_one(".imprese-aree__nome")) for li in band.select("ul.imprese-aree__lista > li")] == list(
        AREAS_IT
    )
    assert _text(band.select_one("p.imprese-aree__nota")) == NOTE_IT
    assert _text(band.select_one("p.imprese-aree__invito-testo")) == CTA_IT


# ---- four languages ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_band_is_complete_in_every_language_and_never_forbidden(closed, lang):
    band = _band(closed(lang))
    assert band["aria-labelledby"] == "aree-header" and band.select_one("h2#aree-header").get_text(strip=True)
    assert band.select_one(".testa__lead").get_text(strip=True)
    names = [_text(n) for n in band.select(".imprese-aree__nome")]
    assert len(names) == 11 and all(names) and len(set(names)) == 11
    note = _text(band.select_one("p.imprese-aree__nota"))
    cta = band.select_one(".imprese-aree__invito")
    assert note and _text(cta.select_one("p")) and _text(cta.select_one("a.btn"))
    assert band.select_one("ul.imprese-aree__lista")["aria-label"]
    assert forbidden.scan(_text(band)) == [], lang
    if lang != "fr":
        # a translated page never shows the French source: EVERY element differs from its French twin (one string that
        # fell back to French would pass a comparison of the whole band)
        french = _band(closed("fr"))
        pairs = [
            (band.select_one("h2#aree-header"), french.select_one("h2#aree-header")),
            (band.select_one(".testa__lead"), french.select_one(".testa__lead")),
            (band.select_one("p.imprese-aree__nota"), french.select_one("p.imprese-aree__nota")),
            (band.select_one("p.imprese-aree__invito-testo"), french.select_one("p.imprese-aree__invito-testo")),
            (band.select_one("a.btn"), french.select_one("a.btn")),
            (band.select_one("ul.imprese-aree__lista"), french.select_one("ul.imprese-aree__lista")),
        ]
        pairs += list(zip(band.select(".imprese-aree__nome"), french.select(".imprese-aree__nome"), strict=True))
        for ours, theirs in pairs:
            assert _text(ours) != _text(theirs), (lang, _text(theirs))
        assert (
            band.select_one("ul.imprese-aree__lista")["aria-label"]
            != french.select_one("ul.imprese-aree__lista")["aria-label"]
        )


def test_the_arabic_band_is_arabic_and_the_page_mirrors(closed):
    soup = closed("ar")
    band = _band(soup)
    assert re.search(r"[؀-ۿ]", _text(band.select_one("h2")))
    assert "Mobilité" not in _text(band) and "entreprises" not in _text(band)


# ---- structure ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("state", ["closed", "opened"])
def test_the_areas_are_a_two_column_list_with_one_glyph_each_and_no_numeral(request, state):
    band = _band(request.getfixturevalue(state)("it"))
    assert band["data-ground"] == "night" and band["data-rhythm"] == "band"
    # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: the band held no role=status and no aside. Now: the tool's two live regions (the count of the chosen areas, the filter's count of the areas shown) are the only role=status; still no alert, no aside, no list-as-table, no card.
    lista = band.select_one("ul.imprese-aree__lista")
    assert lista is not None and not band.select("ol, table, .card, [role=alert], aside")
    assert len(band.select("[role=status]")) == 2
    items = lista.select(":scope > li.imprese-aree__voce")
    assert len(items) == 11
    glyphs = []
    for item in items:
        marks = item.select(':scope > span.imprese-aree__segno[aria-hidden="true"] svg')
        assert len(marks) == 1, item
        glyphs.append(re.search(r"#icon-([a-z0-9-]+)", marks[0].select_one("use")["href"]).group(1))
        assert not re.search(r"\d", item.get_text()), "no numeral: the areas are not a sequence"
        # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: an area held no control. Now: an area holds ONE checkbox with its label and no link or button: it is a subject the person may choose, never a link.
        assert not item.select("a, button"), "an area is a subject, not a link"
        assert len(item.select("input[type=checkbox]")) == 1 and len(item.select("label")) == 1
    assert glyphs == [icons.resolve(g) for g in icons.COMPANY_AREA]
    assert len(set(glyphs)) == 11
    assert not [g for g in glyphs if "check" in g], "never a check on a list that is not a sequence"


def test_the_note_is_a_formal_paragraph_beside_the_areas_and_the_call(closed):
    band = _band(closed("it"))
    note = band.select_one("p.imprese-aree__nota")
    assert note is not None and note.name == "p" and not note.find_parent("aside")
    assert not note.has_attr("hidden") and not note.find_parent(attrs={"hidden": True})
    # always visible, in the same band as the list and the call: no disclosure, no tab, no script-dependent reveal
    assert note.find_parent("section") is band.select_one("ul.imprese-aree__lista").find_parent("section")
    assert not band.select("details, summary, [aria-expanded], [data-sec-js]")


def test_one_call_to_action_leads_to_the_existing_needs_section_and_opens_no_gate(closed, opened):
    for fetch in (closed, opened):
        soup = fetch("it")
        band = _band(soup)
        # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: the band held ONE a.btn: the call. Now: the call (a.btn--invito, shown while the script is not running) and the panel's plain way to write both lead to #formulaire; no other link or button in the band is a primary; the tool's own controls are the filter's chips and the panel's.
        calls = [a for a in band.select("a.btn") if a["href"] == "#formulaire"]
        assert len(calls) == 2 and calls[0].find_parent(class_="imprese-aree__invito")
        assert not band.select(".btn--primary"), "the page's one primary stays the form's submit"
        assert len(soup.select(".btn--primary")) <= 1
        target = soup.select_one("section#formulaire")
        assert target is not None and "chapter--area" in target["class"]
        # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: the band held no input. Now: the band holds the areas' checkboxes only: no form, no text field, no name attribute, nothing posted.
        assert not band.select("form, textarea, select, input:not([type=checkbox]), [name]")
        assert len(band.select("input[type=checkbox]")) == 11
    # the closed gate's notice of the form block is still there, and the form is not duplicated
    closed_soup = closed("it")
    assert closed_soup.select_one("section#formulaire")
    assert len(closed_soup.select("form")) <= 1


def test_the_dom_order_is_the_reading_order_statement_call_sheet_note(closed):
    """One order at every width: the call stands before the sheet, the note closes the band (grid areas follow it)."""
    band = _band(closed("it"))
    grid = band.select_one(".imprese-aree__grid")
    order = [child["class"][0] for child in grid.find_all(recursive=False)]
    # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: statement, call, sheet, note. Now: statement, call (the plain band), the bench (the filter's chips and the sheet), the panel «Votre sélection», the note: the note closes the band at every width.
    assert order == [
        "imprese-aree__testa",
        "imprese-aree__invito",
        "imprese-aree__banco",
        "imprese-aree__selezione",
        "imprese-aree__nota",
    ]
    assert band.select_one(".imprese-aree__banco > .imprese-aree__foglio ul.imprese-aree__lista")


def test_the_band_stands_under_the_entrance_and_before_the_prescribed_quotation(closed):
    soup = closed("fr")
    band = _band(soup)
    assert band.find_previous("h1") is not None
    assert band.find_next_sibling("section") is soup.select_one("section#demarche")
    ids = [s.get("id") for s in soup.select("main > section, section.sez, section.chapter") if s.get("id")]
    assert ids.index("aree") < ids.index("demarche") < ids.index("trois-temps") < ids.index("formulaire")


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_everything_the_page_already_showed_is_kept(closed, lang):
    soup = closed(lang)
    assert len(soup.select("h1")) == 1
    assert _text(soup.select_one("section#demarche blockquote.imprese-citazione p"))
    assert len(soup.select("section#trois-temps ol.flusso__tappe > li")) == 3
    assert soup.select_one("section#formulaire")
    assert soup.select_one("h1").get_text(strip=True)
    assert soup.select_one("section.ecosistema-approdo") is not None


def test_the_prescribed_title_and_introduction_still_head_the_page(closed):
    soup = closed("fr")
    assert _text(soup.select_one("h1")) == locked_content.text("p1.companies.title", "fr")
    assert _text(soup.select_one(".ingresso__lead")) == locked_content.text("p1.companies.intro", "fr")


def test_the_needs_are_never_job_offers(closed):
    text = _text(_band(closed("it"))).lower()
    for word in ("offerta di lavoro", "offerte di lavoro", "candidat", "curricul", "posizioni aperte", "garantit"):
        assert word not in text, word


# ---- python data ------------------------------------------------------------------------------------------------------
def test_the_areas_are_data_in_code_with_registry_glyphs():
    assert len(icons.COMPANY_AREA) == 11 and len(set(icons.COMPANY_AREA)) == 11
    assert set(icons.COMPANY_AREA) <= set(icons.SYMBOLS)
    assert "users" not in icons.COMPANY_AREA and not set(icons.COMPANY_AREA) & set(icons.CHECK_BEARING)
    for group in icons.TWINS:
        assert len(set(icons.COMPANY_AREA) & group) <= 1, group
    areas = services.company_areas()
    assert [a["glyph"] for a in areas] == list(icons.COMPANY_AREA)
    assert all(str(a["label"]) for a in areas)


# ---- the sheet --------------------------------------------------------------------------------------------------------
def test_the_sheet_is_two_columns_from_48rem_and_the_areas_follow_the_dom_order():
    css = re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8"), flags=re.S)
    rules = css[css.index(".imprese-aree__grid") :]
    media = re.search(r"@media \(min-width: 48rem\) \{(.*?)\n\}\n", rules, flags=re.S)
    assert media and re.search(r"\.imprese-aree__lista \{[^}]*grid-template-columns:\s*repeat\(2,", media.group(1))
    # the phone's order is the DOM's; the desktop's keeps the call before the sheet and the note last
    assert 'grid-template-areas: "testa" "invito" "foglio" "nota";' in rules
    assert '"testa foglio" "invito foglio" "nota nota"' in rules


def test_the_band_s_rules_use_the_scale_and_logical_properties_only():
    css = re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8"), flags=re.S)
    block = css[css.index(".imprese-aree__grid") :]
    assert "clamp(" not in block and not re.search(r"font-size:\s*[0-9.]+(px|rem|em)", block)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block), "no raw colour"
    assert "--f-display-inst" not in block, "the serif is the home's"
    assert not re.search(r"(?<![a-z-])(margin|padding|border)-(left|right)\b|(?<![a-z-])(left|right):", block)
    assert "@keyframes" not in block and "animation" not in block, "no animation of its own"
    assert "backdrop-filter" not in block and "box-shadow" not in block

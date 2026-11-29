"""
ILE-6.2B — «Area privati» (the owner's mandate of 28 Nov 2026): /parcours/ opens on «Il tuo percorso verso l'Italia.»,
its text, and the fourteen categories as grouped ledgers — ONE shared partial (pathways/_categorie.html) on BOTH states
of the page (the interim page while gate G3 is closed, the open page after it).

What is held, in the rendered HTML and in the built sheet (the presentation was judged in a real browser — the stills of
C:/tmp/ile_v5_council/release/ILE-6.2/stills/b):

* the title and the text of the owner, in the four languages, the Italian character for character;
* the fourteen categories, in families, each with one glyph of the registry, none a card, none a numeral; the data is
  code (pathways.categories) — a subject, not a sheet: no duplicate of the eight prescribed pathways;
* a category is a link only where a page answers today (never a dead link): every category is plain text while gate G3
  is closed, the diplomas and living categories lead to their pages once it opens, and those pages answer 200;
* the questionnaire stays the page's one primary action; nothing legal is stated; no forbidden formulation;
* the sheet draws it in tokens and logical properties — no serif, no literal font size, no inline style.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext

from cms.forbidden import scan
from core import icons
from pathways import categories

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)

TITLE_IT = "Il tuo percorso verso l’Italia."
TEXT_IT = (
    "Ogni persona ha una storia, esigenze e obiettivi differenti. Italy Legal Entry nasce per aiutare i cittadini di "
    "tutto il mondo a comprendere le opportunità di ingresso e soggiorno legale in Italia, individuando le "
    "informazioni pertinenti alla propria situazione."
)
#: the owner's fourteen, in the owner's order (BRIEF §5, 6.2B)
OWNER_ORDER_IT = (
    "Lavoro subordinato e decreto flussi",
    "Lavoro stagionale",
    "Lavoro autonomo",
    "Studio e formazione",
    "Ricongiungimento familiare",
    "Turismo e visite",
    "Carta Blu UE",
    "Nomadi digitali",
    "Investimenti e attività imprenditoriali",
    "Permessi di soggiorno e rinnovi",
    "Cittadinanza",
    "Riconoscimento dei titoli e delle qualifiche",
    "Rigetti e dinieghi",
    "Vivere e integrarsi in Italia",
)
#: the French msgids of the two paragraphs (the catalogue's source) — each language is checked against ITS entry
TEXT_MSGID = (
    "Chaque personne a une histoire, des besoins et des objectifs différents. Italy Legal Entry est né pour aider les "
    "citoyens du monde entier à comprendre les possibilités d’entrée et de séjour légal en Italie, en repérant les "
    "informations pertinentes pour leur situation."
)
NOTE_MSGID = (
    "Les informations présentées ont un caractère général et ne constituent pas un conseil juridique individuel."
)
#: the wording the review of ILE-6.2B corrected, pinned so that a swap or a regression is seen
PINNED = {
    "en": {
        "recognition_of_qualifications": "Recognition of diplomas and qualifications",
        "living_and_settling": "Living and integrating in Italy",
    },
    "ar": {
        "seasonal_work": "العمل الموسمي",
        "rejections_and_refusals": "رفض الطلبات وقرارات عدم القبول",
    },
}
TITLE = {
    "fr": "Votre parcours vers l’Italie.",
    "it": TITLE_IT,
    "en": "Your path to Italy.",
    "ar": "طريقكم إلى إيطاليا.",
}


def _main(html: str) -> BeautifulSoup:
    return BeautifulSoup(html.split('<main id="main-content"', 1)[1].split("</main>", 1)[0], "html.parser")


def _block(client, lang: str) -> BeautifulSoup:
    response = client.get(f"/{lang}/parcours/")
    assert response.status_code == 200, (lang, response.status_code)
    block = _main(response.content.decode("utf-8")).select_one("section.privati#categorie")
    assert block is not None, lang
    return block


def _section_ids(main: BeautifulSoup) -> list[str]:
    return [s.get("id") or " ".join(s.get("class", [])) for s in main.select("section")]


# ---- the data -------------------------------------------------------------------------------------------------


def test_the_fourteen_categories_are_structured_data_in_the_owner_s_order():
    assert len(categories.CATEGORIES) == 14
    keys = [c.key for c in categories.CATEGORIES]
    assert len(set(keys)) == 14
    families = {f.key for f in categories.FAMILIES}
    assert 3 <= len(families) <= 4
    assert all(c.family in families for c in categories.CATEGORIES)
    # each category one glyph that exists, no glyph twice, no twins and no check-bearing glyph on the page
    glyphs = [c.icon for c in categories.CATEGORIES]
    assert len(set(glyphs)) == 14
    assert all(g in icons.SYMBOLS for g in glyphs)
    for twins in icons.TWINS:
        assert len(twins & set(glyphs)) <= 1, twins
    assert not set(glyphs) & set(icons.CHECK_BEARING)


def test_a_category_is_a_subject_not_one_of_the_eight_prescribed_pathways():
    assert not set(icons.PATHWAY) & {c.key for c in categories.CATEGORIES}
    assert not list((ROOT / "apps/pathways/migrations").glob("*categor*"))


# ---- the texts, in the four languages -------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_title_and_text_in_every_language(client, lang):
    block = _block(client, lang)
    assert block.select_one("h2#privati-title").get_text(strip=True) == TITLE[lang]
    text = block.select_one("p.privati__testo").get_text(strip=True)
    labels = [li.select_one(".privati__etichetta").get_text(strip=True) for li in block.select("li[data-categoria]")]
    assert len(labels) == 14 and len(set(labels)) == 14
    # each language against ITS catalogue entry (not only the Italian): a wrong or swapped translation is seen
    with translation.override(lang):
        assert text == gettext(TEXT_MSGID)
        assert block.select_one("p.privati__nota").get_text(strip=True) == gettext(NOTE_MSGID)
        assert labels == [
            str(c.label) for family in categories.FAMILIES for c in categories.CATEGORIES if c.family == family.key
        ]
        assert [h.get_text(strip=True) for h in block.select("h3.privati__nome")] == [
            str(f.label) for f in categories.FAMILIES
        ]
    if lang != "fr":
        assert text != TEXT_MSGID  # the French source is not shown on another language's page
    for key, wording in PINNED.get(lang, {}).items():
        assert block.select_one(f'li[data-categoria="{key}"] .privati__etichetta').get_text(strip=True) == wording
    if lang == "it":
        assert text == TEXT_IT
        assert sorted(labels) == sorted(OWNER_ORDER_IT)
    if lang == "ar":
        assert all(re.search(r"[\u0600-\u06FF]", label) for label in labels)
        assert all(re.search(r"[\u0600-\u06FF]", h.get_text()) for h in block.select("h3.privati__nome"))
    assert len(block.select("h3.privati__nome")) == 3


def test_the_italian_labels_follow_the_owner_s_order_inside_each_family(client):
    block = _block(client, "it")
    rank = {label: i for i, label in enumerate(OWNER_ORDER_IT)}
    for family in block.select(".privati__famiglia"):
        # (ILE-7.2: a row also holds its two ways forward — the category's NAME is its «privati__etichetta»)
        ranks = [
            rank[li.select_one(".privati__etichetta").get_text(strip=True)] for li in family.select("li[data-categoria]")
        ]
        assert ranks and ranks == sorted(ranks), family.get("data-famiglia")


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_no_forbidden_formulation(client, lang):
    block = _block(client, lang)
    assert scan(block.get_text(" ", strip=True)) == []


# ---- the structure --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_grouped_ledgers_each_row_with_one_glyph_and_no_card_no_number(client, lang):
    block = _block(client, lang)
    assert len(block.select("li[data-categoria]")) == 14
    for family in block.select(".privati__famiglia"):
        heading = family.select_one("h3.privati__nome")
        ul = family.select_one("ul.privati__voci")
        assert ul["aria-labelledby"] == heading["id"]
        # a register of named entities (the section library's marker, V5.22 §4.10): its glyphs all or none, ONE register
        # in the interior pages' icon budget (tests/frontend/test_interior_w3_f1.py)
        assert ul.has_attr("data-registro")
    for li in block.select("li[data-categoria]"):
        assert len(li.select("svg.privati__icona[aria-hidden='true']")) == 1
    assert not block.select(".card, .tile, ol")
    # RESTATED for ILE-7.2 (the owner's mandate of 29 Nov 2026 §14: «a search, filters»). Was: no button anywhere in
    # the block. Now the block holds the shared filter's tools — real buttons, `hidden` in the markup until the module
    # runs — while the ledger itself still draws none: a row is a link or a native disclosure
    assert not block.select("[style], script, img, figure, form, .btn--primary")
    assert not block.select(".privati__registro button")
    assert all(button.find_parent(attrs={"hidden": True}) is not None for button in block.select("button"))
    assert len(block.select("p.privati__nota")) == 1


def test_the_note_says_this_is_not_individual_advice_and_never_that_something_is_in_preparation(client):
    """RESTATED at integration (29 Nov 2026): the lane's line also said «the sheets are in preparation». The site never
    says so (V5.12 §8, held by apps/pathways/tests/test_views.py::test_unpublished_pathway_has_no_link: a subject
    without a sheet is listed without a link, never announced). The note keeps the one thing it must say."""
    note = _block(client, "it").select_one("p.privati__nota").get_text(strip=True)
    assert "consulenza legale individuale" in note and "in preparazione" not in note
    note_en = _block(client, "en").select_one("p.privati__nota").get_text(strip=True)
    assert "individual legal advice" in note_en and "being prepared" not in note_en
    for lang, never in (("fr", "en préparation"), ("ar", "قيد الإعداد")):
        assert never not in _block(client, lang).get_text(" ", strip=True), lang


# ---- both states of the page ----------------------------------------------------------------------------------


def test_closed_state_the_interim_page_shows_the_block_and_every_category_is_plain_text(client, legal_published):
    html = client.get("/it/parcours/").content.decode("utf-8")
    assert "page-pathways--interim" in html
    main = _main(html)
    block = main.select_one("section.privati#categorie")
    assert block is not None
    # RESTATED for ILE-7.2 (the owner's mandate of 28 Nov 2026 §13: «each category must be able to grow towards … access
    # to the orientation; a request for assistance»). Was: no link at all in the block. Now: still no link to a
    # category's own page (none answers), and each category opens on the two ways that DO exist — the questionnaire,
    # which answers, and a message to the site's one public address (tests/frontend/test_pathways_tools_ile72.py)
    assert not block.select("a.privati__riga--link"), "no category leads to a page while those pages answer 404"
    ways = {a["href"].split("?", 1)[0] for a in block.select("a")}
    assert len(ways) == 2 and "/it/orientation/" in ways and client.get("/it/orientation/").status_code == 200
    assert len({way for way in ways if way.startswith("mailto:")}) == 1, "one recipient: the public address"
    # the page keeps what it showed: the entrance's panel is the one primary action, the notice, the rail
    assert len(main.select(".btn--primary")) == 1
    assert main.select_one("section.esplora-attesa") and main.select_one("section.esplora-come#orientation")
    # and the new statement stands under the entrance, before the notice
    ids = _section_ids(main)
    assert ids.index("categorie") < next(i for i, o in enumerate(ids) if "esplora-attesa" in o)


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_open_state_the_open_page_shows_the_block_and_seven_categories_lead_to_live_pages(
    client, seeded, phase3_open, legal_published, lang
):
    html = client.get(f"/{lang}/parcours/").content.decode("utf-8")
    assert "page-pathways--index" in html
    main = _main(html)
    block = main.select_one("section.privati#categorie")
    assert block is not None
    # (ILE-7.2: a category's own page is the row's link, «privati__riga--link»; the other rows open on two ways)
    links = {a.find_parent("li")["data-categoria"]: a["href"] for a in block.select("a.privati__riga--link")}
    assert links == {
        "recognition_of_qualifications": f"/{lang}/diplomes-et-titres/",
        "living_and_settling": f"/{lang}/vivre-en-italie/",
        # the five whose prescribed sheet is live: the block no longer stands over the explorer as a dead end
        "salaried_work_flows": f"/{lang}/parcours/salaried_work/",
        "eu_blue_card": f"/{lang}/parcours/skilled_work_eu_blue_card/",
        "self_employment": f"/{lang}/parcours/self_employment_entrepreneurship/",
        "study_and_training": f"/{lang}/parcours/study_and_training_in_italy/",
        "family_reunion": f"/{lang}/parcours/family_reunification/",
    }
    for href in links.values():
        assert client.get(href).status_code == 200, href
    # one sign for a link on the page: the explorer's arrow, and the arrow keeps its RTL mirroring class
    assert all(a.select_one("svg.privati__vai.icon--flip-rtl") for a in block.select("a.privati__riga--link"))
    # the same addresses as the explorer's rows for the same pathways
    explorer = {a["href"] for a in main.select(".esplora__link[href]")}
    assert {links[k] for k in links if k not in ("recognition_of_qualifications", "living_and_settling")} <= explorer
    assert len(main.select(".btn--primary")) == 1
    assert main.select_one("section.esplora-sez") and main.select_one("section.esplora-come#orientation")
    ids = _section_ids(main)
    assert ids.index("categorie") < next(i for i, o in enumerate(ids) if "esplora-sez" in o)


def test_both_templates_include_the_one_partial_and_the_pattern_is_named():
    for name in ("index_interim.html", "index.html"):
        source = (ROOT / "templates/pathways" / name).read_text(encoding="utf-8")
        assert source.count('{% include "pathways/_categorie.html"') == 1, name
    partial = (ROOT / "templates/pathways/_categorie.html").read_text(encoding="utf-8")
    assert "21st.dev" in partial and "features-4" in partial
    assert partial.count("{% for item in family.items %}") == 1


# ---- the sheet ------------------------------------------------------------------------------------------------


def test_the_sheet_draws_the_ledger_in_tokens_and_logical_properties():
    sheet = ROOT / "apps/pathways/static/pathways"
    code = re.sub(r"/\*.*?\*/", "", (sheet / "_privati.css").read_text(encoding="utf-8"), flags=re.S)
    assert '@import url("_privati.css");' in (sheet / "index.css").read_text(encoding="utf-8")
    assert "clamp(" not in re.sub(r"(gap|padding[\w-]*|margin[\w-]*)\s*:[^;]*;", "", code)
    assert not re.search(r"font-size:\s*[\d.]+(px|rem|em)", code)
    assert "font-family" not in code and "--f-display-inst" not in code
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", code)
    assert not re.search(r"\b(margin|padding)-(left|right)\b|\b(left|right)\s*:|text-align:\s*(left|right)", code)
    built = (ROOT / "static/css/dist/pathways/index.css").read_text(encoding="utf-8")
    assert ".privati__famiglia" in built and ".privati__riga--link" in built
    # the arrow's nudge moves the separate `translate` property: `transform` would replace the RTL mirroring
    assert not re.search(r"\.privati__vai[^{]*\{[^}]*transform", code)
    assert "translate:" in code
    # --t-lead is the page header's lead only; line heights come from the scale's paired tokens
    assert "--t-lead" not in code and not re.search(r"line-height:\s*[\d.]+\s*;", code)

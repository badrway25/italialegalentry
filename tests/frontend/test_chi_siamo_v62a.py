"""
ILE-6.2A — «Chi siamo» on /le-projet/ (the owner's mandate of 28 Nov 2026): what the server renders and what the sheet may
say. The owner's Italian wording is asserted character for character; French, English and Arabic are the team's
translations and are asserted present, distinct from the French source and clear of the forbidden formulations. The
sequence is editorial, so it shows in both gate states, beside the prescribed blocks the page keeps.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.utils import translation
from django.utils.translation import gettext

from cms import forbidden
from core import icons
from pages import content

pytestmark = pytest.mark.compliance

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "apps" / "pages" / "static" / "pages" / "css" / "_projet.css"
TEMPLATE = ROOT / "templates" / "pages" / "partials" / "projet" / "_chi_siamo.html"

#: the owner's wording (BRIEF §5, 6.2A), Italian, verbatim, in the order of content.CHI_SIAMO_* (title, presentation × 3,
#: origins title, origins, mission title, mission, vision title, vision, values title, values × 7)
OWNER_IT = [
    "Chi siamo",
    "Italy Legal Entry è un progetto digitale italiano a vocazione internazionale, nato dall’incontro tra competenze "
    "giuridiche, innovazione tecnologica e cooperazione interculturale.",
    "L’iniziativa nasce dall’esigenza di superare la frammentazione delle informazioni in materia di mobilità "
    "internazionale, offrendo a cittadini e imprese un punto di riferimento accessibile, multilingue e orientato "
    "alla comprensione delle procedure previste dall’ordinamento italiano.",
    "Il progetto adotta un approccio multidisciplinare, valorizzando le competenze giuridiche, tecnologiche, "
    "formative e interculturali.",
    "Le origini del progetto",
    "Italy Legal Entry nasce da un’idea dell’Avv. Kaoutar Badrane, maturata attraverso una pluriennale "
    "esperienza professionale nell’ambito del diritto internazionale, comparato e dell’immigrazione. Dall’osservazione "
    "delle difficoltà incontrate da cittadini e imprese nelle procedure transnazionali prende forma un progetto che "
    "integra conoscenza giuridica, strumenti digitali e orientamento personalizzato.",
    "Missione",
    "Rendere le informazioni accessibili, semplificare la comprensione delle procedure e favorire percorsi di "
    "mobilità internazionale consapevoli, trasparenti e rispettosi della legalità.",
    "Visione",
    "Costruire un ecosistema digitale internazionale capace di orientare persone e imprese prima, durante e dopo "
    "l’ingresso in Italia, attraverso strumenti innovativi e una rete qualificata di competenze.",
    "Valori",
    "Legalità",
    "Trasparenza",
    "Accessibilità delle informazioni",
    "Innovazione tecnologica responsabile",
    "Tutela dei diritti",
    "Cooperazione internazionale",
    "Inclusione e rispetto delle diversità culturali",
]
OWNER_VALUES = OWNER_IT[-7:]

COGNATES = {"Mission", "Vision"}  # the same word in French and English
SEQUENCE = ("chi-siamo", "chi-missione-visione", "chi-valori")


def _main(html: str) -> BeautifulSoup:
    return BeautifulSoup(html.split('<main id="main-content"', 1)[1].split("</main>", 1)[0], "html.parser")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split())


def _all_strings() -> list:
    return [
        content.CHI_SIAMO_TITLE,
        *content.CHI_SIAMO_PRESENTATION,
        content.CHI_SIAMO_ORIGINS_TITLE,
        content.CHI_SIAMO_ORIGINS,
        content.CHI_SIAMO_MISSION_TITLE,
        content.CHI_SIAMO_MISSION,
        content.CHI_SIAMO_VISION_TITLE,
        content.CHI_SIAMO_VISION,
        content.CHI_SIAMO_VALUES_TITLE,
        *(v.label for v in content.CHI_SIAMO_VALUES),
    ]


@pytest.fixture
def closed(client, seeded):
    """Gate G3 closed — production today."""

    def fetch(lang: str) -> BeautifulSoup:
        response = client.get(f"/{lang}/le-projet/")
        assert response.status_code == 200
        return _main(response.content.decode("utf-8"))

    return fetch


@pytest.fixture
def opened(client, seeded, phase3_open):
    def fetch(lang: str) -> BeautifulSoup:
        response = client.get(f"/{lang}/le-projet/")
        assert response.status_code == 200
        return _main(response.content.decode("utf-8"))

    return fetch


# ---- the texts ------------------------------------------------------------------------------------------------------
@pytest.mark.django_db
def test_the_italian_page_carries_the_owner_s_wording_verbatim(closed):
    main = closed("it")
    text = _text(main)
    for sentence in OWNER_IT:
        assert sentence in text, sentence
    assert [_text(li) for li in main.select("#chi-valori li.chi-valore")] == OWNER_VALUES


def test_the_italian_catalogue_is_the_owner_s_wording_and_the_others_are_translations():
    strings = _all_strings()
    assert len(strings) == len(OWNER_IT) == 18
    with translation.override("it"):
        assert [str(s) for s in strings] == OWNER_IT
    french = []
    with translation.override("fr"):
        french = [str(s) for s in strings]
    for lang in ("it", "en", "ar"):
        with translation.override(lang):
            shown = [str(s) for s in strings]
        assert all(t.strip() for t in shown), lang
        # a translation, never the French source left as it was (the two cognates of COGNATES excepted)
        untouched = [fr for fr, t in zip(french, shown) if fr == t and fr not in COGNATES]
        assert untouched == [], (lang, untouched)
    with translation.override("ar"):
        assert not re.search("[٠-٩]", " ".join(str(s) for s in strings)), "no Arabic-Indic digit"
        assert str(content.CHI_SIAMO_TITLE) == "من نحن"
    with translation.override("en"):
        assert str(content.CHI_SIAMO_TITLE) == "About us"
    assert french[0] == "Qui sommes-nous"


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_no_string_carries_a_forbidden_formulation_in_any_language(lang):
    with translation.override(lang):
        for source in _all_strings():
            assert forbidden.scan(str(source)) == [], (lang, str(source))


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_four_languages_render_the_whole_sequence(closed, lang):
    main = closed(lang)
    shown = _text(main)
    with translation.override(lang):
        for source in _all_strings():
            assert " ".join(str(source).split()) in shown, (lang, str(source)[:60])
    assert all(main.select_one(f"#{i}") is not None for i in SEQUENCE)
    assert forbidden.scan(shown) == []


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_sequence_shows_when_gate_g3_is_open_too(opened, lang):
    main = opened(lang)
    assert all(main.select_one(f"#{i}") is not None for i in SEQUENCE)
    assert main.select_one("#project-presentation") is not None, "«En bref» (G3) stays"


# ---- the structure --------------------------------------------------------------------------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_the_sequence_follows_the_frontispiece_and_precedes_the_kept_bands(closed, lang):
    main = closed(lang)
    bands = [s for s in main.select(".sez[data-ground]") if s.find_parent(class_="sez") is None]
    ids = [s.get("id") or s["class"][1] for s in bands]
    assert ids[:3] == list(SEQUENCE)
    # RESTATED for ILE-7.2 (the owner's directive of 29 Nov 2026, 18:15: «pages become interactive tools»). Was: the
    # spaces' band had no id, so it was listed by its class «projet-spazi». Now: it is «project-spaces», the anchor the
    # page's own index leads to (tests/frontend/test_chi_siamo_tools_ile72.py); the same four bands, in the same order
    assert ids[3:] == ["project-why", "project-promoter", "project-spaces", "projet-piede"]
    # the prescribed «Pourquoi», the promoter's plate with its seal and the four spaces are kept
    assert main.select_one("#project-why [data-locked='p2.forum.why.body']") is not None
    assert main.select_one("#project-promoter .projet-chi__lastra") is not None
    assert len(main.select("section.projet-spazi li.projet-spazio a[href]")) == 4


@pytest.mark.django_db
@pytest.mark.parametrize("state", ["closed", "opened"])
def test_no_two_neighbouring_bands_share_a_ground_in_either_gate_state(request, state):
    main = request.getfixturevalue(state)("it")
    bands = [s for s in main.select(".sez[data-ground]") if s.find_parent(class_="sez") is None]
    grounds = [s["data-ground"] for s in bands]
    one_kind = {"pietra": "stone"}
    for before, after in zip(grounds, grounds[1:]):
        assert one_kind.get(before, before) != one_kind.get(after, after), grounds
    expected = (
        ["paper", "stone", "paper"] + (["night"] if state == "opened" else []) + ["stone", "paper", "night", "paper"]
    )
    assert grounds == expected


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_compositions_are_different_blocks(closed, lang):
    main = closed(lang)
    pres = main.select_one("#chi-siamo")
    assert pres.select_one("h2#chi-siamo-title") is not None
    split = pres.select_one(".chi-presentazione__split")
    assert split.select_one("p.chi-presentazione__enunciato") is not None
    assert len(split.select(".chi-presentazione__testo > p")) == 2, "two paragraphs beside the large one"
    origins = split.select_one("section.chi-origini[aria-labelledby='chi-origini-title']")
    assert origins is not None and origins.select_one("h3#chi-origini-title") is not None
    # the outline: «Chi siamo» is the sequence's one h2; the four blocks under it are h3s
    sequence = main.select("#chi-siamo, #chi-missione-visione, #chi-valori")
    levels = [h.name for s in sequence for h in s.select("h1, h2, h3, h4")]
    # RESTATED for ILE-7.2 (the same directive). Was: h2, then four h3s (origins, mission, vision, values). Now the
    # presentation closes on a fifth block, «Une approche multidisciplinaire» (h3), whose four competences are h4s
    # under it — the outline stays a tree, never a flat run of headings
    assert levels == ["h2", "h3", "h3", "h4", "h4", "h4", "h4", "h3", "h3", "h3"], levels
    panels = main.select("#chi-missione-visione .chi-pannello")
    assert [p["id"] for p in panels] == ["chi-mission", "chi-vision"]
    assert "chi-pannello--carta" in panels[0]["class"] and "chi-pannello--notte" in panels[1]["class"]
    assert all(
        p.select_one("h3") is not None and p.select_one(".chi-pannello__glifo[aria-hidden='true'] svg") for p in panels
    )
    ledger = main.select_one("#chi-valori ul.chi-valori__registro[role='list']")
    items = ledger.select("li.chi-valore")
    assert len(items) == 7 and not ledger.select("a, button, article, figure, img")
    assert all(li.select_one(".chi-valore__glifo[aria-hidden='true'] svg") for li in items)
    glyphs = [li.select_one("svg use")["href"].split("#icon-")[1] for li in items]
    assert len(set(glyphs)) == 7, "one glyph each, none repeated"
    assert main.select_one("#chi-valori h3#chi-values-title") is not None
    assert ledger.has_attr("data-registro")
    # a register's glyphs never include a symbol that draws a check (the check rule), nor a utility glyph
    for glyph in glyphs + [p.select_one("svg use")["href"].split("#icon-")[1] for p in panels]:
        assert glyph not in icons.CHECK_BEARING, glyph
        assert icons.SYMBOLS[glyph].tier != icons.UTILITY, glyph


def test_the_template_has_no_inline_style_script_external_resource_or_figure():
    source = TEMPLATE.read_text(encoding="utf-8")
    body = source.split("{% endcomment %}", 1)[1]
    assert "style=" not in body and "<script" not in body and "http" not in body
    assert "<figure" not in body and "<img" not in body
    assert "21st.dev" in source and "About Section" in source and "About 3" in source, "the adapted pattern is named"


# ---- what was kept --------------------------------------------------------------------------------------------------
@pytest.mark.django_db
def test_the_navigation_label_is_kept_and_the_section_heading_says_chi_siamo(closed, client):
    """«Le projet» is an ordinary catalogue string but the label of the nav, the footer, the breadcrumbs and the folio —
    held by the navigation and footer tests of every page — so it stays; «Chi siamo» is the sequence's own heading."""
    with translation.override("it"):
        assert gettext("Le projet") == "Il progetto"
    html = client.get("/it/le-projet/").content.decode("utf-8")
    assert "Il progetto" in html
    assert closed("it").select_one("h2#chi-siamo-title").get_text(strip=True) == "Chi siamo"


@pytest.mark.django_db
def test_en_bref_stands_on_the_night_when_gate_g3_is_open(opened):
    band = opened("fr").select_one("section#project-presentation")
    assert band["data-ground"] == "night" and band.select_one("[data-locked='p3.hero.body']") is not None


@pytest.mark.django_db
def test_en_bref_is_absent_while_gate_g3_is_closed(closed):
    assert closed("fr").select_one("#project-presentation") is None


# ---- the sheet ------------------------------------------------------------------------------------------------------
def _chi_rules() -> str:
    css = re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8"), flags=re.S)
    return css[css.index(".chi-titolo") : css.index(".projet-tesi__griglia")]


def test_the_chi_siamo_rules_use_the_scale_the_tokens_and_logical_properties_only():
    css = _chi_rules()
    sizes = re.findall(r"font-size:\s*([^;]+);", css)
    assert sizes and all(re.fullmatch(r"var\(--t-[a-z0-9-]+\)", s.strip()) for s in sizes), sizes
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css), "no raw hex"
    assert "--f-display-inst" not in css and "serif" not in css
    physical = r"(?<![-\w])(margin|padding)-(left|right)\b|(?<![-\w])(left|right)\s*:|text-align:\s*(left|right)"
    assert not re.search(physical, css)
    assert "animation" not in css and "gradient" not in css and "backdrop-filter" not in css
    assert "box-shadow" not in css, "the panels are flat, like the home's doors: a hairline edge, no shadow"


def test_the_arabic_origins_keeps_the_latin_name_on_one_line():
    """The Latin-script name stays one run inside the Arabic sentence: a no-break space joins the two names (ar only)."""
    with translation.override("ar"):
        shown = str(content.CHI_SIAMO_ORIGINS)
    assert "Kaoutar Badrane" in shown
    with translation.override("it"):
        assert "Kaoutar Badrane" in str(content.CHI_SIAMO_ORIGINS), "the owner's Italian is untouched"


def test_the_arabic_mission_and_the_value_legality_use_one_term():
    with translation.override("ar"):
        assert "المشروعية" in str(content.CHI_SIAMO_MISSION)
        assert str(content.CHI_SIAMO_VALUES[0].label) == "المشروعية"

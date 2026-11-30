"""
ILE-7.9 — the letterhead's panels as ONE system (the owner's directive of 30 Nov 2026, §2 and §10: «mega menu premium
… raggruppamento intelligente dei collegamenti; icone coerenti; descrizioni sintetiche; immagini contestuali; call to
action evidenti»). What the server draws, the same in the bar and in the phone's sheet:

  * Privati: «Explorer par objectif» (the home's explorer's three families, into /parcours/#privati-…) and «Outils»
    (the area's entries, the own space aside: it is the feature card's kicker — and the questionnaire aside: it is
    where the feature card leads, so with the gate closed the panel has its one group);
  * Aziende: «Domaines d'intervention» (the businesses' tool's three groups, /entreprises/#aree-<group>, whose page
    carries the anchor) and «Agir» (the needs, the cooperation, the contact page's businesses' panel);
  * Chi siamo: «Le projet» (the page and its chapters) and «Le réseau» (today's entries, the Forum beside them), with
    its own photograph;
  * every link is a public route's (`public_url`): a closed page is not drawn; a line is in the page's language or
    absent; the ids of the page stay unique with both drawings on it.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.urls import reverse
from django.utils import translation

from cms.models import MenuLocation
from cms.templatetags import cms_nav

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[2]
ARABIC = re.compile(r"[؀-ۿ]")


def _menu(lang: str, path: str = "") -> dict:
    return {
        item.audience or item.url_name: item for item in cms_nav.build_menu(MenuLocation.MAIN, lang=lang, path=path)
    }


def _url(name: str, lang: str = "fr") -> str:
    with translation.override(lang):
        return reverse(name)


@pytest.mark.parametrize("gate", ["before_phase3", "phase3_open"])
def test_the_three_panels_hold_their_groups_from_live_content(request, seeded, legal_published, gate):
    request.getfixturevalue(gate)
    menu = _menu("fr")
    person, company, project = menu["person"], menu["company"], menu["pages:project"]

    # the questionnaire is where the feature card leads, never a row as well (the lead's review): with the gate
    # closed it was the tools' only row, so the panel has its one group
    wanted = ["Explorer par objectif", "Outils"] if gate == "phase3_open" else ["Explorer par objectif"]
    assert [g.heading for g in person.groups] == wanted
    parcours = _url("pathways:index")
    assert [e.url for e in person.groups[0].entries] == [
        f"{parcours}#privati-work",
        f"{parcours}#privati-study_family",
        f"{parcours}#privati-stay_life",
    ]
    assert all(e.icon and e.description for e in person.groups[0].entries)
    # the own space is the feature card's kicker, never a row as well
    assert person.space_label == "Votre parcours"
    rows = [e.url_name for g in person.groups for e in g.entries]
    assert "pathways:index" not in rows and "orientation:start" not in rows
    assert person.feature_entry is not None and person.feature_entry.url_name == "orientation:start"
    assert any(person.feature_entry is child for child in person.children), "the same object: it carries the mark"

    assert [g.heading for g in company.groups] == ["Domaines d’intervention", "Agir"]
    espace = _url("ecosystem:companies")
    assert [e.url for e in company.groups[0].entries] == [
        f"{espace}#aree-assunzione",
        f"{espace}#aree-conformita",
        f"{espace}#aree-formazione",
    ]
    agir = [e.url_name for e in company.groups[1].entries]
    assert agir[0] == "enquiries:company_needs" and agir[-2:] == ["pages:cooperation", "pages:contact"]
    assert company.groups[1].entries[-1].url.endswith("#pubblici-entreprises")
    assert company.space_label == "Espace Entreprises"

    assert [g.heading for g in project.groups] == ["Le projet", "Le réseau"]
    chapters = [e.url.rsplit("#", 1)[-1] for e in project.groups[0].entries[1:]]
    assert chapters == ["chi-siamo", "chi-competenze", "chi-missione-visione", "chi-valori"]
    assert project.groups[0].entries[0].url_name == "pages:project"
    reseau = [e.url_name for e in project.groups[1].entries]
    assert reseau[-2:] == ["forum:index", "pages:contact"]
    assert project.photo["src"].endswith("mains-ordinateur-documents-4x5-640.webp")
    assert project.photo["menu_only"]

    # the other doors keep one group of their own entries, the door's name as the card's kicker
    for audience in ("institution", "university"):
        if audience in menu:
            assert len(menu[audience].groups) == 1 and menu[audience].groups[0].entries == menu[audience].children
            assert menu[audience].space_label == menu[audience].label
    ids = [e.id for item in menu.values() for g in item.groups for e in g.entries]
    assert len(ids) == len(set(ids))
    # a cross-link is never the current page's mark (its own section carries it)
    assert not any(e.is_current for e in company.groups[1].entries if e.url_name == "pages:cooperation")


def test_a_page_that_is_not_public_is_not_drawn(seeded, legal_published, phase3_open, monkeypatch):
    """What the panels derive (`_facets`, `_link`) asks `public_url`: a closed page is not drawn — never a link that
    answers 404 — and a group left empty is not drawn either. The CMS's own entries keep their own rule (build_menu)."""
    real = cms_nav.public_url
    closed = {"forum:index", "pages:cooperation", "pathways:index"}
    monkeypatch.setattr(cms_nav, "public_url", lambda name, *a, **k: None if name in closed else real(name, *a, **k))
    menu = _menu("fr")
    assert "forum:index" not in [e.url_name for g in menu["pages:project"].groups for e in g.entries]
    assert "pages:cooperation" not in [e.url_name for e in menu["company"].groups[-1].entries]
    assert [g.heading for g in menu["person"].groups] == ["Outils"]
    assert all(e.url for item in menu.values() for g in item.groups for e in g.entries)


def test_an_arabic_panel_says_its_lines_in_arabic_or_not_at_all(seeded, legal_published, phase3_open):
    menu = _menu("ar")
    lines = [e.description for item in menu.values() for g in item.groups for e in g.entries if e.description]
    assert lines and all(ARABIC.search(line) for line in lines), lines
    assert all(ARABIC.search(g.heading) for item in menu.values() for g in item.groups if g.heading)
    assert all(ARABIC.search(e.description) for e in menu["person"].groups[0].entries)


@pytest.mark.parametrize("path", ["/it/", "/ar/", "/fr/le-projet/"])
def test_both_drawings_hold_the_groups_with_unique_ids(client, seeded, legal_published, phase3_open, path):
    html = client.get(path).content.decode()
    soup = BeautifulSoup(html, "html.parser")
    ids = Counter(el["id"] for el in soup.select("[id]"))
    assert not [i for i, n in ids.items() if n > 1]
    bar = soup.select(".site-header .portico [data-portico-group]")
    sheet = soup.select("#nav-sheet .nav-sheet__panel .portico__group-title")
    assert len(bar) >= 6 and len(sheet) == len([g for g in bar if g.select_one(".portico__group-title")])
    for group in soup.select("ul.portico__entries[aria-labelledby]"):
        assert soup.find(id=group["aria-labelledby"]), group["aria-labelledby"]
    for link in soup.select("a.portico__link[aria-describedby]"):
        assert soup.find(id=link["aria-describedby"]), link["aria-describedby"]
    # every row: its glyph tile and its title; every plate is decorative
    for link in soup.select(".site-header a.portico__link"):
        assert link.select_one(".portico__glyph svg") and link.select_one(".portico__title").get_text(strip=True)
    assert all(p.get("aria-hidden") == "true" for p in soup.select(".portico__plate"))
    # the feature card of every panel: a photograph and a call
    assert len(soup.select(".site-header .portico__lunetta img")) == len(soup.select(".site-header .portico"))


def test_the_businesses_page_carries_the_anchors_the_panel_leads_to(client, seeded, legal_published, phase3_open):
    soup = BeautifulSoup(client.get("/fr/entreprises/").content.decode(), "html.parser")
    anchors = [a["href"].rsplit("#", 1)[-1] for a in soup.select(".site-header a.portico__link[href*='#aree-']")]
    assert anchors == ["aree-assunzione", "aree-conformita", "aree-formazione"]
    for anchor in anchors:
        target = soup.find(id=anchor)
        assert target is not None and not target.get_text(strip=True)
        assert soup.select_one(f"[data-filtro-anchor='{anchor}']")


@pytest.mark.parametrize("gate", ["before_phase3", "phase3_open"])
def test_the_feature_card_is_the_one_way_to_the_questionnaire(request, client, seeded, legal_published, gate):
    """The lead's review: a destination has ONE link in a panel. The individuals' card (the bar) and strip (the sheet)
    lead to the questionnaire; no row repeats them; on the questionnaire's page the card carries the page's mark."""
    request.getfixturevalue(gate)
    start = _url("orientation:start", "it")
    soup = BeautifulSoup(client.get("/it/").content.decode(), "html.parser")
    bar = soup.select_one(".site-header [data-portico-panel]")
    assert [a["href"] for a in bar.select("a[href]") if a["href"] == start] == [start]
    card = bar.select_one("a.portico__feature")
    assert card["href"] == start and not card.get("aria-current")
    sheet = soup.select_one("#nav-sheet details.nav-sheet__door")
    assert [a["class"] for a in sheet.select("a[href]") if a["href"] == start] == [["nav-sheet__feature"]]
    there = BeautifulSoup(client.get(start).content.decode(), "html.parser")
    assert there.select_one(".site-header a.portico__feature")["aria-current"] == "page"
    assert there.select_one("#nav-sheet a.nav-sheet__feature")["aria-current"] == "page"


def test_a_row_lists_its_areas_in_a_sentences_punctuation(seeded, legal_published, phase3_open):
    """The lead's review: a line that lists short names uses commas — the Arabic comma on an Arabic page — as the
    families' lines of the individuals' panel are written, never middle dots between labels."""
    for lang, comma in (("it", ", "), ("fr", ", "), ("en", ", "), ("ar", "، ")):
        lines = [e.description for e in _menu(lang)["company"].groups[0].entries]
        assert lines and all(comma in line and " · " not in line for line in lines), (lang, lines)
    rows = [e for item in _menu("it").values() for g in item.groups for e in g.entries]
    assert not any(" · " in e.description for e in rows)


def test_on_the_phone_a_door_has_one_way_to_its_space_and_its_strip_is_framed(
    client, seeded, legal_published, phase3_open
):
    """The lead's review: in the sheet the text link «Voir l'espace» stood right above a feature strip of the same name
    and address — the strip is the way; the text link stays where the strip leads elsewhere (the individuals' door: the
    questionnaire) and where a door has no strip. The strip shows a third of the frame's height: the part where its
    subject stands (`cms_nav._STRIP_FOCUS`), not the bar's framing."""
    soup = BeautifulSoup(client.get("/it/").content.decode(), "html.parser")
    doors = soup.select("#nav-sheet details.nav-sheet__door")
    assert len(doors) >= 3
    seen = {}
    for door in doors:
        strip, space = door.select_one("a.nav-sheet__feature"), door.select_one("a.portico__space")
        assert strip is not None or space is not None, "a door always leads to its space"
        if strip is not None and space is not None:
            assert strip["href"] != space["href"], "never two links of one address, one above the other"
        if strip is not None:
            seen[strip["href"]] = strip.select_one("img.nav-sheet__photo")["class"]
            assert "portico__photo--alto" not in seen[strip["href"]], "the bar's framing is the bar's"
    assert seen[_url("orientation:start", "it")] == ["nav-sheet__photo", "nav-sheet__photo--alto"]
    assert seen[_url("ecosystem:companies", "it")] == ["nav-sheet__photo", "nav-sheet__photo--alto"]
    assert seen[_url("pages:project", "it")] == ["nav-sheet__photo"]
    sheet_css = (ROOT / "static" / "css" / "v5" / "chrome.css").read_text(encoding="utf-8")
    assert ".nav-sheet__photo--alto { object-position: 50% 12%; }" in sheet_css

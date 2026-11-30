"""
ILE-7.7 — «la chiarezza» rethought: what the platform does, and what it does not (the owner's directive of 30 Nov 2026,
§4: «La sezione attuale non soddisfa le mie aspettative estetiche … completamente ripensata dal punto di vista della
presentazione, preservando i contenuti e i limiti giuridici … due superfici complementari ma visivamente differenziate;
iconografia Lucide moderna … Non voglio semplicemente due rettangoli con testo e icone … Evita anche un uso eccessivo
del rosso per rappresentare ciò che la piattaforma non fa: si tratta di trasparenza istituzionale, non di messaggi di
errore … I limiti legali devono rimanere immediatamente leggibili e non essere nascosti dietro animazioni, hover o
interazioni obbligatorie»).

Held here (server and static; the hand is in tests/frontend/test_trust_surfaces_browser_ile77.py):

  * the words are untouched: the two prescribed Phase 1 fragments and the three neutral statements of the Disclaimer's
    meaning, each whole, in the page's language, drawn at rest — nothing folded, hidden or left to a script;
  * two surfaces, a glyph by MEANING on each statement (never a check, never a cross), the same in both states of
    gate G3; a surface alone when the hero has said the sheet's statement;
  * no red in the section's rules, no medallion (a round plate), no gold; tokens and logical properties only;
  * the module moves a plate and writes two custom properties — it fetches nothing, stores nothing, writes no markup.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings

from cms import forbidden
from pages import content

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
SHEET = ROOT / "static" / "css" / "v5" / "_home-b.css"
MODULE = ROOT / "static" / "js" / "src" / "home" / "chiaro.js"
#: the Italian of the three limits, as the catalogue has always said them (character for character)
LIMITS_IT = [
    "Non rilascia alcun visto, permesso o autorizzazione: tali decisioni spettano alle autorità competenti.",
    "Non promette né garantisce alcun esito amministrativo.",
    "Le sue prevalutazioni hanno carattere informativo e non costituiscono una consulenza giuridica individuale.",
]


def _section(client, lang: str) -> BeautifulSoup:
    response = client.get(f"/{lang}/")
    assert response.status_code == 200
    return BeautifulSoup(response.content, "html.parser").select_one("section.home-trust")


def _glyphs(surface) -> list[str]:
    return [use["href"].split("#")[1].removeprefix("icon-") for use in surface.select(".chiaro__glifo use")]


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_two_surfaces_each_statement_whole_with_the_glyph_of_its_meaning(client, seeded, phase3_open, lang):
    section = _section(client, lang)
    split = section.select_one("div.chiaro[data-chiaro]")
    surfaces = split.select("article.chiaro__faccia[data-chiaro-faccia]")
    assert [s["class"][1] for s in surfaces] == ["chiaro__faccia--fa", "chiaro__faccia--non"]
    assert not split.has_attr("data-solo")
    does, does_not = surfaces
    assert _glyphs(does) == list(content.TRUST_DOES_GLYPHS) == ["compass", "briefcase-business"]
    assert _glyphs(does_not) == list(content.TRUST_DOES_NOT_GLYPHS) == ["landmark", "stamp", "info"]
    for surface in surfaces:
        assert len(surface.select("h3.chiaro__titolo")) == 1 and surface.select_one("h3").get_text(strip=True)
        rows = surface.select("ul.chiaro__elenco > li.chiaro__voce[data-chiaro-voce]")
        assert len(rows) == len(_glyphs(surface))
        for row in rows:
            words = row.select_one(".chiaro__testo").get_text(" ", strip=True)
            assert len(words) > 20, "a statement is said whole"
            assert row.select_one(".chiaro__glifo")["aria-hidden"] == "true"
        # each surface has its light and its plate, both decoration
        assert surface.select_one("span.chiaro__luce[aria-hidden=true]") is not None
        assert surface.select_one("span.chiaro__lastra[aria-hidden=true][data-chiaro-lastra]") is not None
    # nothing is folded, hidden or left to a script; neither a check nor a cross
    assert not section.select("[hidden], details, summary, [aria-expanded], template, button")
    names = {use["href"].split("#")[1] for use in section.select("use")}
    assert not names & {"icon-check", "icon-close", "icon-circle-check", "icon-circle-alert", "icon-warning"}, names
    assert forbidden.scan(" ".join(section.get_text(" ").split())) == []


def test_the_limits_are_said_in_italian_character_for_character_in_both_gate_states(client, seeded, phase3_open):
    section = _section(client, "it")
    said = [row.get_text(" ", strip=True) for row in section.select(".chiaro__faccia--non .chiaro__testo")]
    assert [" ".join(s.replace(" ", " ").split()) for s in said] == LIMITS_IT
    assert section.select_one(".chiaro__faccia--fa h3").get_text(strip=True) == "Che cosa fa"
    assert section.select_one(".chiaro__faccia--non h3").get_text(strip=True) == "Che cosa non fa"


def test_gate_closed_the_same_surfaces_and_the_limits_unchanged(client, seeded):
    section = _section(client, "it")
    split = section.select_one("div.chiaro")
    assert split["data-trust"] == "interim"
    limits = split.select(".chiaro__faccia--non .chiaro__testo")
    assert [" ".join(s.get_text(" ", strip=True).replace(" ", " ").split()) for s in limits] == LIMITS_IT
    # the hero may have said one of the sheet's two statements (services._say_once): what is left keeps its own glyph
    does = split.select_one(".chiaro__faccia--fa")
    if does is None:
        assert split.has_attr("data-solo"), "the night alone takes the row"
    else:
        assert set(_glyphs(does)) <= set(content.TRUST_DOES_GLYPHS) and _glyphs(does)
        kept = [row.get_text(" ", strip=True) for row in does.select(".chiaro__testo")]
        assert all(kept)


def test_a_statement_keeps_its_glyph_when_another_is_dropped():
    from pages import services

    statements = services._clarity("it")["does"]
    assert [s.glyph for s in statements] == list(content.TRUST_DOES_GLYPHS)
    assert [s.glyph for s in statements[1:]] == ["briefcase-business"], "by the statement, never by its place"
    assert services.EMPTY.glyph == "", "the shared empty text is never given one"


def test_the_way_to_the_disclaimer_stands_in_the_surface_that_states_the_limits(client, seeded, legal_published):
    section = _section(client, "it")
    link = section.select_one(".chiaro__faccia--non p.chiaro__azione > a.chiaro__link")
    assert link is not None and link["href"].startswith("/it/") and link.get_text(strip=True)
    assert not section.select(".btn"), "a quiet link of the night, not a second button under the surfaces"


def _block() -> str:
    css = SHEET.read_text(encoding="utf-8")
    return css.split(".chiaro__enunciato {", 1)[1].split("«le domande»", 1)[0]


def test_the_section_s_rules_use_no_red_no_round_plate_no_gold_and_tokens_only():
    block = re.sub(r"/\*.*?\*/", "", _block(), flags=re.S)
    for word in ("granata", "rifiuto", "brand-red", "danger", "oro", "gold", "#", "rgb("):
        assert word not in block, word
    assert "border-radius: 50%" not in block and "--radius-full" not in block, "a tile, never a medallion"
    assert not re.search(r"(?<![\w-])(margin|padding|border|inset)-(left|right)\b", block), "logical properties"
    assert "text-transform" not in block and "!important" not in block
    # the two surfaces are two MATERIALS: paper raised, and the night
    assert "background: var(--surface-raised);" in block and "background: var(--surface-night);" in block
    # the statements are drawn at rest: no rule of the section hides one
    assert not re.search(r"\.chiaro__(voce|testo)[^{]*\{[^}]*(display: none|visibility: hidden|opacity: 0)", block)


def test_the_module_moves_a_plate_and_a_light_and_does_nothing_else():
    code = re.sub(r"/\*.*?\*/", "", MODULE.read_text(encoding="utf-8"), flags=re.S)
    for word in (
        "fetch(",
        "XMLHttpRequest",
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "innerHTML",
        "insertAdjacentHTML",
    ):
        assert word not in code, word
    assert "reducedMotion()" in code and '"(hover: hover) and (pointer: fine)"' in code
    assert ".animate(" not in code and "requestAnimationFrame" not in code, "moves go through the engine and the gate"
    written = set(re.findall(r'setProperty\("([^"]+)"', code))
    assert written == {"--chiaro-x", "--chiaro-y", "block-size", "transform", "opacity"}, written

"""
ILE-7.5 — the family's sheet in brief on the pre-evaluation (the owner's directive of 29 Nov 2026, 21:28,
«Orientamento personalizzato»: «risultati comprensibili; possibili percorsi; requisiti; documenti; procedure; autorità
competenti … Recupera il Rule Engine e i servizi esistenti. Non inventare risultati giuridici o requisiti. Non aprire
gate non autorizzati.»).

Each group of the result's checklist is followed by what the pathway's OWN public sheet holds for it
(``pathways.services.detail_context``): the stages in their order under «Étapes», the competent authorities and actors
under «Acteurs et autorités compétents», the documents under «Documentation» —

  * the same records under the same rule as the sheet: a step that awaits its legal review gives its heading only;
  * nothing is written here: a sheet without documents gives no list of documents;
  * the lists follow the pathways' own gate (G3): closed, nothing of them is drawn;
  * a situation to examine individually has no sheet, and no list.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from django.utils import translation

from cms import forbidden
from cms.models import PublicationStatus
from orientation import constants, services
from orientation.tests.conftest import walk
from pathways import services as pathway_services
from pathways.models import Pathway

pytestmark = pytest.mark.django_db

WORK = [("objective", "work"), ("work_profile", "salaried"), ("training_interest", "true")]
ITALIAN_OFFICES = {"Sportello Unico per l’Immigrazione", "Questura", "Prefettura"}


def _result(client, lang="fr", answers=WORK):
    response = client.post(f"/{lang}/orientation/")
    done = walk(client, response["Location"], answers)
    return BeautifulSoup(client.get(done["Location"]).content, "html.parser")


# ---- the service ----------------------------------------------------------------------------------------------------


def test_no_sheet_no_brief(seeded):
    assert services.pathway_brief("", "it") is None
    assert services.pathway_brief(constants.NEEDS_INDIVIDUAL_ANALYSIS, "it") is None
    assert services.pathway_brief("a_family_that_does_not_exist", "it") is None


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_brief_is_the_sheet_s_own_lists(seeded, lang):
    pathway = pathway_services.get_live_pathway("salaried_work")
    assert pathway is not None, "the seed's pathway is live"
    with translation.override(lang):
        sheet = pathway_services.detail_context(pathway, lang)
        brief = services.pathway_brief("salaried_work", lang)
    assert [step["heading"] for step in brief["steps"]] == [item.heading for item in sheet.steps]
    assert len(brief["steps"]) == 5 and all(set(step) == {"heading", "lang"} for step in brief["steps"]), (
        "a step that awaits its legal review gives its heading — never a body"
    )
    assert all(step["lang"] == "" for step in brief["steps"]), "the stages are in the page's language"
    assert [a["name"] for a in brief["authorities"]] == [a["name"] for a in sheet.authorities]
    assert brief["documents"] == [], "the sheet has no verified document: none is written here"
    for authority in brief["authorities"]:
        if authority["name"] in ITALIAN_OFFICES:
            assert authority["lang"] == ("" if lang == "it" else "it"), "an Italian office is said as Italian"
        else:
            assert authority["lang"] == "", "the generic designation is in the page's language"


def test_a_pathway_that_is_not_live_gives_nothing(seeded):
    assert services.pathway_brief("salaried_work", "it") is not None
    Pathway.objects.filter(key="salaried_work").update(status=PublicationStatus.DRAFT)
    assert pathway_services.get_live_pathway("salaried_work") is None
    assert services.pathway_brief("salaried_work", "it") is None


def test_attach_gives_each_group_its_own_list_and_creates_none(seeded):
    presentation = {
        "pathway_key": "salaried_work",
        "checklist_groups": [
            {"key": "steps", "label": "x", "items": []},
            {"key": "warnings", "label": "y", "items": []},
        ],
    }
    with translation.override("it"):
        services.attach_pathway_brief(presentation, "it")
    steps, warnings = presentation["checklist_groups"]
    assert len(steps["sheet"]) == 5 and warnings["sheet"] == []
    assert [group["key"] for group in presentation["checklist_groups"]] == ["steps", "warnings"], "no group is created"
    individual = {
        "pathway_key": constants.NEEDS_INDIVIDUAL_ANALYSIS,
        "checklist_groups": [{"key": "steps", "label": "x", "items": []}],
    }
    services.attach_pathway_brief(individual, "it")
    assert "sheet" not in individual["checklist_groups"][0]


# ---- the page -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_result_shows_the_sheet_s_lists_inside_their_groups(
    client, seeded, active_ruleset, phase3_open, legal_published, lang
):
    page = _result(client, lang)
    with translation.override(lang):
        sheet = pathway_services.detail_context(pathway_services.get_live_pathway("salaried_work"), lang)
    blocks = {block["data-brief"]: block for block in page.select("[data-brief]")}
    assert set(blocks) == {"steps", "authorities"}, "no list of documents: the sheet has none"
    # each list stands inside the group it answers, after the group's own advice
    for key, block in blocks.items():
        group = block.find_parent(class_="wizard-result__group")
        assert group is not None and f"wizard-result__group--{key}" in group["class"]
        assert group.select_one("ul.wizard-result__list").find_next(attrs={"data-brief": True}) is block
        assert block.select_one(".wizard-result__scheda-da").get_text(strip=True)
        assert forbidden.scan(" ".join(block.get_text(" ").split())) == []
    stages = blocks["steps"].select("ol.wizard-result__tappe > li")
    assert [li.get_text(strip=True) for li in stages] == [item.heading for item in sheet.steps]
    assert all(li.get("lang") is None for li in stages)
    names = blocks["authorities"].select("ul.wizard-result__attori > li")
    assert [li.get_text(strip=True) for li in names] == [a["name"] for a in sheet.authorities]
    for li in names:
        expected = "it" if li.get_text(strip=True) in ITALIAN_OFFICES and lang != "it" else None
        assert li.select_one("span").get("lang") == expected
    note = blocks["authorities"].select_one(".wizard-result__scheda-nota")
    assert note is not None and "Italy Legal Entry" in note.get_text()
    assert blocks["steps"].select_one(".wizard-result__scheda-nota") is None, "the stages carry no note of their own"
    if lang == "it":
        caption = blocks["steps"].select_one(".wizard-result__scheda-da").get_text(strip=True)
        assert caption == "Nella pagina del percorso"


def test_with_the_pathways_gate_closed_the_lists_are_not_drawn(client, seeded, active_ruleset):
    assert services.pathway_brief("salaried_work", "fr") is not None, "the sheet has them"
    page = _result(client)
    assert page.select("[data-brief]") == [], "gate G3 closed: the lists follow the pathways' gate"
    assert page.select_one(".wizard-result__checklist") is not None, "the checklist itself stays"


def test_a_situation_to_examine_individually_has_no_list(client, seeded, active_ruleset, phase3_open, legal_published):
    response = client.post("/fr/orientation/")
    done = walk(client, response["Location"], [("objective", "family"), ("family_member_status", "unsure")])
    page = BeautifulSoup(client.get(done["Location"]).content, "html.parser")
    assert page.select_one(".wizard-result__checklist") is not None
    assert page.select("[data-brief]") == []

"""
ILE-7.11 — the questionnaire's result leads to the Area privati (the owner's directive of 30 Nov 2026, 13:41 §12:
«orientamento intelligente … percorsi personalizzati … Recupera ciò che è già implementato»).

While the pathways' sheets are closed (gate G3, production's state) the result's explanation says «consult the
pathway's page in the Area privati» and its checklist repeats it — and no link led there. The result now carries ONE
link to /parcours/, at the family of the subject its pathway answers for (the anchor the page already has: the filter
selects that family on arrival), named by that subject; the page alone for the three pathways that have no subject.
The mapping is the one `pathways.categories` already declares (`Category.pathway`), read the other way: nothing new is
stated about any pathway. With the gate open the page is unchanged: its own links to the sheet and the presentation.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from django.utils import translation

from orientation.tests.conftest import walk
from pathways import categories

pytestmark = pytest.mark.django_db

#: answers -> (the outcome's pathway, the subject of the Area privati it answers for or "", that subject's family)
ROUTES = [
    (
        [("objective", "work"), ("work_profile", "salaried"), ("training_interest", "true")],
        "salaried_work",
        "salaried_work_flows",
        "work",
    ),
    (
        [("objective", "work"), ("work_profile", "highly_qualified"), ("training_interest", "false")],
        "skilled_work_eu_blue_card",
        "eu_blue_card",
        "work",
    ),
    ([("objective", "self_employment")], "self_employment_entrepreneurship", "self_employment", "work"),
    (
        [("objective", "study"), ("study_type", "university")],
        "study_and_training_in_italy",
        "study_and_training",
        "study_family",
    ),
    (
        [("objective", "family"), ("family_member_status", "yes")],
        "family_reunification",
        "family_reunion",
        "study_family",
    ),
    ([("objective", "study"), ("study_type", "training_before_departure")], "training_in_origin_country", "", ""),
    ([("objective", "research")], "scientific_research", "", ""),
    ([("objective", "other")], "other_regular_routes", "", ""),
]


def _result(client, lang, answers):
    response = client.post(f"/{lang}/orientation/")
    done = walk(client, response["Location"], answers)
    response = client.get(done["Location"])
    assert response.status_code == 200
    return BeautifulSoup(response.content, "html.parser")


def _area_links(page, lang):
    return [a for a in page.select("main a[href]") if a["href"].split("#")[0] == f"/{lang}/parcours/"]


def test_the_subjects_already_say_which_pathway_they_answer_for():
    """The mapping is the categories' own: each linked pathway has exactly one subject, and its family is one of the
    three the page draws an anchor for."""
    linked = [c for c in categories.CATEGORIES if c.pathway]
    assert len({c.pathway for c in linked}) == len(linked) == 5
    families = {f.key for f in categories.FAMILIES}
    for _answers, pathway, subject, family in ROUTES:
        found = categories.for_pathway(pathway)
        assert (found.key if found else "") == subject, pathway
        if found:
            assert found.family == family and family in families
    assert categories.for_pathway("") is None and categories.for_pathway("needs_individual_analysis") is None


@pytest.mark.parametrize(("answers", "pathway", "subject", "family"), ROUTES, ids=[r[1] for r in ROUTES])
def test_with_the_sheets_closed_the_result_leads_to_its_subject_in_the_area(
    client, seeded, active_ruleset, before_phase3, answers, pathway, subject, family
):
    page = _result(client, "it", answers)
    links = _area_links(page, "it")
    assert len(links) == 1, "one way to the Area privati, no more"
    link = links[0]
    assert link.find_parent(class_="wizard-result__go") is not None and "btn" in link["class"]
    words = " ".join(link.get_text().split())
    if subject:
        assert link["href"] == f"/it/parcours/#privati-{family}"
        with translation.override("it"):
            label = str(categories.for_pathway(pathway).label)
        assert words == f"Vedi «{label}» nell’Area privati", words
    else:
        assert link["href"] == "/it/parcours/" and words == "Vedi l’Area privati", words
    # the link stands in the explanation's chapter, after the explanation's own words
    chapter = link.find_parent("section")
    assert chapter.select_one(".wizard-result__explanation") is not None
    assert chapter["aria-labelledby"] == "explanation-title"


def test_the_anchor_the_result_names_exists_on_the_area_and_selects_its_family(client, seeded, before_phase3):
    page = BeautifulSoup(client.get("/it/parcours/").content, "html.parser")
    for family in {r[3] for r in ROUTES if r[3]}:
        assert page.find(id=f"privati-{family}") is not None, family
        assert page.select_one(f'[data-filtro-anchor="privati-{family}"]') is not None, "the filter reads this anchor"


@pytest.mark.parametrize("lang", ["fr", "en", "ar"])
def test_the_link_is_said_in_the_pages_language(client, seeded, active_ruleset, before_phase3, lang):
    page = _result(client, lang, ROUTES[0][0])
    link = _area_links(page, lang)[0]
    with translation.override(lang):
        label = str(categories.for_pathway("salaried_work").label)
    words = " ".join(link.get_text().split())
    assert label in words and words != label
    assert link["href"] == f"/{lang}/parcours/#privati-work"
    assert "%(" not in words and "{{" not in words


def test_in_french_the_guillemets_keep_their_words(client, seeded, active_ruleset, before_phase3):
    """The project's French spacing (pages_typo, W2-D): a team-authored string never lets a line end on an opening
    guillemet nor start with a closing one — the spaces beside them are no-break spaces. The subject's name is
    escaped once, not twice."""
    page = _result(client, "fr", ROUTES[0][0])
    link = _area_links(page, "fr")[0]
    with translation.override("fr"):
        label = str(categories.for_pathway("salaried_work").label)
    assert link.get_text().strip() == f"Voir «\u00a0{label}\u00a0» dans l’Espace Personnes"
    assert "&amp;" not in str(link) and "&#" not in str(link)


def test_with_the_sheets_open_the_page_keeps_its_own_links(
    client, seeded, active_ruleset, legal_published, phase3_open
):
    """Gate G3 open: the result links to the pathway's sheet and to the presentation, as before — the closed gate's
    link is not drawn a second time beside them."""
    page = _result(client, "it", ROUTES[0][0])
    assert not [a for a in page.select("main a[href]") if "#privati-" in a["href"]]
    assert not [
        a for a in page.select(".wizard-result__go a") if "Area privati" in a.get_text() and "«" in a.get_text()
    ]

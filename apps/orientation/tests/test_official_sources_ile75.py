"""
ILE-7.5 — the pre-evaluation's «Sources officielles» (the owner's directive of 29 Nov 2026, 21:28, «Orientamento
personalizzato»: «risultati comprensibili … fonti ufficiali, quando disponibili e validate. Non inventare risultati
giuridici o requisiti. Non aprire gate non autorizzati.»).

The result page shows the sources the rules IN FORCE for the family stand on — the Rule Engine's own records
(``rules.LegalRule`` / ``rules.LegalSource``), brought in force through its declared chain, four eyes included:

  * a source appears only when a person has opened and dated it (``is_verified``) AND a rule that stands on it is in
    force for that pathway family; while no rule is in force (production today) the page says nothing;
  * what is shown: the title, the precise reference, the issuer, an https address and its host, the day of the
    consultation — never the name of who consulted it;
  * the section follows the pathways' own gate (G3): closed, nothing of it is drawn.
"""

from __future__ import annotations

import datetime as dt

import pytest
from bs4 import BeautifulSoup
from django.utils import translation

from cms import forbidden
from orientation import constants, services
from orientation.tests.conftest import walk
from rules import services as rules_services
from rules.models import LegalRule, LegalSource, ReviewStatus, RuleEffect

pytestmark = pytest.mark.django_db

WORK = [("objective", "work"), ("work_profile", "salaried"), ("training_interest", "true")]
CONSULTANT = "Referente Giuridico Di Prova"


@pytest.fixture
def author(django_user_model):
    return django_user_model.objects.create_user(email="rule.author@example.test", password="x")


@pytest.fixture
def reviewer(django_user_model):
    return django_user_model.objects.create_user(email="rule.reviewer@example.test", password="x")


def _source(
    key,
    title_fr,
    *,
    title_it="",
    url="https://www.normattiva.it/test",
    consulted=True,
    reference="D.Lgs. 286/1998, art. 22",
):
    return LegalSource.objects.create(
        key=key,
        title_fr=title_fr,
        title_it=title_it,
        reference=reference,
        authority="Repubblica Italiana",
        url=url,
        consulted_on=dt.date(2026, 9, 21) if consulted else None,
        consulted_by=CONSULTANT if consulted else "",
    )


def _rule(author, sources, *, rule_id="R-ILE75-001", pathway="salaried_work"):
    rule = LegalRule.objects.create(
        rule_id=rule_id,
        version=1,
        pathway=pathway,
        condition={},
        effect=RuleEffect.MISSING_REQUIREMENT,
        message_key="rules.ile75",
        message_fr="Un document est exigé.",
        requirement_fr="Passeport en cours de validité.",
        responsible_actor="person",
        valid_from=dt.date(2026, 1, 1),
        created_by=author,
    )
    rule.sources.add(*sources)
    return rule


def _in_force(rule, author, reviewer):
    """The Rule Engine's own chain — no shortcut: source verified, legal review, approved by another person, active."""
    rules_services.transition(rule, ReviewStatus.SOURCE_VERIFIED, actor=author)
    rules_services.transition(rule, ReviewStatus.LEGAL_REVIEW, actor=author)
    rules_services.transition(rule, ReviewStatus.APPROVED, actor=reviewer)
    rules_services.transition(rule, ReviewStatus.ACTIVE, actor=reviewer)
    rule.refresh_from_db()
    assert rule.review_status == ReviewStatus.ACTIVE
    return rule


def _result(client, lang="fr"):
    response = client.post(f"/{lang}/orientation/")
    url = response["Location"]
    done = walk(client, url, WORK)
    return BeautifulSoup(client.get(done["Location"]).content, "html.parser")


# ---- the service ----------------------------------------------------------------------------------------------------


def test_no_rule_in_force_no_source():
    assert services.official_sources("salaried_work", "it") == []
    assert services.official_sources("", "it") == []
    assert services.official_sources(constants.NEEDS_INDIVIDUAL_ANALYSIS, "it") == []


def test_a_rule_that_is_not_in_force_gives_nothing(author, reviewer):
    source = _source("s-draft", "Travail salarié")
    rule = _rule(author, [source])
    assert services.official_sources("salaried_work", "fr") == [], "a draft"
    rules_services.transition(rule, ReviewStatus.SOURCE_VERIFIED, actor=author)
    rules_services.transition(rule, ReviewStatus.LEGAL_REVIEW, actor=author)
    rules_services.transition(rule, ReviewStatus.APPROVED, actor=reviewer)
    assert services.official_sources("salaried_work", "fr") == [], "approved is not yet in force"


def test_the_verified_sources_of_the_rules_in_force_each_once_by_title(author, reviewer):
    one = _source("s-one", "Travail salarié", title_it="Lavoro subordinato")
    two = _source(
        "s-two", "Accord d’intégration", url="https://www.gazzettaufficiale.it/x", reference="D.P.R. 179/2011"
    )
    _in_force(_rule(author, [one, two]), author, reviewer)
    _in_force(_rule(author, [one], rule_id="R-ILE75-002"), author, reviewer)  # the same source under a second rule
    _in_force(
        _rule(author, [_source("s-other", "Études")], rule_id="R-ILE75-003", pathway="study_and_training_in_italy"),
        author,
        reviewer,
    )
    with translation.override("it"):
        rows = services.official_sources("salaried_work", "it")
    assert [row["title"] for row in rows] == ["Accord d’intégration", "Lavoro subordinato"], "each once, by title"
    french, italian = rows
    assert french["title_lang"] == "fr" and italian["title_lang"] == "", "an Italian title is the Italian page's own"
    assert italian == {
        "title": "Lavoro subordinato",
        "title_lang": "",
        "reference": "D.Lgs. 286/1998, art. 22",
        "authority": "Repubblica Italiana",
        "url": "https://www.normattiva.it/test",
        "host": "normattiva.it",
        "consulted_on": dt.date(2026, 9, 21),
    }
    assert not any(CONSULTANT in str(value) for row in rows for value in row.values()), "never who consulted it"
    with translation.override("fr"):
        rows_fr = services.official_sources("salaried_work", "fr")
    assert {row["title"]: row["title_lang"] for row in rows_fr} == {
        "Accord d’intégration": "",
        "Lavoro subordinato": "it",
    }
    assert services.official_sources("family_reunification", "it") == [], "another family: nothing"


def test_only_a_secure_public_address_is_linked(author, reviewer):
    insecure = _source("s-http", "Texte à l’adresse non sûre", url="http://insecure.invalid/x")
    _in_force(_rule(author, [insecure]), author, reviewer)
    (row,) = services.official_sources("salaried_work", "fr")
    assert row["url"] == "" and row["host"] == "" and row["authority"] == "Repubblica Italiana"


# ---- the page -------------------------------------------------------------------------------------------------------


def test_the_result_says_nothing_while_no_rule_is_in_force(
    client, seeded, active_ruleset, phase3_open, legal_published
):
    page = _result(client)
    assert page.select_one(".wizard-result__sources") is None and page.find(id="sources-title") is None


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_result_shows_the_sources_of_the_rules_in_force(
    client, seeded, active_ruleset, phase3_open, legal_published, author, reviewer, lang
):
    source = _source("s-page", "Travail salarié", title_it="Lavoro subordinato")
    later = _source("s-later", "Texte dont la consultation a été retirée")
    _in_force(_rule(author, [source, later]), author, reviewer)
    # the engine lets no rule leave «source verified» on a source nobody opened; a source edited AFTERWARDS (its date
    # removed) is the case the page guards against by itself
    LegalSource.objects.filter(pk=later.pk).update(consulted_on=None)
    page = _result(client, lang)
    section = page.select_one("section.wizard-result__sources")
    assert section is not None and section["aria-labelledby"] == "sources-title"
    rows = section.select("li.wizard-result__source")
    assert len(rows) == 1, "the source nobody has opened and dated is not shown"
    title = rows[0].select_one(".wizard-result__source-title")
    assert title.get_text(strip=True) == "Lavoro subordinato"
    assert title.get("lang") == (None if lang == "it" else "it"), "an Italian text is said as Italian"
    link = title.select_one("a")
    assert link["href"] == "https://www.normattiva.it/test" and "noopener" in link["rel"]
    facts = rows[0].select_one(".wizard-result__source-facts")
    assert "D.Lgs. 286/1998, art. 22" in facts.get_text(" ") and "normattiva.it" in facts.get_text(" ")
    assert facts.select_one("time")["datetime"] == "2026-09-21"
    text = " ".join(page.get_text(" ").split())
    assert CONSULTANT not in text, "the consultant's name is never on the page"
    assert forbidden.scan(" ".join(section.get_text(" ").split())) == []
    if lang == "it":
        assert section.select_one("h2").get_text(strip=True) == "Fonti ufficiali"


def test_with_the_pathways_gate_closed_the_sources_are_not_drawn(client, seeded, active_ruleset, author, reviewer):
    _in_force(_rule(author, [_source("s-gate", "Travail salarié")]), author, reviewer)
    assert services.official_sources("salaried_work", "fr"), "the engine has them"
    page = _result(client)
    assert page.select_one(".wizard-result__sources") is None, "gate G3 closed: the section follows the pathways' gate"

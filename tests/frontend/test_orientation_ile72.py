"""
ILE-7.2, lane «orienta» — the orientation questionnaire as an onboarding (the owner's mandate of 29 Nov 2026, §14).

Server: the step's segmented stepper (the words and the progressbar contract kept), «Vos réponses» (the session's own
answers, read-only, inside the fragment), the start's numbers read from the active ruleset, the result's order and its
closed summary, the owner's block character for character, no forbidden formulation, the fragment alone for an
`HX-Request`, `HX-Redirect` at the end. Static: the module makes the one request it is allowed (the form's own post),
stores nothing, writes no markup; the sheet uses tokens and logical properties.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings

from cms import forbidden

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
SRC = ROOT / "static" / "js" / "src" / "orienta.js"
SHEET = ROOT / "apps" / "orientation" / "static" / "orientation" / "wizard.css"
OWNER_TITLE = "Ogni persona, un percorso diverso."
OWNER_TEXT = (
    "Italy Legal Entry sta sviluppando strumenti digitali di orientamento personalizzato, destinati ad aiutare gli "
    "utenti a comprendere i possibili percorsi di ingresso e soggiorno in Italia in funzione della propria situazione."
)


@pytest.fixture
def ruleset(db):
    from orientation.seeds import seed_ruleset_v1

    seed_ruleset_v1()


def _start(client, lang="fr"):
    response = client.post(f"/{lang}/orientation/")
    assert response.status_code == 302
    return response["Location"]


def _step(client, url):
    return BeautifulSoup(client.get(url).content, "html.parser").find(id="orientation-step")


def _walk(client, url, hx=False, limit=10):
    """Answer the first choice of each question; returns (the last step soup or None, the last response)."""
    extra = {"HTTP_HX_REQUEST": "true"} if hx else {}
    response = None
    for _ in range(limit):
        step = _step(client, url)
        if step is None:
            return None, response
        first = step.select_one("input[name=answer]")["value"]
        response = client.post(
            url, {"question_key": step["data-question"], "action": "answer", "answer": first}, **extra
        )
        if hx and response.get("HX-Redirect"):
            return None, response
        if not hx and response["Location"].endswith("resultat/"):
            return None, response
    raise AssertionError("the questionnaire did not end")


# ---- the step ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_step_is_a_segmented_stepper_in_words_and_keeps_its_contract(client, seeded, ruleset, lang):
    step = _step(client, _start(client, lang))
    bar = step.select_one('.wizard__progress-bar[role="progressbar"]')
    assert bar["aria-labelledby"] == "wizard-progress-label" and bar["aria-valuetext"]
    segments = bar.select(".wizard__segment")
    label = step.find(id="wizard-progress-label").get_text(strip=True)
    maximum = int(re.findall(r"\d+", label)[-1])
    assert len(segments) == maximum >= 1, (label, len(segments))
    assert [s["data-state"] for s in segments][0] == "current"
    assert all(s["data-state"] == "todo" for s in segments[1:])
    assert bar.select_one(".wizard__progress-fill"), "a filled segment stays named as before"
    assert "%" not in str(step) and not step.find("progress")
    # «Continuer» first in the DOM, the legend focusable, the form marked for the script, no HTMX attribute left
    form = step.find("form")
    assert form.has_attr("data-wizard-form") and not any(a.startswith("hx-") for a in form.attrs)
    assert form.find_all("button", type="submit")[0]["value"] == "answer"
    assert step.select_one("legend #wizard-question")["tabindex"] == "-1"
    assert not step.select(".wizard__answers"), "nothing answered yet: no summary"


def test_the_stepper_fills_as_the_answers_come_and_the_summary_lists_them(client, seeded, ruleset):
    url = _start(client)
    first = _step(client, url)
    question_text = first.select_one("#wizard-question").get_text(strip=True)
    choice = first.select_one(".wizard__choice label").get_text(strip=True)
    client.post(
        url,
        {
            "question_key": first["data-question"],
            "action": "answer",
            "answer": first.select_one("input[name=answer]")["value"],
        },
    )
    second = _step(client, url)
    states = [s["data-state"] for s in second.select(".wizard__segment")]
    assert states[0] == "done" and states[1] == "current"
    summary = second.select_one("details.wizard__answers")
    assert summary and not summary.has_attr("open"), "closed in the markup: the script opens it from 64 rem"
    assert summary.select_one(".wizard__answers-count").get_text(strip=True) == "1"
    rows = summary.select(".wizard__answers-item")
    assert len(rows) == 1
    assert rows[0].select_one(".wizard__answers-q").get_text(strip=True) == question_text
    assert rows[0].select_one(".wizard__answers-a").get_text(strip=True) == choice
    # RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: «riepilogo modificabile»). Was: no link, button
    # or input in the summary — «Précédent» was the only way back. Now: each answer has ONE button, «Modifier», in the
    # step's own form (its CSRF token the only input), and still no link and no field
    # (apps/orientation/tests/test_edit_answers_ile73.py holds what the button does).
    assert not summary.select("a, select, textarea, input:not([type=hidden])")
    assert [b["name"] for b in summary.select("button")] == ["edit"] and len(summary.select("input")) == 1
    # going back removes it again
    client.post(url, {"action": "back"})
    assert not _step(client, url).select(".wizard__answers")


def test_a_boolean_answer_is_listed_by_its_label(ruleset, db):
    from orientation import services
    from orientation.models import OrientationSession, Ruleset

    rs = Ruleset.objects.get(status="active")
    spec = services.spec_for(rs)
    questions = {q.key: q for q in spec.questions}
    boolean = next(q for q in spec.questions if q.type == "boolean")
    session = OrientationSession.objects.create(ruleset=rs)
    session.state = {"answers": {boolean.key: True}, "history": [boolean.key]}
    session.save()
    rows = services.answers_summary(session, spec)
    assert rows[0]["answers"] == ["Oui"] and rows[0]["question"] and boolean.key in questions


def test_an_htmx_request_gets_the_fragment_alone_and_the_end_gets_hx_redirect(client, seeded, ruleset):
    url = _start(client)
    fragment = client.post(url, {"action": "answer"}, HTTP_HX_REQUEST="true")  # nothing chosen: refused in place
    assert fragment.status_code == 200
    html = fragment.content.decode()
    assert "<html" not in html and 'id="orientation-step"' in html and 'role="alert"' in html
    _, response = _walk(client, url, hx=True)
    assert response.status_code == 200 and response["HX-Redirect"].endswith("/resultat/")


# ---- the start -----------------------------------------------------------------------------------------------------


def test_the_start_says_the_real_maximum_and_keeps_the_owner_s_block(client, seeded, ruleset):
    from orientation import services

    maximum = services.spec_for(services.active_ruleset()).max_depth
    soup = BeautifulSoup(client.get("/it/orientation/").content, "html.parser")
    card = soup.select_one("[data-action=orientation-start]")
    assert card.select_one(".wizard-intro__count").get_text(strip=True) == f"Domande al massimo: {maximum}"
    assert len(card.select(".wizard-intro__segments .wizard__segment")) == maximum
    assert card.select_one(".wizard-intro__segments")["aria-hidden"] == "true"
    assert "senza alcun dato personale" in card.get_text()
    assert len(card.select("button.btn--primary")) == 1
    assert card.select_one(".wizard-intro__resume-link a")
    block = soup.select_one('[data-chapter="personalised"]')
    assert OWNER_TITLE in block.get_text() and OWNER_TEXT in " ".join(block.get_text().split())
    assert soup.select_one("ol.wizard-intro__steps")


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_start_without_a_ruleset_says_so_and_shows_no_number(client, seeded, lang):
    from orientation.models import Ruleset, RulesetStatus

    Ruleset.objects.filter(status=RulesetStatus.ACTIVE).update(status=RulesetStatus.RETIRED)
    soup = BeautifulSoup(client.get(f"/{lang}/orientation/").content, "html.parser")
    assert not soup.select(".wizard-intro__count, .wizard-intro__segments")
    assert soup.select_one(".wizard-intro__unavailable")


# ---- the result ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("phase3", [False, True])
def test_the_result_keeps_its_elements_and_closes_the_summary(client, seeded, ruleset, phase3, set_flag, monkeypatch):
    if phase3:
        import datetime as dt

        from core import clock, flags

        fixed = dt.datetime(2026, 10, 3, 10, 0, tzinfo=dt.UTC)
        monkeypatch.setattr(clock, "now", lambda: fixed)
        set_flag("phase3_public", True, enabled_from=dt.datetime(2026, 10, 2, tzinfo=dt.UTC))
        flags.invalidate()
    url = _start(client, "it")
    _walk(client, url)
    response = client.get(url + "resultat/")
    assert response.status_code == 200
    soup = BeautifulSoup(response.content, "html.parser")
    main = soup.select_one("main")
    assert main.select_one("article.wizard-result") and main.select_one("h1")
    assert main.select_one(".wizard-result__explanation") and main.select_one(".js-print")
    assert main.select_one("#resume-token") and main.select_one(".wizard-result__meta")
    summary = main.select_one("details.wizard__answers--result")
    assert summary and not summary.has_attr("open") and summary.select(".wizard__answers-item")
    text = " ".join(main.get_text(" ").split())
    assert forbidden.scan(text) == []
    # the explanation is never above the pathway family when there is one
    family = main.select_one(".wizard-result__pathway")
    if family:
        assert family.find_next(class_="wizard-result__explanation")
        assert not family.find_previous(class_="wizard-result__explanation")


def test_every_rendered_orientation_text_is_clean(client, seeded, ruleset):
    for lang in ("fr", "it", "en", "ar"):
        url = _start(client, lang)
        for page in (f"/{lang}/orientation/", url):
            soup = BeautifulSoup(client.get(page).content, "html.parser")
            assert forbidden.scan(soup.select_one("main").get_text(" ")) == [], (lang, page)


# ---- static --------------------------------------------------------------------------------------------------------


def test_the_module_makes_only_the_forms_own_post_and_writes_no_markup():
    src = re.sub(r"(?m)^\s*//.*$", "", SRC.read_text(encoding="utf-8"))  # the code, not its comments
    assert src.count("fetch(") == 1 and 'method: "POST"' in src and 'credentials: "same-origin"' in src
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "XMLHttpRequest", "sendBeacon", "WebSocket"):
        assert banned not in src, banned
    for banned in ("localStorage", "sessionStorage", "document.cookie", "indexedDB", "pushState", "import("):
        assert banned not in src, banned
    # the motion gate only: no animate() / requestAnimationFrame of its own, the Motion library not imported
    assert ".animate(" not in src and "requestAnimationFrame" not in src and "moto/engine" not in src
    assert 'from "./motion.js"' in src and "replaceWith" in src and "DOMParser" in src
    assert "submitPlain(form, submitter)" in src and "HTMLFormElement.prototype.submit" in src, (
        "any failure falls back to the form's own submission"
    )


def test_the_templates_load_the_built_module_and_the_old_script_is_gone():
    assert not (ROOT / "apps" / "orientation" / "static" / "orientation" / "wizard.js").exists()
    for name in ("step.html", "result.html"):
        html = (ROOT / "templates" / "orientation" / name).read_text(encoding="utf-8")
        assert "js/dist/orienta.js" in html and "wizard.js" not in html
    assert (ROOT / "static" / "js" / "dist" / "orienta.js").exists()


def test_the_sheet_uses_tokens_and_logical_properties_in_its_new_part():
    css = SHEET.read_text(encoding="utf-8")
    new = css.split("ILE-7.2 — the questionnaire as an onboarding", 1)[1]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", new)
    assert not re.search(r"(?<![-\w])(margin|padding)-(left|right)|(?<![-\w])(left|right)\s*:", new)
    assert "text-transform" not in new and "font-family" not in new
    assert not re.search(r"font-size:\s*[\d.]+(px|rem)", new)
    assert not re.search(r"(?<![\w-])[1-9]\d*ms|(?<![\w-])[1-9]\d*s\b", new), "no literal duration"

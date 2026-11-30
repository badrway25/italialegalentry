"""
ILE-7.3 — «Vos réponses» becomes editable (the owner's directive of 29 Nov 2026, 21:28, «Orientamento personalizzato»:
«possibilità di tornare indietro; conservazione coerente delle risposte; riepilogo modificabile» — and its limits:
«Non inventare risultati giuridici o requisiti. Non aprire gate non autorizzati.»).

  * on a step, «Modifier» goes back to a question already answered: its answer and the ones given after it are dropped
    (they depend on it), the ones given before it are kept — ``services.rewind_to``, the step's own post;
  * on a result, the pre-evaluation that exists is NEVER rewritten: «Modifier» opens a new session at that question,
    the earlier answers given again through the engine — ``services.restart_from``, the restart address;
  * nothing new is stored, no new address, no new form field beyond the button; the rule engine and the rules decide
    every next question exactly as before.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.urls import reverse

from cms import forbidden
from orientation import services
from orientation.models import OrientationResult, OrientationSession, SessionStatus
from orientation.tests.conftest import walk

pytestmark = pytest.mark.django_db

WORK = [("objective", "work"), ("work_profile", "salaried")]


def _request():
    request = RequestFactory().get("/fr/orientation/")
    request.user = AnonymousUser()
    return request


def _run(request, session, answers):
    step = None
    for key, value in answers:
        step = services.submit_answer(request, session, key, value)
    return step


def _start(client, lang="fr"):
    response = client.post(f"/{lang}/orientation/")
    assert response.status_code == 302
    return response["Location"]


def _soup(response):
    return BeautifulSoup(response.content, "html.parser")


# ---- the service: back to an earlier question --------------------------------------------------------------------


def test_rewind_drops_the_answer_and_the_ones_after_it_and_keeps_the_ones_before(active_ruleset):
    request = _request()
    session = services.start_session(request)
    step = _run(request, session, WORK)
    assert step.question.key == "training_interest" and session.history == ["objective", "work_profile"]
    step = services.rewind_to(session, "work_profile")
    session.refresh_from_db()
    assert step.question.key == "work_profile" and step.step_number == 2 and step.can_go_back
    assert session.history == ["objective"] and session.answers == {"objective": "work"}
    assert session.current_question.key == "work_profile" and session.status == SessionStatus.IN_PROGRESS
    # the first question: everything is asked again
    _run(request, session, [("work_profile", "seasonal")])
    step = services.rewind_to(session, "objective")
    session.refresh_from_db()
    assert step.question.key == "objective" and not step.can_go_back
    assert session.history == [] and session.answers == {}


def test_rewind_is_what_previous_does_as_many_times(active_ruleset):
    request = _request()
    one = services.start_session(request)
    two = services.start_session(request)
    for session in (one, two):
        _run(request, session, WORK)
    services.rewind_to(one, "objective")
    services.go_back(two)
    services.go_back(two)
    one.refresh_from_db()
    two.refresh_from_db()
    assert one.state == two.state and one.current_question_id == two.current_question_id


@pytest.mark.parametrize("key", ["", "training_interest", "nope", "objective "])
def test_rewind_to_a_question_not_answered_changes_nothing(active_ruleset, key):
    request = _request()
    session = services.start_session(request)
    _run(request, session, WORK)
    before = (dict(session.state), session.current_question_id)
    step = services.rewind_to(session, key)
    session.refresh_from_db()
    assert (session.state, session.current_question_id) == before and step.question.key == "training_interest"


def test_a_completed_pre_evaluation_is_never_rewound(active_ruleset):
    request = _request()
    session = services.start_session(request)
    step = _run(request, session, [*WORK, ("training_interest", "true")])
    assert step.result is not None
    snapshot = OrientationResult.objects.get(session=session).answers_snapshot
    services.rewind_to(session, "objective")
    session.refresh_from_db()
    assert session.status == SessionStatus.COMPLETED and len(session.history) == 3
    assert OrientationResult.objects.get(session=session).answers_snapshot == snapshot


# ---- the service: a new session from a result --------------------------------------------------------------------


def test_restart_from_opens_a_new_session_at_the_question_with_the_earlier_answers(active_ruleset):
    request = _request()
    done = services.start_session(request)
    _run(request, done, [*WORK, ("training_interest", "true")])
    outcome = OrientationResult.objects.get(session=done).outcome_id
    new = services.restart_from(request, done, "training_interest")
    done.refresh_from_db()
    assert new.pk != done.pk and new.status == SessionStatus.IN_PROGRESS
    assert new.history == ["objective", "work_profile"] and new.answers == {
        "objective": "work",
        "work_profile": "salaried",
    }
    assert services.current_step(new).question.key == "training_interest"
    # the pre-evaluation that exists is untouched
    assert done.status == SessionStatus.COMPLETED and len(done.history) == 3
    assert OrientationResult.objects.get(session=done).outcome_id == outcome
    assert OrientationResult.objects.count() == 1, "no result is written by the replay"
    # from the first question: a plain new session
    first = services.restart_from(request, done, "objective")
    assert first.history == [] and services.current_step(first).question.key == "objective"
    # an unknown key: a plain new session too
    unknown = services.restart_from(request, done, "nope")
    assert unknown.history == [] and unknown.status == SessionStatus.IN_PROGRESS


def test_the_replay_goes_through_the_engine_and_stops_where_it_no_longer_fits(active_ruleset):
    """The earlier answers are GIVEN again (submit_answer), never copied: one the engine refuses, or a question it no
    longer asks, ends the replay and the visitor goes on from there."""
    request = _request()
    done = services.start_session(request)
    _run(request, done, [*WORK, ("training_interest", "true")])
    # an answer the active ruleset does not know (as after a ruleset change)
    state = done.state
    state["answers"]["work_profile"] = "a-choice-that-left-the-ruleset"
    done.state = state
    done.save(update_fields=["state"])
    new = services.restart_from(request, done, "training_interest")
    assert new.history == ["objective"] and services.current_step(new).question.key == "work_profile"
    # a history that names a question the engine does not ask at that point
    state["history"] = ["training_interest", "objective", "work_profile"]
    done.state = state
    done.save(update_fields=["state"])
    other = services.restart_from(request, done, "work_profile")
    assert other.history == [] and services.current_step(other).question.key == "objective"


# ---- the pages -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_each_answer_of_a_step_has_its_edit_button_in_the_step_s_own_form(client, seeded, active_ruleset, lang):
    url = _start(client, lang)
    walk(client, url, WORK)
    step = _soup(client.get(url)).find(id="orientation-step")
    summary = step.select_one("details.wizard__answers--step")
    form = summary.select_one("form.wizard__answers-form")
    assert form["method"] == "post" and form["action"] == url and form.has_attr("data-wizard-form")
    assert form.select_one("input[name=csrfmiddlewaretoken]")
    assert not form.select("input:not([type=hidden]), select, textarea"), "one button per answer, nothing asked"
    buttons = form.select("li.wizard__answers-item > button.wizard__answers-edit")
    assert [(b["name"], b["value"], b["type"]) for b in buttons] == [
        ("edit", "objective", "submit"),
        ("edit", "work_profile", "submit"),
    ]
    questions = [row.select_one(".wizard__answers-q").get_text(strip=True) for row in summary.select("li")]
    for button, question in zip(buttons, questions, strict=True):
        assert button.get_text(strip=True) and question in button["aria-label"], "the name says which answer"
        assert button.has_attr("formnovalidate")
    note = summary.select_one("p.wizard__answers-note").get_text(strip=True)
    assert note and forbidden.scan(note) == []
    if lang == "it":
        assert [b.get_text(strip=True) for b in buttons] == ["Modifica", "Modifica"]
        assert note == (
            "Modificare una risposta riprende il questionario da quella domanda; le successive saranno poste di nuovo."
        )


@pytest.mark.parametrize("hx", [False, True])
def test_the_edit_button_goes_back_to_its_question(client, seeded, active_ruleset, hx):
    url = _start(client)
    walk(client, url, WORK)
    extra = {"HTTP_HX_REQUEST": "true"} if hx else {}
    response = client.post(url, {"edit": "work_profile"}, **extra)
    if hx:
        assert response.status_code == 200 and "<html" not in response.content.decode()
        step = _soup(response).find(id="orientation-step")
    else:
        assert response.status_code == 302 and response["Location"] == url
        step = _soup(client.get(url)).find(id="orientation-step")
    assert step["data-question"] == "work_profile" and step["data-step"] == "2"
    rows = step.select(".wizard__answers-item")
    assert len(rows) == 1 and rows[0].select_one("button")["value"] == "objective"
    session = OrientationSession.objects.get()
    assert session.history == ["objective"] and session.status == SessionStatus.IN_PROGRESS
    # an unknown key changes nothing and still answers
    again = client.post(url, {"edit": "not-a-question"}, **extra)
    assert again.status_code in (200, 302)
    session.refresh_from_db()
    assert session.history == ["objective"]


def test_the_edit_post_needs_its_csrf_token(seeded, active_ruleset):
    from django.test import Client

    strict = Client(enforce_csrf_checks=True)
    # a session of this browser, made without the check
    plain = Client()
    url = _start(plain)
    walk(plain, url, WORK)
    strict.cookies = plain.cookies
    assert strict.post(url, {"edit": "objective"}).status_code == 403
    assert OrientationSession.objects.get().history == ["objective", "work_profile"]


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_a_result_offers_each_answer_for_a_new_pre_evaluation(client, seeded, active_ruleset, lang):
    url = _start(client, lang)
    response = walk(client, url, [*WORK, ("training_interest", "true")])
    result_url = response["Location"]
    page = _soup(client.get(result_url))
    session = OrientationSession.objects.get()
    summary = page.select_one("details.wizard__answers--result")
    form = summary.select_one("form.wizard__answers-form")
    assert form["action"] == reverse("orientation:restart", kwargs={"session_id": session.id})
    assert form["method"] == "post" and not form.has_attr("data-wizard-form"), "a real navigation: a new session"
    assert form.select_one("input[name=csrfmiddlewaretoken]")
    buttons = form.select("button.wizard__answers-edit")
    assert [(b["name"], b["value"]) for b in buttons] == [
        ("from", "objective"),
        ("from", "work_profile"),
        ("from", "training_interest"),
    ]
    note = summary.select_one("p.wizard__answers-note").get_text(strip=True)
    assert note and forbidden.scan(note) == []
    if lang == "it":
        assert note == "Modificare una risposta apre una nuova prevalutazione a partire da quella domanda."
    assert forbidden.scan(" ".join(summary.get_text(" ").split())) == []


def test_editing_from_a_result_starts_a_new_session_at_that_question(client, seeded, active_ruleset):
    url = _start(client)
    walk(client, url, [*WORK, ("training_interest", "true")])
    done = OrientationSession.objects.get()
    restart = reverse("orientation:restart", kwargs={"session_id": done.id})
    response = client.post(restart, {"from": "work_profile"})
    new = OrientationSession.objects.exclude(pk=done.pk).get()
    assert response.status_code == 302 and response["Location"].endswith(f"/session/{new.id}/")
    step = _soup(client.get(response["Location"])).find(id="orientation-step")
    assert step["data-question"] == "work_profile" and step["data-step"] == "2"
    assert [b["value"] for b in step.select(".wizard__answers-edit")] == ["objective"]
    done.refresh_from_db()
    assert done.status == SessionStatus.COMPLETED and OrientationResult.objects.filter(session=done).exists()
    assert OrientationResult.objects.count() == 1
    # as with «Recommencer», the browser no longer holds the pre-evaluation it left (services.abandon_session)
    assert client.post(restart, {"from": "objective"}).status_code == 404
    # «Recommencer» itself is unchanged: no key, a plain new session
    again = reverse("orientation:restart", kwargs={"session_id": new.id})
    assert client.post(again).status_code == 302
    assert OrientationSession.objects.count() == 3
    newest = OrientationSession.objects.order_by("-created_at").first()
    assert newest.history == []


def test_the_restart_throttle_covers_the_edit_from_a_result(client, seeded, active_ruleset):
    from django.core.cache import cache

    from orientation import constants

    cache.clear()
    statuses = []
    for _ in range(constants.THROTTLE_START_LIMIT + 1):
        cache_free = client.post("/fr/orientation/")
        if cache_free.status_code != 302:
            statuses.append(cache_free.status_code)
            break
        url = cache_free["Location"]
        walk(client, url, [*WORK, ("training_interest", "true")])
        done = OrientationSession.objects.order_by("-created_at").first()
        restart = reverse("orientation:restart", kwargs={"session_id": done.id})
        statuses.append(client.post(restart, {"from": "work_profile"}).status_code)
    assert 429 in statuses, "starting and editing from a result share the limit of starting a questionnaire"


def test_the_answers_rows_carry_their_question_s_key_and_nothing_else_new(active_ruleset):
    request = _request()
    session = services.start_session(request)
    _run(request, session, WORK)
    rows = services.answers_summary(session)
    assert [row["key"] for row in rows] == ["objective", "work_profile"]
    assert all(set(row) == {"key", "question", "answers", "lang"} for row in rows)

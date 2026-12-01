"""
Orientation wizard views — thin: every decision lives in ``services``/``engine``.

Progressive enhancement: the questionnaire is a plain HTML form (one question per page, POST +
redirect). When the request carries ``HX-Request`` the same fragment is returned for an in-place
swap; a completed questionnaire answers with ``HX-Redirect`` so the result page loads fully.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from core import gates, throttle
from orientation import constants, engine, services
from orientation.forms import AnswerForm, ResumeForm


def _is_htmx(request) -> bool:
    return request.headers.get("HX-Request", "").lower() == "true"


def _too_many(request):
    return render(request, "errors/429.html", status=429)


def _breadcrumbs(*extra: dict) -> list[dict]:
    return [{"label": _("Orientation"), "url": reverse("orientation:start")}, *extra]


@require_http_methods(["GET", "POST"])
def start(request):
    ruleset = services.active_ruleset()
    if request.method == "POST":
        if ruleset is None:
            messages.warning(request, _("Le questionnaire d’orientation n’est pas disponible pour le moment."))
            return redirect("orientation:start")
        if not throttle.allow(
            request,
            constants.THROTTLE_SCOPE_START,
            limit=constants.THROTTLE_START_LIMIT,
            window_seconds=constants.THROTTLE_START_WINDOW_SECONDS,
        ):
            return _too_many(request)
        session = services.start_session(request, ruleset)
        return redirect("orientation:step", session_id=session.id)
    max_steps = services.spec_for(ruleset).max_depth if ruleset is not None else 0
    context = {
        "ruleset": ruleset,
        "available": ruleset is not None,
        # ILE-7.2: the longest path of the ACTIVE ruleset, read from it — never typed
        "max_steps": max_steps,
        "segments_preview": [None] * max_steps,
        "disclaimer_locked_key": constants.DISCLAIMER_LOCKED_KEYS[constants.DISCLAIMER_KEY],
        "breadcrumbs": [{"label": _("Orientation"), "url": ""}],
        "phase3_open": gates.phase3_public(),
    }
    return render(request, "orientation/start.html", context)


def _step_context(request, session, step: services.Step, form: AnswerForm | None = None) -> dict:
    question = services.present_question(session.ruleset, step.question)
    error = ""
    if form is not None and form.errors:
        error = " ".join(str(e) for errs in form.errors.values() for e in errs)
    return {
        "session": session,
        "q": question,
        "step_number": step.step_number,
        "progress": step.progress,
        "max_steps": step.max_steps,
        # ILE-7.2: the stepper's segments — one per question at most; the answered filled, the current one marked
        "segments": [
            "done" if i < step.step_number - 1 else "current" if i == step.step_number - 1 else "todo"
            for i in range(max(step.max_steps, step.step_number))
        ],
        "can_go_back": step.can_go_back,
        "error": error,
        "step_url": reverse("orientation:step", kwargs={"session_id": session.id}),
        "answers": services.answers_summary(session),
        "noindex": True,
        "breadcrumbs": _breadcrumbs({"label": _("Questionnaire"), "url": ""}),
    }


@never_cache
@require_http_methods(["GET", "POST"])
def step(request, session_id):
    session = services.get_session_or_404(request, session_id)
    result_url = reverse("orientation:result", kwargs={"session_id": session.id})
    if session.is_completed:
        return _redirect_or_hx(request, result_url)
    current = services.current_step(session)
    if current.result is not None:  # defensive: engine reached an outcome without a stored result
        current = services.complete_session(request, session, current.result)
        return _redirect_or_hx(request, result_url)

    form: AnswerForm | None = None
    if request.method == "POST":
        action = request.POST.get("action", "answer")
        if action == "back":
            services.go_back(session)
            return _redirect_or_hx(request, reverse("orientation:step", kwargs={"session_id": session.id}))
        if "edit" in request.POST:
            # ILE-7.3 («Vos réponses», editable): back to a question already answered; an unknown key changes nothing
            services.rewind_to(session, request.POST.get("edit", ""))
            return _redirect_or_hx(request, reverse("orientation:step", kwargs={"session_id": session.id}))
        form = AnswerForm(current.question, request.POST)
        if form.is_valid():
            try:
                nxt = services.submit_answer(
                    request, session, form.cleaned_data["question_key"], form.cleaned_data["answer"]
                )
            except engine.InvalidAnswer:
                nxt = None
            if nxt is not None:
                if nxt.result is not None:
                    return _redirect_or_hx(request, result_url, full_page=True)
                return _redirect_or_hx(request, reverse("orientation:step", kwargs={"session_id": session.id}))
            form.add_error(None, _("La question a changé : merci de répondre à nouveau."))
    context = _step_context(request, session, current, form)
    template = "orientation/_step.html" if _is_htmx(request) else "orientation/step.html"
    return render(request, template, context)


def _redirect_or_hx(request, url: str, full_page: bool = False):
    if not _is_htmx(request):
        return HttpResponseRedirect(url)
    if full_page:
        response = HttpResponse(status=200)
        response["HX-Redirect"] = url
        return response
    # Render the fragment for the new state directly and tell HTMX the canonical URL.
    session_id = request.resolver_match.kwargs.get("session_id")
    session = services.get_session_or_404(request, session_id)
    if session.is_completed:
        response = HttpResponse(status=200)
        response["HX-Redirect"] = reverse("orientation:result", kwargs={"session_id": session.id})
        return response
    current = services.current_step(session)
    response = render(request, "orientation/_step.html", _step_context(request, session, current))
    response["HX-Push-Url"] = url
    return response


def _area_link(pathway_key: str) -> dict | None:
    """Where a result leads in the Area privati while the sheets are closed: the page, at the family of the subject
    its pathway answers for (the page's own anchor selects that family on arrival), with the subject's name for the
    link's words; the page alone when the pathway has no subject; nothing if the page is not public."""
    from core.links import public_url
    from pathways import categories

    url = public_url("pathways:index")
    if not url:
        return None
    category = categories.for_pathway(pathway_key)
    if category is None:
        return {"url": url, "category": ""}
    return {"url": f"{url}#privati-{category.family}", "category": category.label}


@never_cache
@require_http_methods(["GET"])
def result(request, session_id):
    session = services.get_session_or_404(request, session_id)
    if not session.is_completed or not hasattr(session, "result"):
        return redirect("orientation:step", session_id=session.id)
    res = session.result
    presentation = services.present_result(res)
    forms_gate = gates.public_forms_enabled()
    phase3_open = gates.phase3_public()
    if phase3_open:
        # ILE-7.5: each group of the checklist is followed by what the family's own sheet holds for it — its stages,
        # its documents, its competent authorities; with the pathways' gate (G3), as the sheet itself
        services.attach_pathway_brief(presentation)
    context = {
        "session": session,
        "result": res,
        "r": presentation,
        "reveal_token": services.pop_reveal_token(request, session),
        "can_save": request.user.is_authenticated and session.user_id is None,
        "is_saved": bool(session.user_id) and request.user.is_authenticated and session.user_id == request.user.id,
        "forms_enabled": forms_gate.open,
        "phase3_open": phase3_open,
        # ILE-7.11: while the pathways' sheets are closed (G3) the result leads to the Area privati — its explanation
        # says «consult the pathway's page in the Area privati» and no link led there. With the gate open the page
        # keeps its own links to the sheet and to the presentation (unchanged)
        "area": None if phase3_open else _area_link(presentation["pathway_key"]),
        # V5.32 (lane B): the family's photograph beside it — the site's one pairing (pathways.services.pathway_frame)
        "pathway_frame": _pathway_frame(presentation) if phase3_open else None,
        "answers": services.answers_summary(session),
        "restart_url": reverse("orientation:restart", kwargs={"session_id": session.id}),
        # ILE-7.5: the verified sources of the rules in force for the family — with the pathways' own gate (G3), and
        # empty while no rule is in force
        "sources": services.official_sources(presentation["pathway_key"]) if phase3_open else [],
        "disclaimer_version": res.disclaimer_version,
        "resume_url": request.build_absolute_uri(reverse("orientation:resume")),
        "noindex": True,
        "breadcrumbs": _breadcrumbs({"label": _("Pré-évaluation"), "url": ""}),
    }
    return render(request, "orientation/result.html", context)


def _pathway_frame(presentation):
    """The pre-evaluation's pathway photograph (decorative: its title is beside it), or None — for a situation to
    examine individually, and for a pathway without a relevant photograph."""
    if presentation.get("is_individual_analysis") or not presentation.get("pathway_key"):
        return None
    from pathways.services import pathway_frame

    return pathway_frame(presentation["pathway_key"], RESULT_FRAME_SIZES)


#: the result's frame: 16 rem beside the family's row from 48 rem; below, the reading column held to the body's measure
#: (36 rem, reached at 39 rem) inside the container's gutters (24 px a side from 26.875 rem, 20 px below) — exact at
#: every width (drawn = stated, lane M's probe)
RESULT_FRAME_SIZES = (
    "(min-width: 48rem) 16rem, (min-width: 39rem) 36rem, "
    "(min-width: 26.875rem) calc(100vw - 3rem), calc(100vw - 2.5rem)"
)


@never_cache
@require_http_methods(["GET", "POST"])
def resume(request):
    form = ResumeForm(request.POST or None)
    if request.method == "POST":
        if not throttle.allow(
            request,
            constants.THROTTLE_SCOPE_RESUME,
            limit=constants.THROTTLE_RESUME_LIMIT,
            window_seconds=constants.THROTTLE_RESUME_WINDOW_SECONDS,
        ):
            return _too_many(request)
        if form.is_valid():
            session = services.resume_by_token(request, form.cleaned_data["token"])
            if session is not None:
                if session.is_completed:
                    return redirect("orientation:result", session_id=session.id)
                return redirect("orientation:step", session_id=session.id)
            form.add_error("token", _("Aucune pré-évaluation ne correspond à ce code, ou elle a expiré."))
    context = {"form": form, "noindex": False, "breadcrumbs": _breadcrumbs({"label": _("Reprendre"), "url": ""})}
    return render(request, "orientation/resume.html", context)


@login_required
@require_POST
def save(request, session_id):
    """Attach an anonymous session to the signed-in account. Public-form gate G2 applies."""
    session = services.get_session_or_404(request, session_id)
    gate = gates.public_forms_enabled()
    if not gate.open:
        return render(request, "orientation/save_unavailable.html", {"session": session, "noindex": True}, status=200)
    if session.user_id is None:
        services.attach_to_user(request, session, request.user)
        messages.success(request, _("Votre pré-évaluation a été enregistrée dans votre espace."))
    return redirect("orientation:result", session_id=session.id)


@require_POST
def restart(request, session_id):
    session = services.get_session_or_404(request, session_id)
    if not throttle.allow(
        request,
        constants.THROTTLE_SCOPE_START,
        limit=constants.THROTTLE_START_LIMIT,
        window_seconds=constants.THROTTLE_START_WINDOW_SECONDS,
    ):
        return _too_many(request)
    try:
        # ILE-7.3: «modifier» on a result's summary starts the new session AT that question (services.restart_from)
        origin = request.POST.get("from", "")
        new_session = services.restart_from(request, session, origin) if origin else services.restart(request, session)
    except services.NoActiveRuleset:
        messages.warning(request, _("Le questionnaire d’orientation n’est pas disponible pour le moment."))
        return redirect("orientation:start")
    return redirect("orientation:step", session_id=new_session.id)

"""
ILE-7.2, lane «orienta» — the questionnaire in a browser (Chromium; patterns of test_pathways_tools_browser_ile72):
one question after the other without leaving the page (pointer and keyboard, 390 and 1440, French and Arabic), the
address and the title right, the focus on the new question, a refusal said in place, «Précédent» from the other side,
the end by a real navigation, a failed request falling back to the normal submission, reduced motion, no script.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

OVER = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
MARK = "() => { window.__same = true; return true; }"  # survives only while the document is the same one


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        try:
            instance = p.chromium.launch()
        except Exception as exc:  # pragma: no cover - browser not installed
            pytest.skip(f"Chromium not available: {exc}")
        yield instance
        instance.close()


@pytest.fixture
def ruleset(db):
    from orientation.seeds import seed_ruleset_v1

    seed_ruleset_v1()


def _open(browser, base, lang, width, **options):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1, **options)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(f"{base}/{lang}/orientation/", wait_until="load")
    page.locator("form.wizard-intro__start [type='submit']").click()
    page.wait_for_url("**/session/**", wait_until="load")
    page.wait_for_function(
        "() => document.querySelector('[data-wizard-form]') && document.querySelector('[data-wizard-form]').noValidate"
        " && !document.documentElement.matches('.lume-in, .lume-first')"
    )
    return context, page, errors


def _number(page):
    return page.locator("#orientation-step").get_attribute("data-step")


@pytest.mark.parametrize("lang", ["fr", "ar"])
@pytest.mark.parametrize("width", [390, 1440])
def test_the_questionnaire_goes_on_in_place_and_ends_on_the_result(browser, live_server, seeded, ruleset, lang, width):
    context, page, errors = _open(browser, live_server.url, lang, width)
    try:
        address = page.url
        page.evaluate(MARK)
        assert _number(page) == "1" and page.evaluate(OVER) <= 0
        first_title = page.title()
        # an answer refused: said in place, announced, no reload
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_selector("#answer-error[role=alert]")
        assert page.evaluate("() => window.__same") is True and _number(page) == "1"
        # pointer: choose and continue — the page is the same document, the address and the number moved
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
        assert page.evaluate("() => window.__same") is True and page.url == address
        assert page.title() != first_title and "2" in page.title()
        assert page.evaluate("() => document.activeElement && document.activeElement.id") == "wizard-question"
        states = page.evaluate("() => [...document.querySelectorAll('.wizard__segment')].map((s) => s.dataset.state)")
        assert states[0] == "done" and states[1] == "current"
        assert page.locator(".wizard__answers-item").count() == 1 and page.evaluate(OVER) <= 0
        # the summary: open beside the question from 64 rem, closed on a phone
        assert page.locator("details.wizard__answers").evaluate("(d) => d.open") is (width >= 1024)
        # «Précédent» goes back in place
        page.locator(".wizard__actions button[value=back]").click()
        page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '1'")
        assert page.evaluate("() => window.__same") is True and page.locator(".wizard__answers").count() == 0
        # keyboard alone to the end: the arrows choose, Enter goes on
        for _ in range(8):
            if "/resultat/" in page.url:
                break
            try:
                page.locator("#wizard-question").focus(timeout=4000)
            except Exception:  # the result page is loading
                break
            for _ in range(4):  # past «Pourquoi cette question ?» to the first choice
                page.keyboard.press("Tab")
                if page.evaluate("() => document.activeElement.name") == "answer":
                    page.keyboard.press("Space")
                    break
            page.keyboard.press("Enter")
            page.wait_for_timeout(700)
        page.wait_for_url("**/resultat/", wait_until="load")
        assert page.locator("details.wizard__answers--result").evaluate("(d) => d.open") is False
        assert page.evaluate(OVER) <= 0 and errors == [], errors
    finally:
        context.close()


def test_a_failed_request_falls_back_to_the_normal_submission(browser, live_server, seeded, ruleset):
    context, page, errors = _open(browser, live_server.url, "fr", 390)
    try:
        page.evaluate("() => { window.__same = true; window.fetch = () => Promise.reject(new TypeError('offline')); }")
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
        assert page.evaluate("() => window.__same") is None, "a full page load answered"
        assert page.locator(".wizard__actions button[value=answer]").is_enabled()
    finally:
        context.close()


def test_a_response_without_the_fragment_falls_back_too(browser, live_server, seeded, ruleset):
    context, page, _ = _open(browser, live_server.url, "fr", 390)
    try:
        page.route(
            "**/session/**",
            lambda route: (
                route.fulfill(status=200, body="<p>no fragment</p>", content_type="text/html")
                if route.request.method == "POST" and route.request.headers.get("hx-request")
                else route.continue_()
            ),
        )
        page.evaluate("() => { window.__same = true; }")
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
        assert page.evaluate("() => window.__same") is None
    finally:
        context.close()


def test_the_arrival_comes_from_the_reading_direction_and_nothing_moves_under_reduced_motion(
    browser, live_server, seeded, ruleset
):
    for lang, sign in (("fr", 1), ("ar", -1)):
        context, page, _ = _open(browser, live_server.url, lang, 1440)
        try:
            # RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: «transitions between questions … not
            # simple fades»). Was: the whole step arrives as one block, 24 px from the reading direction. Now the
            # arriving question is composed: its WORDS come from the reading direction (28 px, a spring through the
            # engine's door, or the gate's own curve until the engine has arrived — the keyframes are read in either
            # shape), then its choices and its actions. The direction is held as strongly: mirrored in Arabic.
            page.evaluate(
                """() => { window.__t = []; const proto = Element.prototype.animate;
                Element.prototype.animate = function (k, o) {
                  const frames = Array.isArray(k) ? k.map((f) => f.transform || '') : [].concat(k.transform || []);
                  window.__t.push(frames.join('|')); return proto.call(this, k, o); }; }"""
            )
            page.locator(".wizard__choice").first.click()
            page.locator(".wizard__actions button[value=answer]").click()
            page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
            page.wait_for_function("() => window.__t.some((t) => t.includes('translateX('))")
            seen = " ".join(page.evaluate("() => window.__t"))
            assert f"translateX({sign * 28}px)" in seen and f"translateX({-sign * 28}px)" not in seen, (lang, seen)
        finally:
            context.close()
    context, page, _ = _open(browser, live_server.url, "fr", 1440, reduced_motion="reduce")
    try:
        page.evaluate(
            "() => { window.__n = 0; const p = Element.prototype.animate; Element.prototype.animate = function (...a) { window.__n++; return p.apply(this, a); }; }"
        )
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
        assert page.evaluate("() => window.__n") == 0, "nothing moved"
        assert page.evaluate("() => getComputedStyle(document.querySelector('#orientation-step')).opacity") == "1"
    finally:
        context.close()


def test_without_script_the_questionnaire_works_as_before_and_the_summary_is_there(
    browser, live_server, seeded, ruleset
):
    context = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{live_server.url}/fr/orientation/", wait_until="load")
        page.locator("form.wizard-intro__start [type='submit']").click()
        page.wait_for_url("**/session/**", wait_until="load")
        page.locator("input[name=answer]").first.focus()  # the keyboard: no script, no pointer assumptions
        page.keyboard.press("Space")
        page.keyboard.press("Enter")
        page.wait_for_selector('#orientation-step[data-step="2"]')
        assert page.locator(".wizard__answers-item").count() == 1, "the summary is server-drawn"
        assert page.locator(".wizard__answers-toggle").is_visible()
    finally:
        context.close()


# ---- ILE-7.3: «Vos réponses», editable ------------------------------------------------------------------------------
ANSWERS = """() => ({step: document.querySelector('#orientation-step') && document.querySelector('#orientation-step').dataset.step,
  given: [...document.querySelectorAll('.wizard__answers--step .wizard__answers-a')].map((e) => e.textContent.trim()),
  edits: document.querySelectorAll('.wizard__answers--step .wizard__answers-edit').length})"""


def _poll(page, check, ms=8000):
    waited = 0
    while not check():
        assert waited < ms, "the condition never held"
        page.wait_for_timeout(50)
        waited += 50


@pytest.mark.parametrize("lang, width", [("fr", 1440), ("ar", 390)])
def test_an_answer_is_changed_from_the_summary_in_place_and_from_the_result_in_a_new_session(
    browser, live_server, seeded, ruleset, lang, width
):
    """The owner's directive of 29 Nov 2026, 21:28: «riepilogo modificabile». On a step «Modifier» goes back to that
    question in the same document (the answers before it kept, the ones after it asked again); on the result it opens
    a NEW session at that question — the pre-evaluation that exists is not rewritten."""
    context, page, errors = _open(browser, live_server.url, lang, width)
    try:
        first_session = page.url
        page.evaluate(MARK)
        for expected in ("2", "3"):
            page.locator(".wizard__choice").first.click()
            page.locator(".wizard__actions button[value=answer]").click()
            _poll(page, lambda expected=expected: _number(page) == expected)
        state = page.evaluate(ANSWERS)
        assert len(state["given"]) == 2 and state["edits"] == 2, state
        kept = state["given"][0]
        if width < 1024:  # a disclosure on a phone: opened by the person
            page.locator(".wizard__answers--step > summary").click()
        # keyboard: the second answer's button — back to question 2, in place, the first answer kept
        page.locator(".wizard__answers--step .wizard__answers-edit").nth(1).focus()
        page.keyboard.press("Enter")
        _poll(page, lambda: _number(page) == "2")
        back = page.evaluate(ANSWERS)
        assert back["given"] == [kept] and back["edits"] == 1 and page.evaluate("() => window.__same") is True, back
        assert page.url == first_session and page.evaluate(OVER) <= 0
        assert page.evaluate("() => document.activeElement && document.activeElement.id") == "wizard-question"
        # to the result, then «Modifier» there: a new session at that question
        for _ in range(6):
            if "resultat" in page.url:
                break
            page.locator(".wizard__choice").first.click()
            page.locator(".wizard__actions button[value=answer]").click()
            page.wait_for_timeout(600)
            _poll(page, lambda: "resultat" in page.url or page.locator(".wizard__choice").count() > 0)
        page.wait_for_url("**/resultat/", wait_until="load")
        page.locator(".wizard__answers--result > summary").click()
        buttons = page.locator(".wizard__answers--result .wizard__answers-edit")
        assert buttons.count() >= 2
        buttons.nth(1).click()
        page.wait_for_url("**/session/**", wait_until="load")
        assert "resultat" not in page.url and page.url != first_session, "a new session"
        _poll(page, lambda: _number(page) == "2")
        again = page.evaluate(ANSWERS)
        assert again["given"] == [kept] and again["edits"] == 1, again
        assert errors == []
    finally:
        context.close()


def test_without_javascript_the_edit_button_is_a_plain_post(browser, live_server, seeded, ruleset):
    # a phone's width: there «Vos réponses» is a real disclosure (from 64 rem it is a column, its summary not a control)
    context = browser.new_context(viewport={"width": 390, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/fr/orientation/", wait_until="load")
        page.locator("form.wizard-intro__start [type='submit']").click()
        page.wait_for_url("**/session/**", wait_until="load")
        page.locator("input[name=answer]").first.focus()  # the keyboard, as the no-script test above
        page.keyboard.press("Space")
        page.keyboard.press("Enter")
        page.wait_for_selector('#orientation-step[data-step="2"]')
        # the keyboard here too: the disclosure and the button stand below the first view, and without script this
        # browser does not hit-test what a programmatic scroll has just brought in (measured: a wheel scroll does)
        page.locator(".wizard__answers--step > summary").focus()
        page.keyboard.press("Enter")
        assert page.locator(".wizard__answers--step").get_attribute("open") is not None, "a native disclosure"
        page.locator(".wizard__answers--step .wizard__answers-edit").first.focus()
        page.keyboard.press("Enter")
        page.wait_for_selector('#orientation-step[data-step="1"]')
        assert page.locator(".wizard__answers").count() == 0
    finally:
        context.close()

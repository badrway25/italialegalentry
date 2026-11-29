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
            page.evaluate(
                """() => { window.__t = []; const proto = Element.prototype.animate;
                Element.prototype.animate = function (k, o) { window.__t.push(k.map((f) => f.transform || '').join('|')); return proto.call(this, k, o); }; }"""
            )
            page.locator(".wizard__choice").first.click()
            page.locator(".wizard__actions button[value=answer]").click()
            page.wait_for_function("() => document.querySelector('#orientation-step').dataset.step === '2'")
            seen = " ".join(page.evaluate("() => window.__t"))
            assert f"translateX({sign * 24}px)" in seen, (lang, seen)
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

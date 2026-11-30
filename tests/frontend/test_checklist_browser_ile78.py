"""
ILE-7.8 — the result's next steps as a checklist, in a real browser (Chromium; patterns of
test_orientation_browser_ile72 and test_contrast_states_browser_ile77).

Tick → the progress line says it → a reload of the tab keeps the ticks → «Recommencer» forgets them; «Copier la liste»
writes the expected plain text (the clipboard permission is granted to the context); the print medium hides the chrome,
the actions and the resume code and prints the checklist with its boxes as ticked, the answers and the disclaimer; in
Arabic and on a phone of 390 px nothing overflows; under reduced motion the same; without JavaScript the plain list;
the new controls are legible in every state (tests/frontend/contrast.py).
"""

from __future__ import annotations

import datetime as dt
import os

import pytest

from tests.frontend import contrast

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

OVER = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
KEYS = "() => Object.keys(sessionStorage).filter((k) => k.startsWith('ile:orientation:checklist:'))"
PROGRESS = "[data-checklist-progress]"
READY = (
    "() => document.querySelector('[data-checklist-tools]') && !document.querySelector('[data-checklist-tools]').hidden"
)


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


@pytest.fixture
def phase3_live(set_flag, monkeypatch):
    """Gate G3 open for the live server without freezegun (a frozen monotonic clock stalls Playwright)."""
    from core import clock, flags

    monkeypatch.setattr(clock, "now", lambda: dt.datetime(2026, 10, 3, 10, 0, tzinfo=dt.UTC))
    set_flag("phase3_public", True, enabled_from=dt.datetime(2026, 10, 2, tzinfo=dt.UTC))
    flags.invalidate()
    yield
    flags.invalidate()


#: the wizard is at rest again after an answer: the result's page is reached, or no form is being sent any more
#: (orienta.js marks the form aria-busy and disables its buttons while it sends, then swaps the step in)
ANSWERED = """() => location.pathname.endsWith('/resultat/') || !document.querySelector('form[aria-busy="true"]')"""


def _answer_all(page):
    """Answer every question with its first choice, up to the result. After each answer the helper waits for the
    wizard to be at rest again — never for a fixed time. ILE-7.10 (the gate on a saturated machine): with a 500 ms
    wait the next turn of the loop clicked on the step that was still being sent — its control disabled, then
    detached by the navigation to the result — and the click timed out. The pages and the assertions are unchanged."""
    for _ in range(12):
        if "resultat" in page.url:
            break
        page.wait_for_selector(".wizard__choice, [data-checklist]")
        if not page.locator(".wizard__choice").count():
            break
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        page.wait_for_function(ANSWERED, timeout=20000)
    page.wait_for_url("**/resultat/", wait_until="load")


def _result(browser, base, lang="fr", width=1440, **options):
    """A context and a page standing on the result of a questionnaire answered with the first choice each time."""
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1, **options)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(f"{base}/{lang}/orientation/", wait_until="load")
    page.locator("form.wizard-intro__start [type='submit']").click()
    page.wait_for_url("**/session/**", wait_until="load")
    _answer_all(page)
    return context, page, errors


def _ready(page):
    page.wait_for_function(READY)


@pytest.mark.parametrize("lang", ["fr", "it"])
def test_tick_progress_reload_keeps_and_restart_forgets(browser, live_server, seeded, ruleset, lang):
    context, page, errors = _result(browser, live_server.url, lang)
    try:
        _ready(page)
        total = page.locator("[data-checklist-item]").count()
        assert total >= 2
        assert page.locator("[data-checklist-item]").first.is_visible()
        assert page.locator(".wizard-result__group--warnings input").count() == 0
        assert page.locator(PROGRESS).get_attribute("aria-live") == "polite"
        assert "0" in page.locator(PROGRESS).inner_text() and str(total) in page.locator(PROGRESS).inner_text()
        page.locator(".wizard-result__list--steps label").first.click()  # the words are the control
        page.locator("[data-checklist-item]").nth(1).check()
        words = page.locator(PROGRESS).inner_text()
        assert "2" in words and str(total) in words
        keys = page.evaluate(KEYS)
        assert len(keys) == 1 and keys[0].startswith("ile:orientation:checklist:")
        assert page.evaluate("(k) => sessionStorage.getItem(k)", keys[0]) == "[0,1]", "indexes only: nothing personal"
        assert page.evaluate("() => localStorage.length") == 0
        assert page.evaluate("() => document.cookie.includes('checklist')") is False
        page.reload(wait_until="load")
        _ready(page)
        assert page.locator("[data-checklist-item]:checked").count() == 2, "the tab keeps its ticks"
        assert "2" in page.locator(PROGRESS).inner_text()
        page.locator(".wizard-result__restart button").click()  # the restart forgets them
        page.wait_for_url("**/session/**", wait_until="load")
        assert page.evaluate(KEYS) == []
        assert errors == []
    finally:
        context.close()


def test_the_list_is_copied_as_plain_text_and_only_on_a_click(browser, live_server, seeded, ruleset):
    context, page, errors = _result(browser, live_server.url, "fr", permissions=["clipboard-read", "clipboard-write"])
    try:
        _ready(page)
        page.locator("[data-checklist-item]").first.check()
        copy = page.locator("[data-checklist-copy]")
        assert copy.is_visible() and page.locator("[data-checklist-feedback]").inner_text() == ""
        copy.click()
        page.wait_for_function("() => document.querySelector('[data-checklist-feedback]').textContent.length > 0")
        assert page.locator("[data-checklist-feedback]").get_attribute("aria-live") == "polite"
        lines = page.evaluate("() => navigator.clipboard.readText()").splitlines()  # the system adds its own CR
        assert lines[0] == " ".join(page.locator(".wizard-result h1").inner_text().split())
        steps = [" ".join(t.split()) for t in page.locator(".wizard-result__list--steps label").all_inner_texts()]
        assert f"[x] {steps[0]}" in lines and f"[ ] {steps[1]}" in lines
        for title in page.locator(".wizard-result__group-title").all_inner_texts():
            assert " ".join(title.split()) in lines
        for caution in page.locator(".wizard-result__group--warnings .wizard-result__list > li").all_inner_texts():
            assert " ".join(caution.split()) in lines, "a caution is a plain line"
        disclaimer = " ".join(page.locator(".wizard-result__disclaimer").inner_text().split())
        assert lines[-1] == disclaimer, "the page's own disclaimer, read from the page"
        assert errors == []
    finally:
        context.close()


def test_without_a_clipboard_the_copy_button_stays_hidden(browser, live_server, seeded, ruleset):
    context, page, _ = _result(browser, live_server.url, "fr")
    try:
        page.add_init_script("Object.defineProperty(navigator, 'clipboard', { value: undefined })")
        page.reload(wait_until="load")
        _ready(page)
        # RESTATED for ILE-7.9 (one «print this page» on the page). Was: the checklist's own print button stayed
        # visible beside the hidden copy. Now: the tools show no button at all without a clipboard, and the page's
        # one print button — the foot's — is there as before
        assert page.locator("[data-checklist-copy]").is_hidden() and page.locator("[data-checklist-print]").count() == 0
        assert page.locator(".wizard-result__actions .js-print").is_visible()
    finally:
        context.close()


def test_print_hides_the_chrome_and_prints_the_checklist_ticked(browser, live_server, seeded, ruleset, phase3_live):
    context, page, _ = _result(browser, live_server.url, "it")
    try:
        _ready(page)
        page.locator("[data-checklist-item]").first.check()
        page.emulate_media(media="print")
        for selector in (
            ".site-header",
            ".site-footer",
            ".breadcrumbs",
            "[data-checklist-tools]",
            ".wizard-result__actions",
            ".wizard-result__restart",
            ".wizard-result__keep",
            ".skip-link",
        ):
            assert page.locator(selector).count() == 0 or not page.locator(selector).first.is_visible(), selector
        for selector in (
            ".wizard-result h1",
            ".wizard-result__explanation",
            ".wizard-result__checklist",
            ".wizard-result__disclaimer",
            ".wizard-result__meta",
        ):
            assert page.locator(selector).first.is_visible(), selector
        assert page.locator(".wizard-result__family").first.is_visible(), "the family"
        first = page.locator("[data-checklist-item]").first
        assert first.is_visible() and first.is_checked(), "the boxes are printed as ticked"
        if page.locator(".wizard-result__answers").count():
            assert page.locator(".wizard-result__answers").first.is_visible()
    finally:
        context.close()


@pytest.mark.parametrize("lang, width", [("ar", 390), ("it", 390), ("ar", 1440)])
def test_the_checklist_fits_and_mirrors(browser, live_server, seeded, ruleset, lang, width):
    context, page, errors = _result(browser, live_server.url, lang, width)
    try:
        _ready(page)
        page.locator("[data-checklist-item]").first.check()
        assert page.evaluate(OVER) <= 0
        box = page.locator("[data-checklist-item]").first.bounding_box()
        label = page.locator(".wizard-result__list--steps label").first.bounding_box()
        if lang == "ar":
            assert page.evaluate("() => document.documentElement.dir") == "rtl"
            assert box["x"] > label["x"], "the box stands at the reading edge: the right"
        else:
            assert box["x"] < label["x"]
        assert errors == []
    finally:
        context.close()


def test_under_reduced_motion_the_same_and_nothing_is_animated(browser, live_server, seeded, ruleset):
    context, page, _ = _result(browser, live_server.url, "fr", reduced_motion="reduce")
    try:
        _ready(page)
        page.locator("[data-checklist-item]").first.check()
        fill = page.locator("[data-checklist-fill]")
        assert fill.evaluate("e => getComputedStyle(e).transitionDuration") in ("0s", "")
        assert fill.evaluate("e => e.getBoundingClientRect().width") > 0
        assert "1" in page.locator(PROGRESS).inner_text()
    finally:
        context.close()


def test_without_javascript_the_list_is_the_plain_list(browser, live_server, seeded, ruleset):
    context, page, _ = _result(browser, live_server.url, "fr")
    plain = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 900})
    try:
        plain.add_cookies(context.cookies())
        bare = plain.new_page()
        bare.goto(page.url, wait_until="load")
        assert bare.locator("[data-checklist-item]:visible").count() == 0
        assert bare.locator("[data-checklist-tools]").is_hidden()
        assert bare.locator(".wizard-result__list--steps li").count() >= 2
        assert bare.locator(".wizard-result__list--steps label").first.is_visible(), "the words are all there"
        listed = bare.locator(".wizard-result__list--steps").first.evaluate("e => getComputedStyle(e).listStyleType")
        assert listed != "none", "the bullets of today's list"
        assert bare.evaluate(OVER) <= 0
    finally:
        context.close()
        plain.close()


@pytest.mark.parametrize("lang, motion", [("it", "no-preference"), ("ar", "reduce")])
def test_the_new_controls_are_legible_in_every_state(browser, live_server, seeded, ruleset, lang, motion):
    context, page, _ = _result(browser, live_server.url, lang, 1440, reduced_motion=motion)
    try:
        context.add_init_script(contrast.NO_NAVIGATION)
        page.reload(wait_until="networkidle")
        _ready(page)
        page.locator("[data-checklist-item]").first.check()
        bad = contrast.failures(page, f"/{lang}/orientation/…/resultat/", (1440, 900), set())
        assert bad == [], "\n".join(bad)
        # a ticked step keeps its words at AA (a quieter ink, never a strike-through)
        ink, ground, line = page.locator("[data-checklist-item]:checked + label").first.evaluate(
            r"e => { let n = e; while (n && /^rgba\(0, 0, 0, 0\)$/.test(getComputedStyle(n).backgroundColor))"
            " n = n.parentElement; return [getComputedStyle(e).color, getComputedStyle(n || document.body).backgroundColor,"
            " getComputedStyle(e).textDecorationLine]; }"
        )
        assert line == "none"
        assert contrast.ratio(contrast._parse(ink)[0], contrast._parse(ground)[0]) >= 4.5, (ink, ground)
    finally:
        context.close()


def test_one_print_button_and_the_pdf_holds_the_checklist_without_the_code(browser, live_server, seeded, ruleset):
    """ILE-7.10 — from the checklist lane's second pass (30 Nov 2026, its commit b096756e), kept with the design that
    shipped in ILE-7.9: the page's ONE print button is the foot's. In print: no control, no resume code, nothing cut
    at the side; the page prints as a PDF of one to five pages."""
    context, page, _ = _result(browser, live_server.url, "it")
    try:
        _ready(page)
        assert page.locator(".js-print").count() == 1 and page.locator(".js-print").is_visible()
        page.locator("[data-checklist-item]").first.check()
        page.emulate_media(media="print")
        assert page.locator("#resume-token").count() == 0 or not page.locator("#resume-token").is_visible()
        assert page.locator("button:visible, input:visible:not([type=checkbox])").count() == 0, "no control is printed"
        assert page.evaluate(OVER) <= 0, "nothing is cut at the side"
        pdf = page.pdf(format="A4", print_background=True)
        assert (
            pdf.startswith(b"%PDF")
            and 1 <= pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page/") + pdf.count(b"/Type/Page/") < 6
        )
    finally:
        context.close()


def test_the_ticks_belong_to_their_own_questionnaire_and_follow_a_change_of_language(
    browser, live_server, seeded, ruleset
):
    context, page, _ = _result(browser, live_server.url, "fr")
    try:
        _ready(page)
        page.locator("[data-checklist-item]").nth(1).check()
        first = page.url
        stored = page.evaluate("() => JSON.stringify(Object.entries(sessionStorage))")
        assert "[1]" in stored and first.split("/session/")[1].split("/")[0] in stored
        for forbidden in ("answer", "objective", "salari", "work"):
            assert forbidden not in stored.split("[1]")[0].replace(first.split("/session/")[1].split("/")[0], "")
        # the same result in another language: the same ticks
        page.goto(first.replace("/fr/", "/it/"), wait_until="load")
        _ready(page)
        assert page.locator("[data-checklist-item]:checked").count() == 1
        # a new questionnaire (another session id) starts with nothing ticked
        page.goto(f"{live_server.url}/fr/orientation/", wait_until="load")
        page.locator("form.wizard-intro__start [type='submit']").click()
        page.wait_for_url("**/session/**", wait_until="load")
        _answer_all(page)
        _ready(page)
        assert page.url != first and page.locator("[data-checklist-item]:checked").count() == 0
    finally:
        context.close()

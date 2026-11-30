"""
ILE-7.3 — the engine's door in a browser (Chromium). The owner's directive of 29 Nov 2026, 21:28: «I do not want Motion
to stay limited to the home only to avoid one more HTTP request. Evaluate selective loading, dynamic imports, caching,
code splitting and the reuse of bundles … Keep fluidity, accessibility, reduced motion, the CSP, progressive enhancement
and performance.»

What is held here, on the pages that carry a tool:
  * the engine is fetched once the page is idle — one stub and ONE chunk, the file the home's bundle imports — and is
    never fetched under reduced motion;
  * a chosen group travels (a plate in flight, removed on arrival), the list rearranges, the businesses' selection
    makes room, the questionnaire's next question is composed — each through the Web Animations API, on the compositor;
  * when a move ends NOTHING is left on the page: no ghost, no marker, no inline style, nothing running;
  * under reduced motion the same gestures give the same result with no animation at all.
The moves are counted where they are made (Element.prototype.animate, wrapped before the gesture): a count does not
depend on the machine's speed, a picture taken «in the middle» would.
"""

from __future__ import annotations

import os
import re

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

COUNT = """() => { window.__moves = 0; window.__ghosts = 0;
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (...args) { window.__moves += 1; return animate.apply(this, args); };
  new MutationObserver((records) => { for (const record of records) for (const node of record.addedNodes)
    if (node.classList && node.classList.contains('filtro__lastra')) window.__ghosts += 1; })
    .observe(document.body, {childList: true, subtree: true}); }"""
SEEN = "() => ({moves: window.__moves, ghosts: window.__ghosts})"
LEFT = """() => ({ghosts: document.querySelectorAll('.filtro__lastra').length,
  arriving: document.querySelectorAll('[data-filtro-arriving]').length,
  styled: [...document.querySelectorAll('[data-filtro] [style], [data-aziende] [style], #orientation-step [style]')].length,
  running: document.getAnimations().filter((a) => a.effect && a.effect.target && a.effect.target.closest
    && a.effect.target.closest('[data-filtro], [data-aziende], #orientation-step')).length})"""
NOTHING = {"ghosts": 0, "arriving": 0, "styled": 0, "running": 0}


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


def _open(browser, url, width, motion):
    context = browser.new_context(
        viewport={"width": width, "height": 900}, device_scale_factor=1, reduced_motion=motion
    )
    page = context.new_page()
    seen = {"errors": [], "scripts": [], "bodies": {}}
    page.on("pageerror", lambda error: seen["errors"].append(str(error)))
    page.on("console", lambda message: seen["errors"].append(message.text) if message.type == "error" else None)

    def script(response):
        name = response.url.split("?")[0].rsplit("/", 1)[-1]
        if not name.endswith(".js"):
            return
        seen["scripts"].append(name)
        if name.startswith("engine-") and response.ok:
            seen["bodies"][name] = response.text()

    page.on("response", script)
    page.goto(url, wait_until="networkidle")
    return context, page, seen


def _until(page, check, ms=8000):
    """Poll a condition from Python: the page's CSP forbids the string evaluation of `wait_for_function`."""
    waited = 0
    while not check():
        assert waited < ms, "the condition never held"
        page.wait_for_timeout(50)
        waited += 50


def _engine(seen):
    return [name for name in seen["scripts"] if name.startswith("engine-")]


@pytest.mark.parametrize("lang, width", [("it", 1440), ("ar", 390)])
def test_a_filtered_page_fetches_the_engine_when_idle_and_a_chosen_group_travels(
    browser, live_server, seeded, lang, width
):
    context, page, seen = _open(browser, f"{live_server.url}/{lang}/parcours/", width, "no-preference")
    try:
        _until(page, lambda: bool(_engine(seen)))
        assert len(_engine(seen)) == 1, "the stub of the door's import, once"
        page.wait_for_load_state("networkidle")
        assert page.evaluate(LEFT) == NOTHING
        page.evaluate(COUNT)
        chips = page.locator("[data-filtro-chip]")
        total = page.locator("[data-filtro-item]:visible").count()
        groups = chips.count()
        chips.nth(2).scroll_into_view_if_needed()
        chips.nth(2).click()
        # the copy the plate is seen through is not a second set of chips: no data, inert, hidden from assistive technology
        assert chips.count() == groups and page.locator("[data-filtro-chip][aria-pressed='true']").count() == 1
        assert page.evaluate(
            "() => [...document.querySelectorAll('.filtro__lastra')].every((v) => v.inert && v.getAttribute('aria-hidden') === 'true')"
        )
        _until(page, lambda: page.evaluate(SEEN)["ghosts"] == 1 and page.evaluate(SEEN)["moves"] >= 2)
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert chips.nth(2).get_attribute("aria-pressed") == "true"
        assert 0 < page.locator("[data-filtro-item]:visible").count() < total, "the group is kept"
        # back to all: the plate travels again, the hidden items arrive, and again nothing is left
        chips.nth(0).click()
        _until(page, lambda: page.evaluate(SEEN)["ghosts"] == 2)
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert page.locator("[data-filtro-item]:visible").count() == total
        assert seen["errors"] == []
    finally:
        context.close()


def test_a_category_that_is_a_disclosure_lets_what_it_opens_on_arrive(browser, live_server, seeded):
    context, page, seen = _open(browser, f"{live_server.url}/it/parcours/", 1440, "no-preference")
    try:
        _until(page, lambda: bool(_engine(seen)))
        page.evaluate(COUNT)
        row = page.locator("details.privati__dettaglio").first
        row.locator("summary").click()
        _until(page, lambda: page.evaluate(SEEN)["moves"] >= 1)
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert row.locator(".privati__azione").first.is_visible()
        assert seen["errors"] == []
    finally:
        context.close()


def test_the_businesses_selection_makes_room_and_closes_the_gap(browser, live_server, seeded):
    context, page, seen = _open(browser, f"{live_server.url}/it/entreprises/", 1440, "no-preference")
    try:
        _until(page, lambda: bool(_engine(seen)))
        page.evaluate(COUNT)
        boxes = page.locator("[data-aziende-area]")
        for index in range(3):
            boxes.nth(index).check()
        _until(page, lambda: page.evaluate(SEEN)["moves"] >= 3)
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        before = page.evaluate(SEEN)["moves"]
        page.locator("[data-aziende-chosen] button").first.click()
        _until(page, lambda: page.evaluate(SEEN)["moves"] > before)  # the chips that stay travel to their place
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert page.locator("[data-aziende-chosen] button").count() == 2
        assert seen["errors"] == []
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_the_questionnaire_s_next_question_is_composed_and_leaves_nothing(browser, live_server, seeded, ruleset, lang):
    context, page, seen = _open(browser, f"{live_server.url}/{lang}/orientation/", 1440, "no-preference")
    try:
        page.locator("form.wizard-intro__start [type='submit']").click()
        page.wait_for_url("**/session/**", wait_until="load")
        _until(page, lambda: bool(_engine(seen)))
        page.wait_for_load_state("networkidle")
        page.evaluate(COUNT)
        page.locator(".wizard__choice").first.click()
        page.locator(".wizard__actions button[value=answer]").click()
        _until(page, lambda: page.locator("#orientation-step").get_attribute("data-step") == "2")
        # the leaving question (one move), then the words, the choices one by one, the actions, the answer given
        choices = page.locator(".wizard__choice").count()
        _until(page, lambda: page.evaluate(SEEN)["moves"] >= 2 + choices)
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert page.locator(".wizard__answers--step .wizard__answers-item").count() == 1
        assert seen["errors"] == []
    finally:
        context.close()


@pytest.mark.parametrize("path", ["/it/parcours/", "/it/entreprises/"])
def test_under_reduced_motion_the_engine_is_never_fetched_and_nothing_moves(browser, live_server, seeded, path):
    context, page, seen = _open(browser, live_server.url + path, 1440, "reduce")
    try:
        page.wait_for_timeout(3500)  # well past the idle moment at which the engine is asked for
        assert _engine(seen) == [], "no engine under reduced motion"
        page.evaluate(COUNT)
        chips = page.locator("[data-filtro-chip]")
        total = page.locator("[data-filtro-item]:visible").count()
        chips.nth(2).click()
        assert chips.nth(2).get_attribute("aria-pressed") == "true"
        assert 0 < page.locator("[data-filtro-item]:visible").count() < total, "the same result, at once"
        assert page.evaluate(SEEN) == {"moves": 0, "ghosts": 0} and page.evaluate(LEFT) == NOTHING
        assert _engine(seen) == [] and seen["errors"] == []
    finally:
        context.close()


def test_the_home_and_a_tool_page_share_one_engine_file(browser, live_server, seeded):
    """The reuse of bundles: every chunk the door's stub leads to is a file the home had already loaded — the engine's
    chunk among them — so a visitor who came through the home fetches the stub alone."""
    context, page, seen = _open(browser, f"{live_server.url}/it/", 1440, "no-preference")
    try:
        home = {name for name in seen["scripts"] if name.startswith("chunk-")}
        seen["scripts"].clear()
        page.goto(f"{live_server.url}/it/parcours/", wait_until="networkidle")
        _until(page, lambda: bool(_engine(seen)))
        page.wait_for_load_state("networkidle")
        stub = seen["bodies"][_engine(seen)[0]]
        led_to = set(re.findall(r"chunk-[A-Z0-9]{8}[.]js", stub))
        assert led_to and led_to <= home, f"the stub leads to {sorted(led_to)}; the home had loaded {sorted(home)}"
        fresh = {name for name in seen["scripts"] if name.startswith("chunk-")} - home
        assert not any(name in stub for name in fresh), "nothing of the engine is fetched a second time"
        assert seen["errors"] == []
    finally:
        context.close()


# ---- ILE-7.5: the stepper's segment fills as a question is answered ------------------------------------------------

STEPPER = """() => { const done = [...document.querySelectorAll('.wizard__segment[data-state="done"]')].pop();
  return done ? done.getAnimations().map((a) => a.effect.getKeyframes().map((k) => k.clipPath)).flat() : null; }"""


def _answer_the_first_question(page, seen, wait_for_the_engine):
    page.locator("form.wizard-intro__start [type='submit']").click()
    page.wait_for_url("**/session/**", wait_until="load")
    if wait_for_the_engine:
        _until(page, lambda: bool(_engine(seen)))
    page.wait_for_load_state("networkidle")
    page.locator(".wizard__choice").first.click()
    page.locator(".wizard__actions button[value=answer]").click()


@pytest.mark.parametrize("lang, hidden", [("it", "inset(0px 100% 0px 0px)"), ("ar", "inset(0px 0px 0px 100%)")])
def test_the_stepper_s_segment_fills_from_the_reading_edge_and_leaves_nothing(
    browser, live_server, seeded, ruleset, lang, hidden
):
    """The owner's directive of 29 Nov 2026, 21:28 («indicatori di avanzamento»): going forwards, the segment of the
    question just answered is uncovered from the reading edge — the left on an Italian page, the right on an Arabic
    one — and, the move ended, carries no style and no animation."""
    context, page, seen = _open(browser, f"{live_server.url}/{lang}/orientation/", 1440, "no-preference")
    try:
        _answer_the_first_question(page, seen, wait_for_the_engine=True)
        frames = []

        def filling():
            frames.extend(page.evaluate(STEPPER) or [])
            return bool(frames)

        _until(page, filling)
        assert frames[0] == hidden, frames
        assert frames[-1] in ("inset(0px)", "inset(0px 0px 0px 0px)"), frames
        _until(page, lambda: page.evaluate(LEFT) == NOTHING)
        assert page.evaluate(STEPPER) == []
        assert seen["errors"] == []
    finally:
        context.close()


def test_under_reduced_motion_the_stepper_is_simply_at_its_new_state(browser, live_server, seeded, ruleset):
    context, page, seen = _open(browser, f"{live_server.url}/it/orientation/", 1440, "reduce")
    try:
        _answer_the_first_question(page, seen, wait_for_the_engine=False)
        _until(page, lambda: page.locator("#orientation-step").get_attribute("data-step") == "2")
        page.wait_for_timeout(400)
        assert page.evaluate(STEPPER) == [], "no animation on the segment"
        assert page.evaluate(LEFT) == NOTHING
        assert page.locator('.wizard__segment[data-state="done"]').count() == 1
        assert _engine(seen) == [], "the engine is never fetched under reduced motion"
        assert seen["errors"] == []
    finally:
        context.close()

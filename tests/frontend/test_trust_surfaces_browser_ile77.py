"""
ILE-7.7 — «la chiarezza» under the hand, in a real browser (the owner's directive of 30 Nov 2026, §4: «micro-interazioni
per ciascuna voce; animazioni Motion coordinate … I limiti legali devono rimanere immediatamente leggibili e non essere
nascosti dietro animazioni, hover o interazioni obbligatorie»; §6: «Non nascondere contenuti essenziali in attesa di
un'animazione. Preserva progressive enhancement, CSP, reduced motion, prestazioni e RTL»).

Held here (the words and the markup are held by apps/pages/tests/test_trust_surfaces_ile77.py):

  * AT REST — with scripts and without, at 1440 and at 390 px, in Italian and in Arabic, with the pathways gate closed
    and open: every statement of the two surfaces is painted whole inside its surface, at full opacity once the
    section has arrived, and the page does not scroll sideways;
  * UNDER A FINE POINTER the surface answers: the module marks the section live, the light follows the pointer (two
    custom properties, in pixels), ONE plate appears under the statement the hand reaches and is under the next one
    when the hand moves on; leaving the surface puts the plate and the light away — and the words never change their
    ink or their place;
  * UNDER REDUCED MOTION and UNDER A FINGER the module does nothing — no mark, no plate — and the statements stand.
"""

from __future__ import annotations

import datetime as dt

import pytest

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

DESKTOP = (1440, 900)
PHONE = (390, 844)

#: every statement, as painted: inside its surface, its opacity through its ancestors, not cut
AT_REST = """() => { const root = document.querySelector('[data-chiaro]'); if (!root) return null;
  return {live: root.hasAttribute('data-chiaro-live'), surfaces: root.querySelectorAll('[data-chiaro-faccia]').length,
    over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    rows: [...root.querySelectorAll('[data-chiaro-voce]')].map((row) => { const words = row.querySelector('.chiaro__testo');
      const s = row.closest('[data-chiaro-faccia]').getBoundingClientRect(); const r = words.getBoundingClientRect();
      let opacity = 1; for (let p = words; p && p !== document.body; p = p.parentElement) opacity *= parseFloat(getComputedStyle(p).opacity);
      const cs = getComputedStyle(words);
      return {inside: r.left >= s.left - 1 && r.right <= s.right + 1 && r.top >= s.top - 1 && r.bottom <= s.bottom + 1,
        opacity: Math.round(opacity * 100) / 100, cut: words.scrollWidth > words.clientWidth + 1, shown: cs.visibility === 'visible' && cs.display !== 'none',
        letters: words.innerText.trim().length, ink: cs.color, top: Math.round(r.top + scrollY), left: Math.round(r.left)}; })}; }"""

PLATE = """(n) => { const surface = document.querySelectorAll('[data-chiaro-faccia]')[n]; const plate = surface.querySelector('[data-chiaro-lastra]');
  const p = plate.getBoundingClientRect(); const cs = getComputedStyle(plate);
  return {opacity: parseFloat(cs.opacity), top: p.top, height: p.height, x: surface.style.getPropertyValue('--chiaro-x'), y: surface.style.getPropertyValue('--chiaro-y'),
    rows: [...surface.querySelectorAll('[data-chiaro-voce]')].map((row) => { const r = row.getBoundingClientRect(); return {top: r.top, height: r.height, x: r.left + r.width / 2, y: r.top + r.height / 2}; })}; }"""

UNDER = """([n, k]) => { const surface = document.querySelectorAll('[data-chiaro-faccia]')[n]; const plate = surface.querySelector('[data-chiaro-lastra]');
  const row = surface.querySelectorAll('[data-chiaro-voce]')[k]; if (!row) return false;
  const p = plate.getBoundingClientRect(); const r = row.getBoundingClientRect();
  return parseFloat(getComputedStyle(plate).opacity) > 0.99 && Math.abs(p.top - r.top) < 1.5 && Math.abs(p.height - r.height) < 1.5; }"""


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
def phase3_live(set_flag, monkeypatch):
    """Gate G3 open for the live server without freezegun (a frozen monotonic clock stalls Playwright)."""
    from core import clock, flags

    monkeypatch.setattr(clock, "now", lambda: dt.datetime(2026, 10, 3, 10, 0, tzinfo=dt.UTC))
    set_flag("phase3_public", True, enabled_from=dt.datetime(2026, 10, 2, tzinfo=dt.UTC))
    flags.invalidate()
    yield
    flags.invalidate()


def _open(browser, url, size, **context):
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1, **context)
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="networkidle")
    page.evaluate(
        "() => document.querySelector('[data-chiaro]').scrollIntoView({block: 'center', behavior: 'instant'})"
    ) if context.get("java_script_enabled", True) else None
    return ctx, page, errors


def _whole(state, where):
    assert state and state["surfaces"] >= 1 and len(state["rows"]) >= 3, (where, state)
    assert state["over"] <= 0, f"{where}: the page scrolls sideways by {state['over']} px"
    for row in state["rows"]:
        assert row["shown"] and row["inside"] and not row["cut"] and row["letters"] > 20, (where, row)
        assert row["opacity"] >= 0.99, f"{where}: a statement is not fully painted at rest ({row['opacity']})"


@pytest.mark.parametrize(
    ("lang", "size"), [("it", DESKTOP), ("it", PHONE), ("ar", DESKTOP), ("ar", PHONE)], ids=lambda v: str(v)
)
def test_at_rest_every_statement_is_painted_whole(browser, live_server, seeded, lang, size):
    ctx, page, errors = _open(browser, f"{live_server.url}/{lang}/", size)
    try:
        # the section arrives as it enters the screen: what is judged is the page a reader has in front of them
        page.wait_for_function(
            "() => [...document.querySelectorAll('[data-chiaro-voce]')].every((row) => parseFloat(getComputedStyle(row).opacity) > 0.99)",
            timeout=8000,
        )
        page.wait_for_timeout(300)
        _whole(page.evaluate(AT_REST), f"/{lang}/ {size[0]}")
        assert errors == []
    finally:
        ctx.close()


def test_with_the_pathways_gate_open_the_two_surfaces_stand_whole(browser, live_server, seeded, phase3_live):
    ctx, page, errors = _open(browser, f"{live_server.url}/it/", DESKTOP)
    try:
        page.wait_for_function(
            "() => [...document.querySelectorAll('[data-chiaro-voce]')].every((row) => parseFloat(getComputedStyle(row).opacity) > 0.99)",
            timeout=8000,
        )
        state = page.evaluate(AT_REST)
        _whole(state, "/it/ gate open")
        assert state["surfaces"] == 2 and len(state["rows"]) == 5, "what it does (2) and what it does not (3)"
        assert errors == []
    finally:
        ctx.close()


def test_without_scripts_the_statements_are_painted_whole(browser, live_server, seeded):
    ctx, page, _errors = _open(browser, f"{live_server.url}/it/", DESKTOP, java_script_enabled=False)
    try:
        state = page.evaluate(AT_REST)
        _whole(state, "/it/ without scripts")
        assert state["live"] is False
    finally:
        ctx.close()


def test_under_a_fine_pointer_one_plate_follows_the_hand_and_the_words_do_not_move(browser, live_server, seeded):
    ctx, page, errors = _open(browser, f"{live_server.url}/it/", DESKTOP)
    try:
        page.wait_for_function(
            "() => [...document.querySelectorAll('[data-chiaro-voce]')].every((row) => parseFloat(getComputedStyle(row).opacity) > 0.99)",
            timeout=8000,
        )
        page.wait_for_timeout(300)
        before = page.evaluate(AT_REST)
        assert before["live"] is True, "the module marks the section live under a fine pointer"
        last = before["surfaces"] - 1  # the surface that states the limits: three statements
        plate = page.evaluate(PLATE, last)
        assert plate["opacity"] == 0 and len(plate["rows"]) == 3, plate
        first, second = plate["rows"][0], plate["rows"][1]
        # the hand reaches the first statement: the plate appears under it, the light is where the pointer is
        page.mouse.move(first["x"] - 30, first["y"])
        page.mouse.move(first["x"], first["y"])
        page.wait_for_function(UNDER, arg=[last, 0], timeout=5000)
        lit = page.evaluate(PLATE, last)
        assert lit["x"].endswith("px") and lit["y"].endswith("px"), lit
        # … and moves on: the same plate is under the second statement
        page.mouse.move(second["x"], second["y"])
        page.wait_for_function(UNDER, arg=[last, 1], timeout=5000)
        assert page.evaluate("() => document.querySelectorAll('[data-chiaro-lastra]').length") == before["surfaces"]
        # the words kept their ink and their place under the hand
        during = page.evaluate(AT_REST)
        _whole(during, "/it/ under the pointer")
        assert [(r["ink"], r["top"], r["left"]) for r in during["rows"]] == [
            (r["ink"], r["top"], r["left"]) for r in before["rows"]
        ]
        # the hand leaves the surface: the plate and the light are put away
        page.mouse.move(DESKTOP[0] - 4, 4)
        page.wait_for_function(
            "(n) => { const s = document.querySelectorAll('[data-chiaro-faccia]')[n]; return parseFloat(getComputedStyle(s.querySelector('[data-chiaro-lastra]')).opacity) < 0.01 && !s.style.getPropertyValue('--chiaro-x'); }",
            arg=last,
            timeout=5000,
        )
        assert errors == []
    finally:
        ctx.close()


@pytest.mark.parametrize(
    ("size", "context"),
    [(DESKTOP, {"reduced_motion": "reduce"}), (PHONE, {"has_touch": True, "is_mobile": True})],
    ids=["reduced motion", "a finger"],
)
def test_under_reduced_motion_and_under_a_finger_the_module_does_nothing(browser, live_server, seeded, size, context):
    ctx, page, errors = _open(browser, f"{live_server.url}/it/", size, **context)
    try:
        page.wait_for_function(
            "() => [...document.querySelectorAll('[data-chiaro-voce]')].every((row) => parseFloat(getComputedStyle(row).opacity) > 0.99)",
            timeout=8000,
        )
        state = page.evaluate(AT_REST)
        _whole(state, f"/it/ {context}")
        assert state["live"] is False, "no mark: the surfaces are complete and still"
        last = state["surfaces"] - 1
        row = page.evaluate(PLATE, last)["rows"][0]
        if context.get("has_touch"):
            page.touchscreen.tap(row["x"], row["y"])
        else:
            page.mouse.move(row["x"], row["y"])
        page.wait_for_timeout(400)
        after = page.evaluate(PLATE, last)
        assert after["opacity"] == 0 and after["x"] == "", after
        _whole(page.evaluate(AT_REST), f"/it/ {context} after the gesture")
        assert errors == []
    finally:
        ctx.close()

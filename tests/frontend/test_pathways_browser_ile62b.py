"""
ILE-6.2B — «Area privati» in a browser (the owner's mandate of 28 Nov 2026; review corrections).

Chromium, gate G3 open through the clock: the end arrow of a linked category keeps its RTL mirroring while the pointer
rests on the row (the nudge moves the separate ``translate`` property, never ``transform``); from 64 rem the three
families stand side by side, under 64 rem one under the other; no family ends in a double rule; no overflow.
"""

from __future__ import annotations

import datetime as dt
import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]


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
def phase3(set_flag, monkeypatch):
    from core import clock, flags

    fixed = dt.datetime(2026, 10, 3, 10, 0, tzinfo=dt.UTC)
    monkeypatch.setattr(clock, "now", lambda: fixed)
    set_flag("phase3_public", True, enabled_from=dt.datetime(2026, 10, 2, tzinfo=dt.UTC))
    flags.invalidate()
    yield
    flags.invalidate()


def _open(browser, url, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1)
    page = context.new_page()
    page.goto(url, wait_until="load")
    return context, page


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_hover_nudge_keeps_the_arrow_s_mirroring(browser, live_server, seeded, phase3, lang):
    context, page = _open(browser, f"{live_server.url}/{lang}/parcours/", 1440)
    try:
        link = page.locator("section.privati a.privati__riga--link").first
        arrow = link.locator(".privati__vai")
        read = "e => { const c = getComputedStyle(e); return [c.transform, c.translate]; }"
        mirrored = "matrix(-1, 0, 0, 1, 0, 0)" if lang == "ar" else "none"
        assert arrow.evaluate(read)[0] == mirrored
        link.hover()
        page.wait_for_timeout(400)
        transform, translate = arrow.evaluate(read)
        assert transform == mirrored, "the hover must not replace the RTL mirroring"
        assert translate == ("-4px" if lang == "ar" else "4px")
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_families_side_by_side_from_64rem_stacked_below_no_double_rule_no_overflow(
    browser, live_server, seeded, phase3, lang
):
    for width in (1440, 1024, 768, 390):
        context, page = _open(browser, f"{live_server.url}/{lang}/parcours/", width)
        try:
            overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 0, (lang, width, overflow)
            tops = page.evaluate(
                "[...document.querySelectorAll('section.privati .privati__famiglia')]"
                ".map(e => Math.round(e.getBoundingClientRect().top))"
            )
            assert len(tops) == 3
            if width >= 1024:
                assert len(set(tops)) == 1, (width, tops)
            else:
                assert tops == sorted(set(tops)), (width, tops)
            # no row ends in a rule: the hairlines stand between rows only
            ends = page.evaluate(
                "[...document.querySelectorAll('section.privati .privati__voce')]"
                ".map(e => getComputedStyle(e).borderBlockEndWidth)"
            )
            assert set(ends) == {"0px"}, (width, set(ends))
        finally:
            context.close()

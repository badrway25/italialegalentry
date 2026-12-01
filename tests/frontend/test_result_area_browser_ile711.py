# ruff: noqa: F811 — pytest fixtures legitimately shadow the imported shared fixture names
"""
ILE-7.11 — in a real browser, the result's way to the Area privati: one press leads to /parcours/ with the family of
the result's subject selected by the page's own filter (the anchor is the page's; nothing new on that page), in a
left-to-right and in a right-to-left language, at a desktop's and at a phone's width, with no error in the console and
no page wider than its viewport. The link's legibility in every state is held by the result page's own guard
(tests/frontend/test_checklist_browser_ile78.py::test_the_new_controls_are_legible_in_every_state), which measures
every control of that page.
"""

from __future__ import annotations

import pytest

from tests.frontend.test_checklist_browser_ile78 import _result, browser, ruleset  # noqa: F401 — the module's fixtures

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

PRESSED = """() => document.querySelector('[data-filtro-chip][aria-pressed="true"]')"""
ARRIVED = """() => ({
  pressed: [...document.querySelectorAll('[data-filtro-chip]')].filter((c) => c.getAttribute('aria-pressed') === 'true').map((c) => c.dataset.filtroChip),
  shown: [...document.querySelectorAll('[data-filtro-group]')].filter((g) => g.checkVisibility()).map((g) => g.dataset.filtroGroup),
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
})"""


@pytest.mark.parametrize(("lang", "width"), [("it", 1440), ("ar", 1440), ("it", 390)])
def test_the_results_link_arrives_on_its_family_in_the_area(browser, live_server, seeded, ruleset, lang, width):
    context, page, errors = _result(browser, live_server.url, lang, width)
    try:
        link = page.locator("section[aria-labelledby='explanation-title'] .wizard-result__go a")
        assert link.count() == 1 and link.is_visible()
        box = link.bounding_box()
        assert box["height"] >= 44 and box["x"] >= 0 and box["x"] + box["width"] <= width, box
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        link.click()
        page.wait_for_url(f"**/{lang}/parcours/#privati-work", wait_until="load")
        page.wait_for_function(PRESSED)
        got = page.evaluate(ARRIVED)
        assert got["pressed"] == ["work"] and got["shown"] == ["work"], got
        assert got["over"] <= 0, got
        assert errors == []
    finally:
        context.close()

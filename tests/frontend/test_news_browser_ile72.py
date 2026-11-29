"""
ILE-7.2 — «Notizie»: the news as an editorial tool, in a browser (the owner's mandate of 29 Nov 2026, §14). Chromium,
Italian and Arabic: the index is found by a word (accents folded) and by a category chip, the count said, nothing found
offers the way back; keyboard alone reaches the field, the chips and the reset; the article builds «In questo articolo»
from its intertitles, marks the one being read, fills a progress line as the column is read, copies its link and says
so; no script leaves the plain list and the whole article; reduced motion removes the progress and moves nothing.
Articles are fixtures with neutral titles.
"""

from __future__ import annotations

import os
from datetime import timedelta

import pytest

from core import clock
from news.models import NewsCategory
from news.seeds import seed_categories

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

BODY = (
    "Intro de test.\n\n## Premier\n\n"
    + "Texte de test. " * 120
    + "\n\n## Second\n\n"
    + "Texte de test. " * 120
    + "\n\n## Troisième\n\n"
    + "Texte de test. " * 120
)
STATE = """() => ({
  tools: !document.querySelector('[data-filtro-tools]').hidden,
  shown: [...document.querySelectorAll('[data-filtro-item]')].filter((e) => !e.hidden).length,
  status: document.querySelector('[data-filtro-status]').hidden ? '' : document.querySelector('[data-filtro-status]').textContent,
  empty: !document.querySelector('[data-filtro-empty]').hidden,
  links: getComputedStyle(document.querySelector('.notizie__vie')).display,
  over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
})"""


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
def news(db):
    from cms.models import PublicationStatus
    from news.models import Article

    seed_categories()
    cats = list(NewsCategory.objects.all())[:2]
    for i in range(1, 5):
        Article.objects.create(
            slug=f"a{i}",
            category=cats[i % 2],
            title_fr=f"Article de test {i}" if i != 2 else "Étude de test",
            summary_fr="Résumé de test.",
            body_fr=BODY,
            status=PublicationStatus.PUBLISHED,
            published_at=clock.now() - timedelta(days=i),
        )
    return cats


@pytest.mark.parametrize(
    "lang,word,found", [("it", "article de test 3", 1), ("ar", "article de test 3", 1), ("fr", "etude", 1)]
)
@pytest.mark.parametrize("width", [390, 1440])
def test_the_index_is_found_by_a_word_and_a_category(browser, live_server, news, lang, word, found, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{live_server.url}/{lang}/actualites/", wait_until="networkidle")
        rest = page.evaluate(STATE)
        assert rest["tools"] and rest["shown"] == 4 and rest["status"] == "" and rest["links"] == "none", rest
        assert rest["over"] <= 0, rest
        page.locator("[data-filtro-chip]").nth(1).click()
        chip = page.evaluate(STATE)
        assert 0 < chip["shown"] < 4 and str(chip["shown"]) in chip["status"], chip
        page.locator("[data-filtro-chip='']").click()
        page.fill("[data-filtro-search]", word)
        said = page.evaluate(STATE)
        assert said["shown"] == found and str(found) in said["status"] and not said["empty"], said
        page.fill("[data-filtro-search]", "zzzzzz")
        none = page.evaluate(STATE)
        assert none["shown"] == 0 and none["empty"], none
        page.locator("[data-filtro-reset]").click()
        back = page.evaluate(STATE)
        assert back["shown"] == 4 and back["status"] == "" and not back["empty"], back
        assert page.evaluate("document.activeElement.hasAttribute('data-filtro-search')")
        assert not errors, errors
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_the_filter_is_reached_from_the_keyboard(browser, live_server, news, lang):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/{lang}/actualites/", wait_until="networkidle")
        page.focus("[data-filtro-search]")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.dataset.filtroChip === ''")
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        assert page.evaluate("document.activeElement.getAttribute('aria-pressed')") == "true"
        assert 0 < page.evaluate(STATE)["shown"] < 4
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
@pytest.mark.parametrize("width", [390, 1440])
def test_the_article_has_progress_contents_and_a_link_to_copy(browser, live_server, news, lang, width):
    context = browser.new_context(viewport={"width": width, "height": 900})
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=live_server.url)
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{live_server.url}/{lang}/actualites/a1/", wait_until="networkidle")
        nav = page.locator("[data-notizia-indice]")
        assert nav.is_visible() and page.locator(".notizia__indice-elenco a").count() == 3
        assert page.evaluate("document.querySelectorAll('[data-notizia-corpo] h2[id]').length") == 3
        if width < 1280:
            assert not page.locator(".notizia__indice-elenco").is_visible(), "a closed disclosure on a phone"
            page.locator(".notizia__indice-dettagli > summary").click()
        link = page.locator(".notizia__indice-elenco a").nth(1)
        link.click()
        page.wait_for_timeout(700)
        assert (
            page.evaluate(
                "document.querySelector('[data-notizia-corpo] h2:nth-of-type(2)').getBoundingClientRect().top"
            )
            < 700
        )
        if width >= 1280:
            page.wait_for_timeout(300)
            assert page.locator(".notizia__indice-elenco a[aria-current]").count() == 1
        # progress: nothing at the top of the column, the line is full at its end
        bar = "getComputedStyle(document.querySelector('.notizia__progresso span')).transform"
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        top = page.evaluate(f"new DOMMatrix({bar}).a")
        page.evaluate(
            "window.scrollTo(0, document.querySelector('.notizia__colonna').getBoundingClientRect().bottom + scrollY - innerHeight)"
        )
        page.wait_for_timeout(300)
        end = page.evaluate(f"new DOMMatrix({bar}).a")
        assert top < 0.05 and end > 0.9, (top, end)
        # the link is copied and said
        page.locator("[data-notizia-copia]").click()
        page.wait_for_function("document.querySelector('[data-notizia-esito]').textContent.trim() !== ''")
        assert page.evaluate("navigator.clipboard.readText()").endswith("/actualites/a1/")
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        assert not errors, errors
    finally:
        context.close()


def test_reduced_motion_shows_no_progress_and_hides_nothing(browser, live_server, news):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/actualites/a1/", wait_until="networkidle")
        assert page.evaluate("getComputedStyle(document.querySelector('.notizia__progresso span')).display") == "none"
        assert page.locator("[data-notizia-corpo]").is_visible() and page.locator("[data-notizia-indice]").is_visible()
    finally:
        context.close()


def test_without_script_the_list_and_the_article_are_whole(browser, live_server, news):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/actualites/", wait_until="networkidle")
        assert page.locator("[data-filtro-tools]").is_hidden() and page.locator(".notizie__vie").is_visible()
        assert page.locator("[data-filtro-item]:visible").count() == 4
        page.goto(f"{live_server.url}/it/actualites/a1/", wait_until="networkidle")
        assert page.locator("[data-notizia-indice]").is_hidden() and page.locator("[data-notizia-copia]").is_hidden()
        assert page.locator("[data-notizia-corpo] h2:visible").count() == 3
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["it", "ar"])
def test_after_qa_the_article_does_not_jump_and_its_category_is_a_touch_target(browser, live_server, news, lang):
    """QA P1-2 / P1-3: the contents' place is kept (no shift of the column once the script runs); the category link of
    the article is 44 px high under a coarse pointer."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    try:
        page = context.new_page()
        page.add_init_script(
            "window.__cls=0;new PerformanceObserver(l=>{for(const e of l.getEntries())"
            "if(!e.hadRecentInput)window.__cls+=e.value}).observe({type:'layout-shift',buffered:true});"
        )
        page.goto(f"{live_server.url}/{lang}/actualites/a1/", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert page.evaluate("window.__cls") < 0.01
        box = page.locator("a.notizia__categoria").first.bounding_box()
        assert box["height"] >= 44, box
    finally:
        context.close()

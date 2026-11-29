"""ILE-7.2 — «Notizie»: the news as an editorial tool (the owner's mandate of 29 Nov 2026, §14 and §16).

Server: the index and the article in four languages — the owner's statement character for character, the featured
record, the live filter's tools `hidden` (nothing else hidden), the chips only where they tell the truth, the dates
(«updated» only when it differs), the table of contents and the copy button `hidden` until the module runs, every link
answers, no forbidden formulation. Static: the module fetches nothing, stores nothing, writes no markup; the sheet uses
tokens and logical properties. Articles here are fixtures with neutral titles — nothing realistic is written.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils.html import strip_tags

from cms import forbidden
from core import clock
from news.models import NewsCategory

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[3]
STATEMENT = {
    "it": "Conoscere le regole per scegliere consapevolmente.",
    "fr": "Connaître les règles pour choisir en connaissance de cause.",
}
BODY = "Intro.\n\n## Premier\n\nTexte.\n\n## Second\n\nTexte."


def _main(html: str) -> str:
    return html.split("<main", 1)[1].split("</main>", 1)[0]


def _make(article_factory, count=3, categories=2):
    cats = list(NewsCategory.objects.all())[:categories]
    for i in range(1, count + 1):
        article_factory(
            f"Article de test {i}",
            slug=f"a{i}",
            category=cats[i % len(cats)],
            published_at=clock.now() - timedelta(days=i * 3),
        )


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_index_is_a_tool_in_four_languages(client, article_factory, lang):
    _make(article_factory, 4)
    response = client.get(f"/{lang}/actualites/")
    assert response.status_code == 200
    html = response.content.decode()
    main = _main(html)
    assert main.count("<h1") == 1
    assert 'class="notizie__enunciato"' in main
    if lang in STATEMENT:
        assert STATEMENT[lang] in main
    # the tools are the script's: hidden in the markup; the plain list and the category links are there without it
    assert re.search(r"<div class=\"filtro__strumenti notizie__strumenti\" data-filtro-tools hidden>", main)
    assert 'class="filter-bar"' in main
    assert main.count("data-filtro-item") == 4
    assert main.count("notizia--prima") == 1 and "notizia notizia--prima" in main
    assert main.index("notizia--prima") < main.index('data-filtro-keys="', main.index("notizia--prima") + 40)
    assert main.count("data-filtro-chip=") == 3, "Toutes + the two categories of the page"
    assert "<time datetime=" in main
    assert 'role="status" data-filtro-status' in main
    assert "js/dist/filtro.js" in html
    # nothing else is hidden by the markup but the tools, the count and the empty answer
    hidden = re.findall(r"<([a-z0-9]+)[^>]*\shidden[\s>]", main)
    assert len(hidden) == 3, hidden
    assert forbidden.scan(strip_tags(main)) == []
    for href in sorted(set(re.findall(r'href="(/[^"#]*)"', main))):
        if href.startswith(("/static/", "/media/")):
            continue
        assert client.get(href).status_code == 200, href


def test_the_chips_exist_only_where_they_tell_the_truth(client, article_factory, monkeypatch):
    _make(article_factory, 3, categories=1)
    main = _main(client.get("/fr/actualites/").content.decode())
    assert "data-filtro-chip=" not in main, "one category: no chip, the search remains"
    assert "data-filtro-search" in main
    from news import views

    monkeypatch.setattr(views, "PAGE_SIZE", 2)
    main = _main(client.get("/fr/actualites/").content.decode())
    assert "data-filtro-chip=" not in main, "more than one page: the links are the way through the archive"
    assert "La recherche porte sur les articles de cette page." in main
    assert 'class="filter-bar"' in main
    assert "notizia--prima" in main
    page2 = _main(client.get("/fr/actualites/?page=2").content.decode())
    assert "notizia--prima" not in page2, "the most recent article is on page one"


def test_a_category_page_keeps_the_links_and_no_chip(client, article_factory):
    _make(article_factory, 4)
    slug = NewsCategory.objects.first().slug
    main = _main(client.get(f"/fr/actualites/?categorie={slug}").content.decode())
    assert "data-filtro-chip=" not in main and 'class="filter-bar"' in main


def test_an_update_is_said_only_when_it_differs(client, article_factory):
    article_factory("Article de test 1", slug="a1", published_at=clock.now() - timedelta(days=5))
    article_factory(
        "Article de test 2",
        slug="a2",
        published_at=clock.now() - timedelta(days=4),
        last_updated=clock.now() - timedelta(days=4),
    )
    article_factory(
        "Article de test 3",
        slug="a3",
        published_at=clock.now() - timedelta(days=3),
        last_updated=clock.now(),
    )
    main = _main(client.get("/fr/actualites/").content.decode())
    assert main.count("Mis à jour le") == 1
    assert "Mis à jour le" not in _main(client.get("/fr/actualites/a1/").content.decode())
    assert "Mis à jour le" not in _main(client.get("/fr/actualites/a2/").content.decode())
    assert "Mis à jour le" in _main(client.get("/fr/actualites/a3/").content.decode())


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_article_reads_well(client, article_factory, lang):
    cats = list(NewsCategory.objects.all())
    rel = article_factory("Article lié", slug="lie", category=cats[0])
    art = article_factory("Article de test", slug="a1", body=BODY, last_updated=clock.now() + timedelta(days=2))
    art.related.add(rel)
    response = client.get(f"/{lang}/actualites/a1/")
    assert response.status_code == 200
    main = _main(response.content.decode())
    assert main.count("<h1") == 1
    assert 'class="notizia__progresso" aria-hidden="true"' in main
    assert "data-notizia-indice" in main and re.search(r"<nav[^>]*data-notizia-indice[^>]*\shidden>", main)
    assert "data-notizia-corpo" in main
    assert re.search(r"<button[^>]*data-notizia-copia[^>]*\shidden>", main)
    assert 'role="status" data-notizia-esito' in main
    assert "Article lié" in response.content.decode() and "related-articles" in response.content.decode()
    assert main.count("<h2>") == 2, "the intertitles are the body's; the table is built by the script"
    assert '<ol class="notizia__indice-elenco"></ol>' in main
    assert "js/dist/notizia.js" in response.content.decode()
    assert forbidden.scan(strip_tags(main)) == []
    for href in sorted(set(re.findall(r'href="(/[^"#]*)"', main))):
        if not href.startswith(("/static/", "/media/")):
            assert client.get(href).status_code == 200, href


def test_the_pages_are_right_with_gate_g3_open(client, article_factory, phase3_open):
    _make(article_factory, 3)
    html = client.get("/it/actualites/").content.decode()
    assert STATEMENT["it"] in html and "data-filtro-tools" in html
    assert client.get("/it/actualites/a1/").status_code == 200


def test_the_module_fetches_nothing_stores_nothing_writes_no_markup():
    source = (ROOT / "static/js/src/notizia.js").read_text(encoding="utf-8")
    code = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "localStorage", "sessionStorage", "document.cookie"):
        assert banned not in code, banned
    for banned in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        ".animate(",
        "requestAnimationFrame",
    ):
        assert banned not in code, banned
    assert "IntersectionObserver" in code and "navigator.clipboard" in code


def test_the_sheet_uses_tokens_and_logical_properties():
    css = (ROOT / "apps/news/static/news/notizie.css").read_text(encoding="utf-8")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert "text-transform" not in body and "clamp(" not in body
    assert not re.search(r"(?<![-\w])(margin|padding)-(left|right)\b|(?<![-\w])(left|right)\s*:", body)
    assert not re.search(r"font-size:\s*[\d.]+(px|rem|em)", body)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", body), "no literal colour"
    assert '@import url("../css/v5/_filtro.css")' in body
    assert "@supports (animation-timeline: scroll())" in body and "prefers-reduced-motion: no-preference" in body
    assert "border-inline-start" not in body, "no side-stripe"


def test_the_contents_place_is_kept_only_when_the_body_has_two_intertitles(client, article_factory):
    """After QA (CLS): the view says whether the script will build «Dans cet article»; the sheet keeps its place."""
    article_factory("Article de test", slug="a1", body=BODY)
    article_factory("Article de test bis", slug="a2", body="Intro.\n\n## Un seul\n\nTexte.")
    assert "notizia__telaio--con-indice" in client.get("/it/actualites/a1/").content.decode()
    assert "notizia__telaio--con-indice" not in client.get("/it/actualites/a2/").content.decode()
    css = (ROOT / "apps/news/static/news/notizie.css").read_text(encoding="utf-8")
    assert "@media (scripting: enabled)" in css, "the reserved place exists only where the script will run"
    assert "@media (pointer: coarse)" in css and "min-block-size: var(--hit-primary)" in css

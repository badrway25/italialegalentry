"""
Prescribed texts and legal pages are NEVER translated by the team: in Italian and in English they render in the
official French wording with ``lang="fr"`` (legal pages: official Italian with ``lang="it"``), and no catalogue can
translate them (gate G10, docs/LEGAL_AND_PUBLICATION_GATES.md).

V5.27 «ARABIC OWNER DECISION — FINAL» (5 Nov 2026; FINAL_DELIVERY_V2.md R7′; lane AR, under V5.20's strict rule — the old
expectation conflicts with the owner's decision, the new behaviour is implemented on purpose, the invariant is the same or
stronger): on /ar/ a COMPOSITIONAL prescribed text (C-UI) renders in a provisional professional Arabic kept beside the
registry (``cms.locked_renderings``), without a language attribute; a SUBSTANTIVE text (C-SUBST-FR) stands in French,
isolated, on its own page; an official name (C-OFFICIAL) stays as written. The French of the registry is untouched
(``tests/compliance/test_locked_content.py``) and no catalogue ever carries a prescribed text.

ILE-6.4 — the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali. Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.»): on /it/
and /en/ too a C-UI text renders in its provisional professional Italian or English (``cms.locked_renderings.IT`` /
``EN``), without a language attribute; every substantive, legal or official text keeps the French with ``lang="fr"``
there, as before, until its translation is validated.
"""

from __future__ import annotations

import html as html_module
import re

import pytest
from django.template import Context, Template
from django.utils import translation
from django.utils.translation import gettext

from cms import locked_content, locked_renderings

from .conftest import LANGS, TRANSLATED, region

pytestmark = [pytest.mark.compliance, pytest.mark.django_db]


def _locked(key: str) -> str:
    return html_module.escape(locked_content.text(key, "fr"))


def _element_with_text(page: str, text: str) -> str:
    """Opening tag of the element whose text starts with ``text`` (the element that carries ``lang``)."""
    match = re.search(r"<([a-z0-9]+)\b([^>]*)>\s*" + re.escape(text), page)
    assert match, f"locked text not rendered: {text[:60]}"
    return match.group(0)


@pytest.mark.parametrize("lang", ["it", "en"])
def test_locked_tag_renders_the_rendering_and_keeps_french_substance_with_a_lang_attribute(lang):
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.») — formerly
    # test_locked_tag_renders_french_with_a_lang_attribute, which held the companies title in French with lang="fr" on
    # /it/ and /en/. It holds now: the title (C-UI) is the page's own text, its rendering, with no lang attribute,
    # inline and as a block; a substantive text (the consent, C-SUBST-FR) is still the French with lang="fr", inline and
    # block
    rendered = html_module.escape(locked_renderings.rendering("p1.companies.title", lang))
    with translation.override(lang):
        inline = Template('{% locked "p1.companies.title" %}').render(Context())
        block = Template('{% locked "p1.companies.title" "h1" "page-header__title" %}').render(Context())
        consent = Template('{% locked "p1.companies.form.consent" %}').render(Context())
        consent_block = Template('{% locked "p1.companies.form.consent" "p" %}').render(Context())
    assert inline == rendered and rendered != _locked("p1.companies.title")
    assert block == f'<h1 class="page-header__title">{rendered}</h1>'
    assert consent == f'<span lang="fr">{_locked("p1.companies.form.consent")}</span>'
    assert consent_block == f'<p lang="fr">{_locked("p1.companies.form.consent")}</p>'


def test_locked_tag_renders_the_arabic_policy():
    """V5.27 / R7′: a compositional text in its provisional Arabic without a language attribute; a substantive text in
    French with ``lang="fr"`` (outside a request, as on its own page); the French source byte-identical in both cases."""
    with translation.override("ar"):
        inline = Template('{% locked "p1.companies.title" %}').render(Context())
        consent = Template('{% locked "p1.companies.form.consent" %}').render(Context())
    assert inline == locked_renderings.AR["p1.companies.title"]
    assert consent == f'<span lang="fr">{_locked("p1.companies.form.consent")}</span>'
    assert locked_content.text("p1.companies.title", "fr") == locked_content.LOCKED_TEXTS["fr"]["p1.companies.title"]


def test_locked_tag_needs_no_lang_attribute_in_french():
    with translation.override("fr"):
        assert Template('{% locked "p1.companies.title" %}').render(Context()) == _locked("p1.companies.title")


def test_registry_falls_back_to_french_without_an_official_version():
    """A language table may only hold officially transmitted texts; every other key falls back to French — in Arabic
    through the rendering policy (V5.27 / R7′): a compositional key answers its provisional rendering, every other key the
    French (outside a request, as on a block's own page)."""
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.»): the rendering policy,
    # formerly Arabic alone, answers Italian and English too — a key it renders answers the page's language and a value
    # that is not its French; every other key the French, «fr». Held more strictly than before: on /it/ and /en/ the
    # policy renders exactly the keys whose every text is C-UI (or an identifier / an official name), never one that
    # holds a substantive, legal or official text alone
    french = locked_content.LOCKED_TEXTS["fr"]
    for lang in TRANSLATED:
        table = locked_content.LOCKED_TEXTS.get(lang, {})
        assert set(table) <= set(french), lang
        for key in locked_content.keys():
            value, effective = locked_content.get(key, lang)
            if (
                lang in locked_renderings.RENDERED_LANGUAGES
                and key not in table
                and locked_renderings.resolve_value(key, french[key], lang) is not None
            ):
                assert effective == lang and value == locked_renderings.resolve_value(key, french[key], lang)[0]
                # «PROGRAMME» is the English word too (SAME_AS_FRENCH, tests/i18n/test_locked_renderings_v524.py)
                if (lang, key) != ("en", "p2.forum.programme.title"):
                    assert value != french[key], (lang, key)
                continue
            assert effective == (lang if key in table else "fr"), (lang, key)
            if key not in table:
                assert value == french[key]
    withheld = locked_renderings.NOT_RENDERED  # a rendering withheld with its reason keeps the French
    for lang in ("it", "en"):
        for key in locked_content.keys():
            kinds = {
                locked_renderings.treatment(subkey)
                for subkey, _text in locked_renderings.leaves()
                if subkey == key or subkey.startswith((f"{key}[", f"{key}."))
            }
            renders = "C-UI" in kinds and kinds <= {"C-UI", "C-OFFICIAL"} and (lang, key) not in withheld
            assert (locked_content.get(key, lang)[1] == lang) is renders, (lang, key, kinds)


@pytest.mark.parametrize("lang", TRANSLATED)
def test_no_catalogue_translates_a_locked_text(audit, lang):
    with translation.override(lang):
        for key, _normalised in audit.locked_strings():
            root = key.split("[", 1)[0]
            value = locked_content.LOCKED_TEXTS["fr"].get(root)
            if isinstance(value, str) and len(value) >= 25:
                assert gettext(value) == value, (lang, key)


@pytest.mark.parametrize("lang", ["it", "en"])
def test_companies_page_reads_the_prescribed_title_in_the_page_language(client, seeded, legal_published, lang):
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.») — formerly
    # test_companies_page_keeps_the_prescribed_french_wording (the h1 in French with lang="fr"). It holds now, as the
    # Arabic page does: the h1 is the title's Italian/English rendering without a lang attribute, the French title is
    # not on the page's main, the consent (substantive) stays French with lang="fr" on its own page, one h1
    page = client.get(f"/{lang}/entreprises/").content.decode()
    main = region(page, "main")
    title = _element_with_text(main, html_module.escape(locked_renderings.rendering("p1.companies.title", lang)))
    assert title.startswith("<h1") and 'lang="fr"' not in title
    assert _locked("p1.companies.title") not in main
    consent = _element_with_text(main, _locked("p1.companies.form.consent"))
    assert 'lang="fr"' in consent
    assert len(re.findall(r"<h1\b", page)) == 1


def test_arabic_companies_page_renders_the_title_and_keeps_the_consent_french(client, seeded, legal_published):
    """V5.27 / R7′: the prescribed title (compositional) in provisional Arabic as the page's h1, without a language
    attribute; the consent sentence (substantive) on its own page in French, isolated."""
    page = client.get("/ar/entreprises/").content.decode()
    main = region(page, "main")
    title = _element_with_text(main, html_module.escape(locked_renderings.AR["p1.companies.title"]))
    assert title.startswith("<h1") and 'lang="fr"' not in title
    assert _locked("p1.companies.title") not in main
    consent = _element_with_text(main, _locked("p1.companies.form.consent"))
    assert 'lang="fr"' in consent
    assert len(re.findall(r"<h1\b", page)) == 1


def test_companies_page_in_french_carries_no_fallback_marker(client, seeded):
    main = region(client.get("/fr/entreprises/").content.decode(), "main")
    assert 'lang="fr"' not in _element_with_text(main, _locked("p1.companies.title"))


@pytest.mark.parametrize("lang", ["it", "en"])
def test_forum_page_keeps_the_official_title_and_renders_the_subtitle(client, seeded, lang):
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.») — formerly
    # test_forum_page_keeps_the_prescribed_french_wording (title, subtitle and meta in French with lang="fr"). It holds
    # now, as the Arabic page does: the Forum's name (C-OFFICIAL) stays French with lang="fr"; the subtitle and the meta
    # line (C-UI) read their Italian/English rendering and their French is not on the page's main
    main = region(client.get(f"/{lang}/forum/").content.decode(), "main")
    # The breadcrumb repeats the event name (a proper noun); the prescribed header is what is checked here.
    main = re.sub(r'<nav class="breadcrumbs.*?</nav>', "", main, flags=re.S)
    assert 'lang="fr"' in _element_with_text(main, _locked("p2.forum.header.title")), lang
    for key in ("p2.forum.header.subtitle", "p2.forum.header.meta"):
        assert _locked(key) not in main, (lang, key)
        element = _element_with_text(main, html_module.escape(locked_renderings.rendering(key, lang)))
        assert 'lang="fr"' not in element, (lang, key)


def test_arabic_forum_page_keeps_the_official_title_and_renders_the_subtitle(client, seeded):
    """V5.27 / R7′: the Forum's name (official, C-OFFICIAL) stays in French, isolated; its subtitle and its meta line
    (compositional) read in provisional Arabic."""
    main = region(client.get("/ar/forum/").content.decode(), "main")
    main = re.sub(r'<nav class="breadcrumbs.*?</nav>', "", main, flags=re.S)
    assert 'lang="fr"' in _element_with_text(main, _locked("p2.forum.header.title"))
    for key in ("p2.forum.header.subtitle", "p2.forum.header.meta"):
        assert _locked(key) not in main, key
        assert html_module.escape(locked_renderings.AR[key]) in main, key


@pytest.mark.parametrize("lang", ["it", "en"])
def test_phase3_hero_renders_the_prescribed_subtitle_in_the_page_language(client, seeded, phase3_open, lang):
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.») — formerly
    # test_phase3_hero_keeps_the_prescribed_french_wording (the hero's promise in French with lang="fr"). It holds now,
    # as the Arabic home does: the promise (C-UI) is its Italian/English rendering without a lang attribute, and its
    # French is not on the page
    page = client.get(f"/{lang}/").content.decode()
    assert _locked("p3.hero.subtitle") not in page, lang
    element = _element_with_text(page, html_module.escape(locked_renderings.rendering("p3.hero.subtitle", lang)))
    assert 'lang="fr"' not in element, lang


def test_arabic_hero_renders_the_prescribed_subtitle(client, seeded, phase3_open):
    """V5.27 / R7′: the home's first screen reads Arabic — the hero's promise is a compositional text."""
    page = client.get("/ar/").content.decode()
    assert _locked("p3.hero.subtitle") not in page
    element = _element_with_text(page, html_module.escape(locked_renderings.AR["p3.hero.subtitle"]))
    assert 'lang="fr"' not in element


@pytest.mark.parametrize("lang", LANGS)
def test_official_legal_text_is_italian_in_every_language(client, seeded, legal_published, lang):
    page = client.get(f"/{lang}/privacy-policy/").content.decode()
    main = region(page, "main")
    assert re.search(r'<article class="container legal-page" lang="it">', main)
    assert "TESTO UFFICIALE DI PROVA" in main  # the official Italian body, verbatim, whatever the page language
    # The status line is interface text: it follows the page language.
    assert f'<p class="legal-page__meta" lang="{lang}">' in main

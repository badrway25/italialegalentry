"""
ILE-7.3 — fewer French passages on the Italian, English and Arabic pages (the owner's directive of 29 Nov 2026, 21:28:
«Continua a ridurre i passaggi francesi. Non considerare i 151 passaggi residui come uno stato definitivo. Distingui i
testi editoriali dai contenuti giuridici prescritti che richiedono validazione.»).

Measured on the 44 pages the navigation reaches with gate G3 open (the in-process probe of 29 Nov 2026): on /it/ 283
passages said in French, of which 228 prescribed substantive texts (C-SUBST-FR: they wait for their validation and are
NOT touched here), 2 official names (C-OFFICIAL: kept in the original) — and 53 that were interface or editorial words:

  * the home's four questions and the promoter's sentence: the prescribed list was read as ONE value, which comes back
    whole in French; each part now is read by its own sub-key, in the page's language where the registry's policy
    gives it one (pages.services.faq_entry);
  * «Questura», «Prefettura», «Sportello Unico per l'Immigrazione»: Italian words, said as French for want of a
    language of their own (pathways.services.authorities);
  * the glossary's «Source» line: the seed's citation of the implementation document, an editorial line the catalogue
    now says in the page's language (glossary.services.SOURCE_LABELS);
  * a word spelt alike in French and in the page's language («Institutions», «Orientation», «Visas» in English): the
    catalogue HOLDS it, so it is the page's own word (pages.services.editorial).

No prescribed text is reworded, rendered or moved by this increment: every C-SUBST-FR passage stands as before.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from django.utils import translation
from django.utils.translation import gettext_lazy as _

from cms import locked_content, locked_renderings

pytestmark = pytest.mark.django_db

SUBSTANTIVE = "faq_recruitment_agency"  # its answer is C-SUBST-FR: the French source stands until validated


def _home_questions(client, lang):
    page = BeautifulSoup(client.get(f"/{lang}/").content, "html.parser")
    block = page.select_one("[data-trust='faq']")
    assert block is not None
    return block


def _index_of(key):
    french, _lang = locked_content.get("p3.faq.items", "fr")
    return next(i for i, entry in enumerate(french) if entry["key"] == key)


# ---- the home's questions -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["it", "en"])
def test_the_home_s_questions_are_said_in_the_page_s_language(client, seeded, phase3_open, legal_published, lang):
    block = _home_questions(client, lang)
    entries = block.select("[data-faq]")
    assert len(entries) == 4
    for entry in entries:
        key = entry["data-faq"]
        index = _index_of(key)
        question = entry.select_one(".domanda__testo")
        answer = entry.select_one(".domanda__risposta")
        french_question = locked_content.get(f"p3.faq.items[{index}].question", "fr")[0]
        rendered = locked_renderings.rendering(f"p3.faq.items[{index}].question", lang)
        assert rendered and rendered != french_question
        assert " ".join(question.get_text().split()) == " ".join(str(rendered).split()), key
        assert not entry.has_attr("lang") and not question.has_attr("lang"), "the question is the page's own words"
        if key == SUBSTANTIVE:
            assert locked_renderings.treatment(f"p3.faq.items[{index}].answer") == locked_renderings.C_SUBST_FR
            assert answer["lang"] == "fr", "the substantive answer keeps its French source, said as French"
            french_answer = locked_content.get(f"p3.faq.items[{index}].answer", "fr")[0]
            assert " ".join(answer.get_text().split()) == " ".join(str(french_answer).split())
        else:
            assert not answer.has_attr("lang"), key
    assert len(block.select('[lang="fr"]')) == 1, "one French passage is left in the band: the substantive answer"


def test_the_french_home_is_unchanged_and_the_arabic_one_holds_no_french(client, seeded, phase3_open, legal_published):
    french = _home_questions(client, "fr")
    assert not french.select("[lang]"), "on the French page the prescribed words are the page's own"
    for entry in french.select("[data-faq]"):
        index = _index_of(entry["data-faq"])
        source = locked_content.get(f"p3.faq.items[{index}].question", "fr")[0]
        assert " ".join(entry.select_one(".domanda__testo").get_text().split()) == " ".join(
            source.split()
        )
    arabic = _home_questions(client, "ar")
    assert len(arabic.select("[data-faq]")) == 4 and not arabic.select('[lang="fr"]')


@pytest.mark.parametrize("lang", ["it", "en"])
def test_the_promoter_s_sentence_on_the_home_is_said_in_the_page_s_language(
    client, seeded, phase3_open, legal_published, lang
):
    page = BeautifulSoup(client.get(f"/{lang}/").content, "html.parser")
    sentence = page.select_one("p.colofone__testo[data-faq]")
    assert sentence is not None and not sentence.has_attr("lang")
    index = _index_of(sentence["data-faq"])
    rendered = locked_renderings.rendering(f"p3.faq.items[{index}].answer", lang)
    assert " ".join(sentence.get_text().split()) == " ".join(str(rendered).split())
    assert sentence.select("strong, b, em, mark, span"), "its two facts are still marked in the rendered sentence"


def test_an_entry_says_what_each_of_its_parts_needs():
    from pages import services

    with translation.override("it"):
        plain = services.faq_entry("faq_visas", "it")
        mixed = services.faq_entry(SUBSTANTIVE, "it")
    assert (plain["lang"], plain["question_lang"], plain["answer_lang"]) == ("", "", "")
    assert (mixed["lang"], mixed["question_lang"], mixed["answer_lang"]) == ("", "", "fr")
    with translation.override("fr"):
        source = services.faq_entry(SUBSTANTIVE, "fr")
    assert (source["lang"], source["question_lang"], source["answer_lang"]) == ("", "", "")
    assert services.faq_entry("not-a-key", "it") is None


# ---- the Italian offices ---------------------------------------------------------------------------------------------


def test_the_italian_offices_are_said_as_italian(seeded):
    from pathways import services
    from pathways.models import Pathway

    pathway = Pathway(
        authorities=[
            {"name": "Questura"},
            {"name": "Prefettura", "url": "https://example.org/"},
            {"name": "Sportello Unico per l’Immigrazione"},
            {"name": "représentations diplomatiques et consulaires italiennes"},
            {"name": "Un service nommé par un rédacteur"},
            {"name": "Questura", "lang": "fr"},
        ]
    )
    with translation.override("it"):
        rows = services.authorities(pathway, "it")
    langs = [row["lang"] for row in rows]
    assert langs[:3] == ["it", "it", "it"], "Italian words: no French attribute on an Italian page, lang=it elsewhere"
    assert langs[3] == "it", "the generic designation is said by the catalogue in the page's language"
    assert langs[4] == "fr", "an editor's own French label stays French"
    assert langs[5] == "fr", "an editor's explicit language still wins"
    assert rows[0]["name"] == "Questura" and rows[2]["name"] == "Sportello Unico per l’Immigrazione"


# ---- the glossary's source line --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lang, said",
    [
        ("fr", "Document d’implémentation Italy Legal Entry™ — 14 septembre 2026, §3.8.3"),
        ("it", "Documento di implementazione Italy Legal Entry™ — 14 settembre 2026, §3.8.3"),
        ("en", "Italy Legal Entry™ implementation document — 14 September 2026, §3.8.3"),
    ],
)
def test_the_seed_s_citation_is_said_in_the_page_s_language(lang, said):
    from glossary import seeds, services

    assert services.SEED_SOURCE_LABEL == seeds.LOCKED_SOURCE_LABEL, "the one citation the seed writes"
    entry = services.GlossaryEntry(
        None, "k", "Nulla osta", "it", "…", lang, False, "/", "N", seeds.LOCKED_SOURCE_LABEL, None
    )
    custom = services.GlossaryEntry(
        None, "k", "Nulla osta", "it", "…", lang, False, "/", "N", "Une note du rédacteur", None
    )
    with translation.override(lang):
        assert entry.source_text == said and entry.source_lang == ""
        assert custom.source_text == "Une note du rédacteur"
        assert custom.source_lang == ("" if lang == "fr" else "fr"), "an editor's own label keeps its language"


def test_the_arabic_citation_keeps_the_trademark_in_its_direction():
    from glossary import seeds, services

    entry = services.GlossaryEntry(
        None, "k", "Nulla osta", "it", "…", "ar", False, "/", "N", seeds.LOCKED_SOURCE_LABEL, None
    )
    with translation.override("ar"):
        assert "Italy Legal Entry™‎" in entry.source_text and entry.source_lang == ""


# ---- a word spelt alike is the page's own ----------------------------------------------------------------------------


def test_a_word_the_catalogue_holds_is_not_a_french_fallback():
    from pages import services

    alike = _("Institutions")
    with translation.override("en"):
        assert str(alike) == "Institutions"
        text = services.ui(alike)
        assert (str(text), text.lang) == ("Institutions", ""), "the English catalogue holds it: the page's own word"
        stray = services.editorial("Une phrase écrite par un rédacteur, sans entrée au catalogue.")
        assert stray.lang == "fr", "what the catalogue does not hold stays French"
    with translation.override("it"):
        assert services.ui(alike).lang == "" and str(services.ui(alike)) != "Institutions"
    with translation.override("fr"):
        assert services.ui(alike).lang == ""

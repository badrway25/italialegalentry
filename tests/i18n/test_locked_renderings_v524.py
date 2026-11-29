"""
The Arabic rendering policy of the prescribed texts (V5.27 «ARABIC OWNER DECISION — FINAL»; FINAL_DELIVERY_V2.md R7′,
§3.8 (a)–(g); lane AR, label v524-ar) — ``cms.locked_renderings`` beside ``cms.locked_content``:

* the registry's French is untouched by the policy: every key in French is the registry's value, the checksums hold
  (``tests/compliance/test_locked_content.py`` keeps the byte-identity; here the seam is proved not to alter a French read);
* the policy is TOTAL: every text of the registry has exactly one class; every C-UI text has its Arabic rendering; every
  C-SUBST-FR text has its source route(s) and its page name; no rendering is machine-shaped (Arabic script, Western digits,
  Arabic punctuation, the brand's run followed by LRM);
* the seam: on ``/ar/`` a C-UI key answers its rendering with ``effective = "ar"``; a C-SUBST-FR key answers the French
  (``"fr"``) on its own route and the pointer line (``"ar"``) elsewhere; C-OFFICIAL and C-SUBST-IT keys answer the French;
  Italian and English keep today's behaviour; a sub-key addresses one text of a compound value; a compound value whose parts
  must stay French on this page stays French whole;
* the tag: the caption before a substantive block on its own page, the pointer off it, the brand isolated in a rendering;
* the cuts the compositions make on a rendering rebuild it (the route's four stations, the Forum's eight clauses and nine
  actors);
* Phase 3: an Arabic rendering of a Phase 3 text never shows before gate G3 (the leak guard of
  ``tests/compliance/test_phase3_texts_not_leaked.py``, extended to the renderings);
* the dev board lists every key with its class and status; the three counts of the report;
* ILE-6.4, the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali. Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione. Non alterare testi prescritti senza rispettare il relativo processo di validazione.»): the
  same C-UI texts have a provisional professional Italian and English rendering (``IT``, ``EN``: the keys of ``AR``
  but the one withheld with its reason in ``NOT_RENDERED``, nothing outside C-UI, nothing a forbidden formulation, every rendering non-empty, none equal to its French unless listed with its reason, the
  numerals, the question marks, the brand and the Forum's names kept, the owner's area names); on /it/ and /en/ a
  C-UI key answers its rendering with the page's language as its effective language, and every other class keeps
  its behaviour of before: the French source, ``lang="fr"``, never hidden, never captioned, never pointed.
"""

from __future__ import annotations

import re
from html import unescape

import pytest
from django.template import Context, Template
from django.urls import reverse
from django.utils import translation

from cms import locked_content, locked_renderings, locked_split

ARABIC = re.compile(r"[؀-ۿ]")
ARABIC_INDIC_DIGITS = re.compile(r"[٠-٩۰-۹]")
LATIN_WORD = re.compile(r"[A-Za-zÀ-ÿ]{2,}")
LRM = "‎"
#: the rendered languages beside Arabic (ILE-6.4, the owner's decision of 29 Nov 2026)
IT_EN = ("it", "en")
#: a rendering equal to its French source, each with its reason (NOTES.md of ILE-6.4, «Values equal to the French
#: source») — nothing else may equal its French
SAME_AS_FRENCH = {
    ("it", "p1.companies.form.fields[4]"): "«E-mail» is the standard Italian form",
    ("it", "p2.forum.registration.fields[4]"): "«E-mail» is the standard Italian form",
    ("en", "p2.forum.programme.title"): "«PROGRAMME»: the British spelling coincides with the French",
    ("en", "p2.forum.registration.categories[0]"): "«Institution» is the same word in both languages",
}
#: the permanent Forum's official name (C-OFFICIAL, OFFICIAL_MSGIDS) and the Forum's proper name, kept as written
FORUM_NAMES = ("Forum Permanent Vénétie–Maroc", "Forum Vénétie–Maroc")


def _table(lang: str) -> dict[str, str]:
    return {"it": locked_renderings.IT, "en": locked_renderings.EN}[lang]


@pytest.fixture(autouse=True)
def _outside_a_request():
    """Every test starts outside a request (the French stands for a substantive key) unless it pins a route."""
    locked_renderings.set_route_for_tests(None)
    yield
    locked_renderings.set_route_for_tests(None)


# ---------------------------------------------------------------------------------------------
# the policy is total and well formed
# ---------------------------------------------------------------------------------------------
def test_every_text_of_the_registry_has_exactly_one_class():
    unknown = [subkey for subkey, _french in locked_renderings.leaves() if locked_renderings.treatment(subkey) is None]
    assert unknown == []
    for pattern, kind in locked_renderings.TREATMENT.items():
        assert kind in locked_renderings.TREATMENTS, pattern
    # every pattern names a text that exists (no stale row in the policy).
    # RESTATED under V5.20 for the owner's directive of 10 Nov 2026 on the Arabic FAQ (DL54-211): a row may class ONE text by its
    # sub-key (the FAQ's five informational answers) — that text must exist too, and the row must change its class
    patterns = {locked_renderings.pattern(subkey) for subkey, _french in locked_renderings.leaves()}
    patterns |= {
        locked_renderings.pattern(subkey) for subkey, _french in locked_renderings.leaves() if "[" not in subkey
    }
    subkeys = {subkey for subkey, _french in locked_renderings.leaves()}
    for key, kind in locked_renderings.TREATMENT.items():
        assert key in patterns or key in subkeys or key in locked_content.keys(), key  # noqa: SIM118
        if key in subkeys and key not in patterns:
            assert kind != locked_renderings.TREATMENT.get(locked_renderings.pattern(key)), key


def test_every_c_ui_text_has_its_rendering_and_nothing_else_has_one():
    c_ui = {subkey for subkey, _french in locked_renderings.leaves() if locked_renderings.treatment(subkey) == "C-UI"}
    assert c_ui - set(locked_renderings.AR) == set(), "a compositional text without its provisional Arabic"
    assert set(locked_renderings.AR) - c_ui == set(), "a rendering of a text that is not compositional"


@pytest.mark.parametrize("lang", IT_EN)
def test_every_c_ui_text_has_its_italian_and_english_rendering_and_nothing_else_has_one(lang):
    """ILE-6.4 (the owner's decision of 29 Nov 2026): the same keys as the Arabic, every one a C-UI text — a substantive,
    legal or official text has no rendering in either language (its translation waits for validation)."""
    table = _table(lang)
    withheld = [key for code, key in locked_renderings.NOT_RENDERED if code == lang]
    assert list(table) == [key for key in locked_renderings.AR if key not in withheld], lang
    assert all(locked_renderings.treatment(key) == "C-UI" for key in table), lang
    # a delivered rendering withheld (its reason in NOT_RENDERED) keeps today's behaviour: the French source, «fr»
    for key in withheld:
        assert key in locked_renderings.AR and locked_renderings.NOT_RENDERED[(lang, key)], key
        assert locked_content.get(key, lang) == (locked_content.get(key, "fr")[0], "fr"), key
    assert all(code in IT_EN for code, _key in locked_renderings.NOT_RENDERED)
    assert locked_renderings.RENDERINGS[lang] is table and lang in locked_renderings.RENDERED_LANGUAGES
    assert set(locked_renderings.RENDERED_LANGUAGES) == {"ar", "it", "en"}
    assert locked_renderings.SUBSTANTIVE_POLICY_LANGUAGE == "ar"


@pytest.mark.parametrize("lang", IT_EN)
def test_the_italian_and_english_renderings_are_well_formed(lang):
    table = _table(lang)
    for subkey, value in table.items():
        french = locked_content.get(subkey, "fr")[0]
        assert value and value.strip() == value, (lang, subkey)
        assert not ARABIC.search(value) and LRM not in value and "\r" not in value, (lang, subkey)
        assert "'" not in value and "  " not in value and "!" not in value, (lang, subkey)
        if (lang, subkey) in SAME_AS_FRENCH:
            assert value == french, (lang, subkey, "a listed exception that no longer holds")
        else:
            assert value != french, (lang, subkey)
        for number in re.findall(r"\d+", french):
            assert number in value, (lang, subkey, number)
        assert french.rstrip().endswith("?") == value.endswith("?"), (lang, subkey)
        assert french.count("Italy Legal Entry") == value.count("Italy Legal Entry"), (lang, subkey)
        for name in FORUM_NAMES:
            assert french.count(name) == value.count(name), (lang, subkey, name)
    for exception in SAME_AS_FRENCH:
        assert exception[1] in locked_renderings.AR, exception


def test_no_rendering_says_a_forbidden_public_formulation():
    """Every rendering, in every language, passes the public pages' scan (cms.forbidden: «Registered trademark», «®»,
    the recruitment wording …) — the reason the English «registered trademark» is withheld."""
    from cms.forbidden import scan

    for lang, table in locked_renderings.RENDERINGS.items():
        for key, value in table.items():
            assert not scan(value), (lang, key, scan(value))
    assert ("en", "p1.trademark.words_fr") in locked_renderings.NOT_RENDERED


def test_the_italian_area_names_are_the_owners():
    """The owner's vocabulary of 29 Nov 2026 for an area's NAME: «Privati» (not «Persone»), «Aziende» (not «Imprese»),
    «Chi siamo» (not «Progetto»); running prose keeps «persone» and «imprese» where the French says so."""
    it = locked_renderings.IT
    assert it["p3.entrances.person.title"] == "È UN PRIVATO?"
    assert it["p3.entrances.company.title"] == "SIETE UN’AZIENDA?"
    assert it["p2.forum.who.title"] == "CHI SIAMO"
    assert "AZIENDA" in it["p1.companies.title"]
    for key, value in it.items():
        if key.endswith((".title", ".button")):
            assert not re.search(r"PERSON[AE]|IMPRES[AE]", value.upper()), key
    assert locked_renderings.EN["p3.entrances.person.title"] == "ARE YOU AN INDIVIDUAL?"
    assert locked_renderings.EN["p2.forum.who.title"] == "ABOUT US"


def test_the_renderings_are_professional_arabic_not_machine_shaped():
    for subkey, arabic in locked_renderings.AR.items():
        french = locked_content.get(subkey, "fr")[0]
        assert arabic.strip() == arabic and arabic, subkey
        assert ARABIC.search(arabic), subkey
        assert not ARABIC_INDIC_DIGITS.search(arabic), subkey
        assert arabic != french, subkey
        # a Latin run inside the Arabic (the brand, a proper name, an Italian term) is followed by LRM when a clause ends
        for match in re.finditer(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ –™’'.-]*[A-Za-z™]", arabic):
            following = arabic[match.end() : match.end() + 1]
            assert following in ("", LRM, " ", "»", ")", "؟", "،", "؛", ":", "."), (subkey, match.group(0))
        # Western digits of the French kept (dates, times) and the French's own numerals present
        for number in re.findall(r"\d+", french):
            if number not in ("15", "18", "00"):  # «15h00–18h00» is written «15:00 … 18:00»
                assert number in arabic, (subkey, number)
        # a question keeps its question mark, in Arabic
        if french.rstrip().endswith("?"):
            assert arabic.rstrip().endswith("؟"), subkey


def test_every_substantive_french_text_has_its_source_route_and_its_page_name():
    for subkey, _french in locked_renderings.leaves():
        if locked_renderings.treatment(subkey) != "C-SUBST-FR":
            continue
        assert locked_renderings.source_routes(subkey), subkey
        with translation.override("ar"):
            assert locked_renderings.page_name(subkey), subkey
            line = locked_renderings.pointer_line(subkey)
            name = locked_renderings.page_name(subkey)
        assert ARABIC.search(line) and "%(" not in line, (subkey, line)
        assert ARABIC.search(name) and name in line, (subkey, name)


def test_the_source_routes_resolve():
    kwargs = {"pathways:detail": {"key": "salaried_work"}, "glossary:term": {"slug": "nulla_osta"}}
    for routes in locked_renderings.SOURCE_ROUTES.values():
        for name in routes:
            assert reverse(name, kwargs=kwargs.get(name)), name


def test_the_counts_of_the_report():
    counts = locked_renderings.counts()
    leaves = locked_renderings.leaves()
    assert sum(counts.values()) == len(leaves) + len(locked_renderings.OFFICIAL_MSGIDS)
    withheld = {code: sum(1 for c, _k in locked_renderings.NOT_RENDERED if c == code) for code in ("it", "en")}
    assert counts["C-UI"] == len(locked_renderings.AR)
    assert counts["C-UI"] == len(locked_renderings.IT) + withheld["it"] == len(locked_renderings.EN) + withheld["en"]
    # the register's figures, exactly (LOCKED_BLOCKS_REGISTER.md §2): a change of class is a decision and moves them.
    # RESTATED under V5.20 for the owner's directive of 10 Nov 2026 on the Arabic FAQ (DL54-211): five FAQ answers moved from
    # C-SUBST-FR to C-UI, the figures moved with them
    assert counts["C-UI"] == 144
    assert counts["C-SUBST-FR"] == 29  # 4 answers + 10 definitions + 8 descriptions + intro + 3 bodies + 3 consents
    assert counts["C-OFFICIAL"] == 17  # the trademark, the names, the 10 Italian terms, the Forum's titles, the address
    # the six legal courtesy keys, counted by their texts (titles, sections, paragraphs)
    legal_keys = {key for key in locked_content.keys() if locked_renderings.treatment(key) == "C-SUBST-IT"}  # noqa: SIM118
    assert len(legal_keys) == 6
    assert (
        counts["C-SUBST-IT"]
        == sum(1 for subkey, _ in leaves if subkey.split("[")[0].startswith(tuple(legal_keys)))
        == 59
    )


# ---------------------------------------------------------------------------------------------
# the registry's French is untouched; the seam
# ---------------------------------------------------------------------------------------------
def test_a_french_read_is_the_registry_whatever_the_policy_says():
    locked_renderings.set_route_for_tests("")
    for key in locked_content.keys():
        value, effective = locked_content.get(key, "fr")
        assert value == locked_content.LOCKED_TEXTS["fr"][key] and effective == "fr", key
    assert locked_content.checksums("fr") == {
        k: locked_content.checksum(v) for k, v in locked_content.LOCKED_TEXTS["fr"].items()
    }


@pytest.mark.parametrize("lang", ["it", "en"])
def test_italian_and_english_render_the_compositional_texts_and_keep_the_rest_french(lang):
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione. Non alterare testi
    # prescritti senza rispettare il relativo processo di validazione.») — formerly
    # test_italian_and_english_keep_todays_behaviour, which held every key below French on /it/ and /en/. It holds now:
    # a C-UI key (a title, a list of labels) answers its Italian/English rendering with the page's language as its
    # effective language; a C-SUBST-FR key answers its French source, «fr», on its own page, on another page and outside
    # a request, never hidden and never captioned; a compound value with a substantive part (the FAQ) stays French
    # whole; C-OFFICIAL and C-SUBST-IT keys answer the French; the registry's French is untouched — on every key held
    french = locked_content.LOCKED_TEXTS["fr"]
    table = _table(lang)
    for route in (None, "", "pages:home", "pages:antifraud", "faq:index"):
        locked_renderings.set_route_for_tests(route)
        for key in ("p3.hero.subtitle", "p3.antifraud.title", "p1.companies.title", "p2.forum.header.subtitle"):
            assert locked_content.get(key, lang) == (table[key], lang), (lang, route, key)
            text = locked_content.text(key, lang)
            assert text.lang == lang and text.fallback_lang == "", (lang, route, key)
        value, effective = locked_content.get("p1.companies.form.fields", lang)
        assert effective == lang and value == [table[f"p1.companies.form.fields[{i}]"] for i in range(14)]
        for key in ("p3.antifraud.body", "p1.companies.form.consent", "p3.persons.intro", "p3.faq.items[1].answer"):
            assert locked_content.get(key, lang) == (locked_content.get(key, "fr")[0], "fr"), (lang, route, key)
            assert locked_renderings.is_hidden(key, lang) is False, (lang, route, key)
            assert locked_renderings.caption_text(key, lang) == "", (lang, route, key)
            assert locked_renderings.menu_notice_allowed(key, lang) is True, (lang, route, key)
        assert locked_content.get("p3.faq.items", lang) == (french["p3.faq.items"], "fr"), (lang, route)
        for key in ("p1.trademark.mark", "p2.forum.header.title", "p3.hero.title", "legal.privacy.fr_courtesy"):
            assert locked_content.get(key, lang) == (french[key], "fr"), (lang, route, key)
        assert locked_content.get("p3.hero.subtitle", "fr") == (french["p3.hero.subtitle"], "fr")
    assert locked_content.checksums("fr") == {k: locked_content.checksum(v) for k, v in french.items()}


def test_a_compositional_key_answers_its_rendering_on_arabic():
    for key in ("p3.hero.subtitle", "p3.antifraud.title", "p3.entrances.person.title", "p1.companies.form.button"):
        value, effective = locked_content.get(key, "ar")
        assert value == locked_renderings.AR[key] and effective == "ar", key
    text = locked_content.text("p3.reserved.title", "ar")
    assert text == locked_renderings.AR["p3.reserved.title"] and text.lang == "ar" and text.fallback_lang == ""


def test_a_substantive_key_answers_the_french_on_its_page_and_the_pointer_elsewhere():
    key = "p3.antifraud.body"
    french = locked_content.LOCKED_TEXTS["fr"][key]
    # outside a request: the French
    assert locked_content.get(key, "ar") == (french, "fr")
    locked_renderings.set_route_for_tests("pages:antifraud")
    assert locked_content.get(key, "ar") == (french, "fr")
    assert locked_renderings.is_hidden(key, "ar") is False
    locked_renderings.set_route_for_tests("pages:home")
    with translation.override("ar"):
        value, effective = locked_content.get(key, "ar")
        assert effective == "ar" and value == locked_renderings.pointer_line(key)
        assert "احذروا الاحتيال" in value and not LATIN_WORD.search(value)
    assert locked_renderings.is_hidden(key, "ar") is True
    # the French and the Italian pages are not concerned
    assert locked_content.get(key, "fr") == (french, "fr")
    assert locked_content.get(key, "it") == (french, "fr")
    assert locked_content.get(key, "en") == (french, "fr")
    assert locked_renderings.is_hidden(key, "it") is False and locked_renderings.is_hidden(key, "en") is False


def test_an_official_name_and_a_legal_text_answer_the_french():
    locked_renderings.set_route_for_tests("pages:home")
    for key in ("p1.trademark.mark", "p2.forum.header.title", "p3.hero.title", "p1.email.public_contact"):
        assert locked_content.get(key, "ar") == (locked_content.LOCKED_TEXTS["fr"][key], "fr"), key
    for key in ("legal.privacy.fr_courtesy", "legal.courtesy_notice.fr"):
        assert locked_content.get(key, "ar") == (locked_content.LOCKED_TEXTS["fr"][key], "fr"), key


def test_a_sub_key_addresses_one_text_of_a_compound_value():
    french = locked_content.LOCKED_TEXTS["fr"]
    assert locked_content.get("p3.faq.items[0].question", "fr") == (french["p3.faq.items"][0]["question"], "fr")
    assert locked_content.get("p3.pilot.sequence[2]", "fr") == (french["p3.pilot.sequence"][2], "fr")
    assert locked_content.get("p3.persons.pathways[1].title", "ar") == (
        locked_renderings.AR["p3.persons.pathways[1].title"],
        "ar",
    )
    assert (
        locked_content.text("p1.companies.form.fields[0]", "ar") == locked_renderings.AR["p1.companies.form.fields[0]"]
    )
    locked_renderings.set_route_for_tests("pathways:detail")
    description = french["p3.persons.pathways"][0]["description"]
    assert locked_content.get("p3.persons.pathways[0].description", "ar") == (description, "fr")
    locked_renderings.set_route_for_tests("pathways:index")
    with translation.override("ar"):
        value, effective = locked_content.get("p3.persons.pathways[0].description", "ar")
    assert effective == "ar" and locked_renderings.AR["p3.persons.pathways[0].title"] in value
    for bad in (
        "p3.faq.items[99].question",
        "p3.faq.items[0].nothing",
        "p3.faq.items[x]",
        "p3.faq.items[0]]",
        "p9.nothing",
    ):
        with pytest.raises(locked_content.LockedContentMissing):
            locked_content.get(bad, "fr")


def test_a_compound_value_is_rebuilt_part_by_part_or_stays_french_whole():
    french = locked_content.LOCKED_TEXTS["fr"]
    # the pilot's sequence: eight compositional words → eight Arabic words
    value, effective = locked_content.get("p3.pilot.sequence", "ar")
    assert effective == "ar" and value == [locked_renderings.AR[f"p3.pilot.sequence[{i}]"] for i in range(8)]
    # the form's labels: fourteen
    value, effective = locked_content.get("p1.companies.form.fields", "ar")
    assert effective == "ar" and len(value) == 14 and all(ARABIC.search(label) for label in value)
    # the FAQ off its page: the questions in Arabic, the answers as pointer lines, the keys kept.
    # RESTATED under V5.20 for the owner's directive of 10 Nov 2026 on the Arabic FAQ (DL54-211): an informational answer reads
    # its rendering wherever it is quoted, a substantive one its pointer line — every answer held, not the first alone
    locked_renderings.set_route_for_tests("pages:home")
    with translation.override("ar"):
        value, effective = locked_content.get("p3.faq.items", "ar")
    assert effective == "ar" and [e["key"] for e in value] == [e["key"] for e in french["p3.faq.items"]]
    assert value[0]["question"] == locked_renderings.AR["p3.faq.items[0].question"]
    rendered = [i for i in range(len(value)) if locked_renderings.treatment(f"p3.faq.items[{i}].answer") == "C-UI"]
    assert rendered == [0, 2, 4, 6, 8], rendered
    for i, entry in enumerate(value):
        if i in rendered:
            assert entry["answer"] == locked_renderings.AR[f"p3.faq.items[{i}].answer"], i
        else:
            assert "الأسئلة الشائعة" in entry["answer"] and not LATIN_WORD.search(entry["answer"]), i
    # the FAQ on its own page: the substantive answers must stay French → the whole value stays French (the page
    # composes the parts)
    locked_renderings.set_route_for_tests("faq:index")
    assert locked_content.get("p3.faq.items", "ar") == (french["p3.faq.items"], "fr")
    # the glossary off its page: the Italian terms untouched, the definitions pointed; on its page: French whole
    locked_renderings.set_route_for_tests("pathways:detail")
    with translation.override("ar"):
        value, effective = locked_content.get("p3.glossary.terms", "ar")
    assert effective == "ar" and value[2]["term"] == french["p3.glossary.terms"][2]["term"]
    assert "مسرد المصطلحات" in value[2]["definition"]
    locked_renderings.set_route_for_tests("glossary:index")
    assert locked_content.get("p3.glossary.terms", "ar") == (french["p3.glossary.terms"], "fr")
    # the pathways' whole key, no longer deferred (V5.20: AR NOTES §4's contract «then DEFERRED_WHOLE loses its row»,
    # FINAL_DELIVERY_V2 §3.9 — every reader composes the parts by sub-key since CLOSING converted the home's): on the
    # home the titles read their provisional Arabic, the descriptions their pointer line, the identifiers untouched
    locked_renderings.set_route_for_tests("pages:home")
    assert not locked_renderings.DEFERRED_WHOLE
    with translation.override("ar"):
        value, effective = locked_content.get("p3.persons.pathways", "ar")
        pointer = locked_renderings.pointer_line("p3.persons.pathways[0].description")
    source = french["p3.persons.pathways"]
    assert effective == "ar" and len(value) == len(source) == 8
    assert all(v["key"] == s["key"] and v["title"] != s["title"] for v, s in zip(value, source, strict=True))
    assert value[0]["description"] == pointer and source[0]["description"] not in str(value)


@pytest.mark.parametrize("lang", IT_EN)
def test_a_compound_value_in_italian_and_english_is_rebuilt_or_stays_french_whole(lang):
    """ILE-6.4: a compound value made of C-UI texts reads its rendering whole; one with a substantive part stays French
    whole on /it/ and /en/ wherever it is quoted (no pointer line in either language) — the page reads the parts by
    sub-key; an official term never changes."""
    french = locked_content.LOCKED_TEXTS["fr"]
    table = _table(lang)
    for route in ("pages:home", "pathways:index", "glossary:index"):
        locked_renderings.set_route_for_tests(route)
        assert locked_content.get("p3.pilot.sequence", lang) == (
            [table[f"p3.pilot.sequence[{i}]"] for i in range(8)],
            lang,
        )
        assert locked_content.get("p2.forum.registration.categories", lang)[1] == lang
        for key in ("p3.persons.pathways", "p3.glossary.terms", "p3.faq.items"):
            assert locked_content.get(key, lang) == (french[key], "fr"), (lang, route, key)
        assert locked_content.get("p3.persons.pathways[1].title", lang) == (table["p3.persons.pathways[1].title"], lang)
        description = french["p3.persons.pathways"][1]["description"]
        assert locked_content.get("p3.persons.pathways[1].description", lang) == (description, "fr")
        assert locked_content.get("p3.faq.items[0].answer", lang) == (table["p3.faq.items[0].answer"], lang)
        assert locked_content.get("p3.glossary.terms[2].term", lang) == (french["p3.glossary.terms"][2]["term"], "fr")


def test_the_route_comes_from_the_request(client, seeded, phase3_open):
    """The seam reads the request's route: the anti-fraud page shows its own body in French (identified); the home shows
    the pointer line in its place."""
    own = client.get("/ar/attention-aux-fraudes/").content.decode()
    french = locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"]
    assert french.split(".")[0] in own
    home = client.get("/ar/").content.decode()
    assert french.split(".")[0] not in home
    with translation.override("ar"):
        pointer = locked_renderings.pointer_line("p3.antifraud.body")
    assert pointer in home
    # outside a request, the French stands again
    assert locked_content.get("p3.antifraud.body", "ar") == (french, "fr")


# ---------------------------------------------------------------------------------------------
# the tag
# ---------------------------------------------------------------------------------------------
def _render(source: str, lang: str) -> str:
    with translation.override(lang):
        return Template(source).render(Context())


def test_the_tag_renders_a_compositional_text_in_arabic_without_a_language_attribute():
    html = _render('{% locked "p3.entrances.person.title" %}', "ar")
    assert html == locked_renderings.AR["p3.entrances.person.title"]
    html = _render('{% locked "p3.entrances.person.title" "h2" "x" %}', "ar")
    assert html == f'<h2 class="x">{locked_renderings.AR["p3.entrances.person.title"]}</h2>'
    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione. Non alterare testi
    # prescritti senza rispettare il relativo processo di validazione.»): this line held the Italian page's French with
    # lang="fr"; it holds now that /it/ and /en/ read their own rendering, bare, and that a block form carries no lang
    # attribute either
    for lang in IT_EN:
        html = _render('{% locked "p3.entrances.person.title" %}', lang)
        assert html == _table(lang)["p3.entrances.person.title"] and "lang=" not in html, lang
        block = _render('{% locked "p3.entrances.person.title" "h2" "x" %}', lang)
        assert block == f'<h2 class="x">{_table(lang)["p3.entrances.person.title"]}</h2>', lang


def test_the_tag_isolates_the_brand_inside_an_arabic_rendering():
    html = _render('{% locked "p3.hero.body" %}', "ar")
    assert '<bdi dir="ltr">Italy Legal Entry‎</bdi>' in html
    html = _render('{% locked "p2.forum.who.body" "p" %}', "ar")
    assert '<bdi dir="ltr">Italy Legal Entry™‎</bdi>' in html


def test_the_tag_captions_a_substantive_block_on_its_own_page_and_points_elsewhere():
    locked_renderings.set_route_for_tests("pages:antifraud")
    html = _render('{% locked "p3.antifraud.body" "p" "protezione__testo" %}', "ar")
    assert html.startswith('<p class="t-label locked-caption" data-locked-caption="p3.antifraud.body">')
    assert "النص المصدر بالفرنسية" in html and 'lang="fr"' in html
    assert locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"][:40] in html
    # the inline form carries no caption, the French its language
    inline = _render('{% locked "p3.antifraud.body" %}', "ar")
    assert inline.startswith('<span lang="fr">') and "locked-caption" not in inline
    # the caption tag alone
    assert "locked-caption" in _render('{% locked_caption "p3.antifraud.body" %}', "ar")
    assert _render('{% locked_caption "p3.antifraud.title" %}', "ar") == ""
    assert _render('{% locked_caption "p3.antifraud.body" %}', "fr") == ""
    # off its page: the pointer, no caption, no French
    locked_renderings.set_route_for_tests("pages:home")
    html = _render('{% locked "p3.antifraud.body" "p" "protezione__testo" %}', "ar")
    assert "locked-caption" not in html and 'lang="fr"' not in html and not LATIN_WORD.search(html.split(">", 1)[1])
    assert _render('{% locked_is_hidden "p3.antifraud.body" %}', "ar") == "True"
    assert _render('{% locked_treatment "p3.antifraud.body" %}', "ar") == "C-SUBST-FR"
    assert _render('{% locked_treatment "p3.faq.items[0].question" %}', "ar") == "C-UI"


def test_a_french_or_italian_page_never_sees_a_caption():
    locked_renderings.set_route_for_tests("pages:antifraud")
    for lang in ("fr", "it", "en"):
        html = _render('{% locked "p3.antifraud.body" "p" %}', lang)
        assert "locked-caption" not in html
        assert locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"][:40] in html
    # ILE-6.4: off its page, on /it/ and /en/, the substantive body still shows its French, said in French — no pointer
    locked_renderings.set_route_for_tests("pages:home")
    for lang in IT_EN:
        html = _render('{% locked "p3.antifraud.body" "p" %}', lang)
        assert html.startswith('<p lang="fr">') and "locked-caption" not in html, lang
        assert locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"][:40] in html, lang
        assert _render('{% locked_is_hidden "p3.antifraud.body" %}', lang) == "False", lang


# ---------------------------------------------------------------------------------------------
# the cuts the compositions make on a rendering
# ---------------------------------------------------------------------------------------------
def test_the_route_sentence_cuts_into_its_four_stations_in_arabic():
    from pathways import services as pathways

    locked_renderings.set_route_for_tests("pages:home")
    cut = pathways.how_it_works("ar")
    assert cut is not None and len(cut.steps) == 4 and cut.lang == ""
    assert cut.text == locked_renderings.AR["p3.persons.how_it_works"]
    assert ARABIC.search(cut.caveat)


@pytest.mark.parametrize("lang", IT_EN)
def test_the_cuts_rebuild_the_italian_and_english_renderings(lang):
    """ILE-6.4: the route's four stations, the Forum's eight objectives and nine actors cut the Italian and the English
    as they cut the French and the Arabic — and the cut is the page's own text (no lang attribute)."""
    from forum.templatetags import forum_v2
    from pathways import services as pathways

    table = _table(lang)
    locked_renderings.set_route_for_tests("pages:home")
    cut = pathways.how_it_works(lang)
    assert cut is not None and len(cut.steps) == 4 and cut.lang == "" and cut.text == table["p3.persons.how_it_works"]
    clauses = locked_split.split(table["p2.forum.objectives.body"], ";")
    assert clauses is not None and len(clauses) == 8 and "".join(clauses) == table["p2.forum.objectives.body"]
    actors = forum_v2.actors(table["p2.forum.audience.body"])
    assert actors is not None and len(actors) == 9
    assert "".join(w + p for w, p in actors) == table["p2.forum.audience.body"]


def test_the_forum_objectives_cut_into_eight_clauses_and_the_audience_into_nine_actors_in_arabic():
    from forum.templatetags import forum_v2

    objectives = locked_renderings.AR["p2.forum.objectives.body"]
    clauses = locked_split.split(objectives, ";")
    assert clauses is not None and len(clauses) == 8 and "".join(clauses) == objectives
    audience = locked_renderings.AR["p2.forum.audience.body"]
    actors = forum_v2.actors(audience)
    assert actors is not None and len(actors) == 9
    assert "".join(w + p for w, p in actors) == audience
    # the French cuts are untouched
    objectives_fr = locked_content.LOCKED_TEXTS["fr"]["p2.forum.objectives.body"]
    assert len(locked_split.split(objectives_fr, ";")) == 8
    assert locked_split.split("a ; b ; c", ";") == ("a ; ", "b ; ", "c")
    assert locked_split.split("أ؛ ب؛ ج", ";") == ("أ؛ ", "ب؛ ", "ج")


# ---------------------------------------------------------------------------------------------
# Phase 3 — a rendering never leaks before the gate (the leak guard, extended to the Arabic)
# ---------------------------------------------------------------------------------------------
#: shorter renderings (a three-word title such as «التكوين في بلد المنشأ») are ordinary phrases of the team's own copy too —
#: the French guard ignores fragments under 28 characters for the same reason (test_phase3_texts_not_leaked.MIN_FRAGMENT)
MIN_FRAGMENT = 28


def _phase3_renderings(lang: str = "ar") -> list[tuple[str, str]]:
    out = []
    for subkey, arabic in locked_renderings.RENDERINGS[lang].items():
        if subkey.startswith("p3.") and len(arabic) >= MIN_FRAGMENT and subkey not in ("p3.reserved.button",):
            out.append((subkey, " ".join(arabic.split())))
    return out


def test_there_are_phase3_renderings_to_look_for():
    assert len(_phase3_renderings()) >= 20
    for lang in IT_EN:
        assert len(_phase3_renderings(lang)) >= 20, lang


def test_open_arabic_pages_show_no_phase3_rendering_while_the_gate_is_closed(client, seeded):
    from core.public_routes import ungated_paths

    offenders = {}
    for path in ungated_paths():
        response = client.get(f"/ar/{path}")
        if response.status_code != 200:
            continue
        text = " ".join(re.sub(r"<[^>]+>", " ", response.content.decode()).split())
        found = [subkey for subkey, arabic in _phase3_renderings() if arabic in text]
        if found:
            offenders[path] = found
    assert not offenders, offenders


@pytest.mark.parametrize("lang", IT_EN)
def test_open_italian_and_english_pages_show_no_phase3_rendering_while_the_gate_is_closed(client, seeded, lang):
    """ILE-6.4: the French guard (test_phase3_texts_not_leaked) looks for the French; on /it/ and /en/ a Phase 3 C-UI
    text now reads its rendering, so the guard looks for the rendering too."""
    from core.public_routes import ungated_paths

    offenders = {}
    for path in ungated_paths():
        response = client.get(f"/{lang}/{path}")
        if response.status_code != 200:
            continue
        text = " ".join(unescape(re.sub(r"<[^>]+>", " ", response.content.decode())).split())
        found = [subkey for subkey, rendered in _phase3_renderings(lang) if rendered in text]
        if found:
            offenders[path] = found
    assert not offenders, offenders


# ---------------------------------------------------------------------------------------------
# the dev board
# ---------------------------------------------------------------------------------------------
def test_the_board_lists_every_key_with_its_class_and_status():
    rows = locked_renderings.board_rows()
    assert len(rows) == len(locked_renderings.leaves()) + len(locked_renderings.OFFICIAL_MSGIDS)
    by_key = {row["key"]: row for row in rows}
    assert by_key["p3.hero.subtitle"]["treatment"] == "C-UI"
    assert by_key["p3.hero.subtitle"]["status"] == locked_renderings.STATUS_PROVISIONAL
    assert by_key["p3.hero.subtitle"]["rendered"] is True
    # RESTATED under V5.20 for the owner's directive of 10 Nov 2026 on the Arabic FAQ (DL54-211): the first answer is
    # informational now — a rendering, no source page —, the second the substantive example the row held
    assert by_key["p3.faq.items[1].answer"]["treatment"] == "C-SUBST-FR"
    assert by_key["p3.faq.items[1].answer"]["routes"] == "faq:index"
    assert by_key["p3.faq.items[0].answer"]["treatment"] == "C-UI" and by_key["p3.faq.items[0].answer"]["rendered"]
    assert by_key["p3.faq.items[0].answer"]["routes"] == ""
    assert by_key["legal.privacy.fr_courtesy.title"]["treatment"] == "C-SUBST-IT"
    assert by_key["p1.trademark.mark"]["treatment"] == "C-OFFICIAL"
    assert all(row["status"] != "UNCLASSIFIED" for row in rows)


def test_the_register_fragment_renders_its_counts():
    """The fragment renders wherever the preview's URLs are mounted or not (v524-ar-fix B1: a hyphenated key in
    `locked_counts.C-UI` raised TemplateSyntaxError and a 500 on /__design-v5/index/)."""
    from django.template.loader import render_to_string

    html = render_to_string(
        "dev/designpreview/_locked_keys.html",
        {"locked_rows": locked_renderings.board_rows(), "locked_counts": locked_renderings.template_counts()},
    )
    for kind, figure in locked_renderings.counts().items():
        assert f"<strong>{kind}</strong>" in html
        assert f"({figure})" in html

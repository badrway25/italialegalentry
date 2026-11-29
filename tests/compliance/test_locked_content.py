"""Content-lock tests: the prescribed texts must never drift (gate G0)."""

import json
from pathlib import Path

import pytest

from cms import locked_content

CHECKSUM_FILE = Path(__file__).resolve().parents[2] / "apps" / "cms" / "locked_content.sha256.json"

pytestmark = pytest.mark.compliance


def test_checksum_file_matches_registry():
    stored = json.loads(CHECKSUM_FILE.read_text(encoding="utf-8"))
    for lang, table in locked_content.LOCKED_TEXTS.items():
        assert lang in stored, f"missing checksum table for {lang}; run scripts/lock_content.py after review"
        current = locked_content.checksums(lang)
        assert current == stored[lang], (
            "Locked content changed. If this is an official update, regenerate checksums with "
            "scripts/lock_content.py and record the source in docs/CONTENT_SOURCE_MAP.md"
        )


def test_registry_keys_are_stable():
    expected_prefixes = ("p1.", "p2.", "p3.", "legal.")
    for key in locked_content.keys():
        assert key.startswith(expected_prefixes), key


@pytest.mark.parametrize(
    "key, expected",
    [
        ("p1.companies.title", "DE QUELS PROFILS PROFESSIONNELS VOTRE ENTREPRISE A-T-ELLE BESOIN ?"),
        ("p1.companies.form.button", "MANIFESTEZ VOTRE INTÉRÊT POUR LE PROJET"),
        ("p1.trademark.mark", "Italy Legal Entry™"),
        ("p1.email.public_contact", "contact@agamieuromed.org"),
        ("p2.forum.header.meta", "Rovigo — 2 octobre 2026 — Sala della Gran Guardia — 15h00–18h00"),
        ("p2.forum.registration.button_primary", "PARTICIPEZ AU FORUM"),
        ("p2.home.banner.button", "DÉCOUVREZ LE FORUM"),
        ("p3.hero.subtitle", "Le parcours régulier vers l’Italie, de l’orientation à l’intégration."),
        ("p3.reserved.button", "CONNEXION"),
    ],
)
def test_exact_prescribed_strings(key, expected):
    assert locked_content.text(key, "fr") == expected


def test_company_form_field_order_is_prescribed():
    fields = locked_content.get("p1.companies.form.fields", "fr")[0]
    assert fields[0] == "Raison sociale de l’entreprise"
    assert fields[3] == "Nom et fonction du référent"
    assert fields[-1] == "Notes (champ libre)"
    assert len(fields) == 14


def test_forum_categories_are_prescribed():
    cats = locked_content.get("p2.forum.registration.categories", "fr")[0]
    assert cats == [
        "Institution",
        "Entreprise",
        "Association professionnelle / Chambre de Commerce",
        "Université / Organisme de formation",
        "Professionnel",
        "Organisme du travail",
        "Représentation diplomatique ou consulaire",
        "Autre",
    ]


def test_fallback_to_french_for_other_languages():
    """Italian and English fall back to the French source; so does Arabic for a substantive block (outside a request, as on
    its own page) and for an official name — V5.27 (FINAL_DELIVERY_V2 R7′; lane AR, V5.20's rule): the anti-fraud TITLE, a
    compositional text, answers its provisional Arabic rendering on /ar/ since the owner's decision; the French of the
    registry is byte-identical in every case (``test_checksum_file_matches_registry``)."""
    from cms import locked_renderings

    # RESTATED for the owner's decision of 29 Nov 2026 («Correggi progressivamente il problema delle pagine che mostrano
    # testi francesi quando l'utente seleziona italiano, inglese o arabo. Predisponi traduzioni fedeli e professionali.
    # Distingui i normali testi editoriali dai contenuti giuridici che richiedono approvazione.»): Italian and English
    # held the anti-fraud TITLE in French; a compositional text now answers its Italian/English rendering in the page's
    # language, while the substantive BODY and the official mark still fall back to the French source, «fr» — outside a
    # request, on the body's own page and off it
    for lang in ("it", "en"):
        value, effective = locked_content.get("p3.antifraud.title", lang)
        assert effective == lang and value == locked_renderings.rendering("p3.antifraud.title", lang), lang
        assert value != "ATTENTION AUX FRAUDES", lang
        for route in (None, "pages:antifraud", "pages:home"):
            locked_renderings.set_route_for_tests(route)
            try:
                value, effective = locked_content.get("p3.antifraud.body", lang)
                assert effective == "fr" and value == locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"], lang
                assert locked_content.get("p1.trademark.mark", lang) == ("Italy Legal Entry™", "fr"), lang
            finally:
                locked_renderings.set_route_for_tests(None)
    value, effective = locked_content.get("p3.antifraud.body", "ar")
    assert effective == "fr" and value == locked_content.LOCKED_TEXTS["fr"]["p3.antifraud.body"]
    value, effective = locked_content.get("p1.trademark.mark", "ar")
    assert effective == "fr" and value == "Italy Legal Entry™"
    value, effective = locked_content.get("p3.antifraud.title", "ar")
    assert effective == "ar" and value == locked_renderings.AR["p3.antifraud.title"]
    assert locked_content.get("p3.antifraud.title", "fr") == ("ATTENTION AUX FRAUDES", "fr")


def test_the_arabic_policy_never_changes_the_registry():
    """V5.27 / R7′ (b): the renderings live beside the registry; LOCKED_TEXTS, the checksums and every French read are
    what they were — a sub-key read returns the registry's own text."""
    from cms import locked_renderings

    assert set(locked_content.LOCKED_TEXTS) == {"fr"}, "no language table was added by the policy"
    for subkey, french in locked_renderings.leaves():
        assert locked_content.get(subkey, "fr") == (french, "fr"), subkey
    stored = json.loads(CHECKSUM_FILE.read_text(encoding="utf-8"))
    assert locked_content.checksums("fr") == stored["fr"]


def test_no_registered_mark_in_locked_content():
    for key, value in locked_content.LOCKED_TEXTS["fr"].items():
        assert "®" not in locked_content.canonical(value), key


def test_cookie_policy_internal_note_is_not_in_registry():
    dump = locked_content.canonical(locked_content.LOCKED_TEXTS["fr"]["legal.cookies.fr_courtesy"])
    assert "Note opérationnelle" not in dump
    assert "Google Analytics" not in dump

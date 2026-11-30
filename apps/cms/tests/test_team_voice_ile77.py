"""
ILE-7.7 — the Italian voice says «tu» (the owner's directive of 30 Nov 2026, §8: «Continua a uniformare la voce
italiana, privilegiando il "tu" nei contenuti editoriali e nell'interfaccia, senza alterare le formulazioni giuridiche
che richiedono un registro differente»).

Held here:

  * the questionnaire's Italian team texts address the reader as «tu» — no «Lei» form is left in them — and the legal
    cautions they carry read character for character as before;
  * seven interface strings of the Italian catalogue;
  * the prescribed texts are NOT part of this pass: their Italian renderings keep the register they were given;
  * ``seed_team_translations`` brings a database of ANY earlier generation to the current wording — one seeded before
    ILE-7.5 («Area Persone», «Lei»), one refreshed by ILE-7.5 or 7.6 («Area privati», «Lei») — and never a text an
    editor changed.
"""

from __future__ import annotations

import re
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.utils import translation

from cms import team_translations as data

#: the reader's forms of the «Lei» register, as the team texts used them (and a few they never used)
FORMAL = re.compile(
    r"(?<![\w’'])(Lei|La invitiamo|Le consigliamo|Scelga|Risponda|Inserisca|Desidera|Diffidi|Verifichi|Consulti|"
    r"il suo|la sua|le sue|i suoi|del suo|della sua|alle sue|nel suo|potrà|dispone|intende|accoglierla)(?![\w’'])"
)
CAUTION = (
    "Questa prevalutazione ha carattere puramente informativo: ogni decisione spetta esclusivamente alle autorità "
    "competenti."
)


def _italian_texts() -> list[str]:
    texts = [data.EXPLANATION["it"]]
    texts += [row["it"] for row in data.PATHWAY_STEPS + data.FAQ_CATEGORIES + data.CHOICES + data.CHECKLIST_ITEMS]
    for row in data.QUESTIONS:
        texts += [row["it"]["text"], row["it"]["help"]]
    for row in data.OUTCOMES:
        texts += [row["it"]["title"], data.outcome_explanation(row, "it")]
    return [text for text in texts if text]


def test_the_questionnaire_s_italian_addresses_the_reader_as_tu():
    texts = _italian_texts()
    assert len(texts) > 50
    left = [(match.group(1), text[:70]) for text in texts for match in [FORMAL.search(text)] if match]
    assert left == [], left
    said = " ".join(texts)
    for now in (
        "del tuo progetto verso l’Italia",
        "Scegli la situazione che descrive meglio il tuo progetto",
        "potrai tornare indietro in qualsiasi momento",
        "Rispondi in base a ciò che sai oggi. In caso di dubbio scegli «Non lo so»",
        "Desideri ricevere informazioni sulla formazione prima della partenza",
        "In base alle tue risposte, il tuo progetto sembra corrispondere",
        "Le tue risposte non consentono di individuare un’unica famiglia di percorsi",
        "Diffida di chiunque prometta un risultato dietro pagamento",
        "che potrebbe accoglierti",
    ):
        assert now in said, now


def test_the_legal_cautions_inside_those_texts_read_as_before():
    said = " ".join(_italian_texts())
    # every outcome carries the caution, word for word; the fraud warning keeps its second sentence
    assert said.count(CAUTION) >= len(data.OUTCOMES)
    assert "le decisioni spettano unicamente alle autorità competenti." in said
    assert "non costituisce una valutazione del tuo profilo." in said, "only the possessive changed in this sentence"


def test_the_prescribed_texts_are_not_part_of_this_pass():
    renderings = (Path(settings.BASE_DIR) / "apps" / "cms" / "locked_renderings.py").read_text(encoding="utf-8")
    assert "Individui il percorso regolare più adatto alla sua situazione e scopra le tappe principali." in renderings
    assert "Consulti la " in renderings


@pytest.mark.parametrize(
    ("source", "italian"),
    [
        ("Vous", "Tu"),
        ("Votre espace", "La tua area"),
        ("Votre rôle", "Il tuo ruolo"),
        ("Enter a valid email address.", "Inserisci un indirizzo e-mail valido."),
        ("Saisissez le code", "Inserisci il codice"),
        ("Vos réponses", "Le tue risposte"),
    ],
)
def test_the_interface_says_tu(source, italian):
    with translation.override("it"):
        assert translation.gettext(source) == italian


def test_the_document_that_does_not_depend_on_the_person_says_so_in_tu():
    with translation.override("it"):
        said = translation.pgettext(
            "document requirement", "Délivré par le Sportello unico. Cette pièce ne dépend pas de vous."
        )
    assert said == "Rilasciato dallo Sportello unico. Questo documento non dipende da te."


def test_every_earlier_generation_of_a_wording_is_known():
    both = data.outcome_explanation(data.OUTCOMES[0], "it")
    earlier = data.previous_wordings("it", both)
    assert len(earlier) == 2, "the wording of ILE-7.5 and 7.6, then the first one"
    assert "nell’Area privati" in earlier[0] and "In base alle sue risposte, il suo progetto" in earlier[0]
    assert "nell’Area Persone" in earlier[1] and "In base alle sue risposte, il suo progetto" in earlier[1]
    assert data.previous_wording("it", both) == earlier[1]
    # a text only the second generation changed; one only the first changed; one neither changed
    assert data.previous_wordings("it", "Descrivere il tuo progetto di attività.") == [
        "Descrivere il suo progetto di attività."
    ]
    assert data.previous_wordings("it", "Consultare la presentazione nell’Area privati.") == [
        "Consultare la presentazione nell’Area Persone."
    ]
    assert data.previous_wordings("it", "Lavorare in Italia") == []
    assert data.previous_wordings("en", both) == [], "Italian only"


def _fields():
    """(model, pk, field, current text) for every Italian team text that had an earlier wording."""
    from orientation.models import ChecklistItemTranslation, OutcomeTranslation, QuestionTranslation

    out = []
    for model, names in (
        (QuestionTranslation, ("text", "help")),
        (OutcomeTranslation, ("explanation",)),
        (ChecklistItemTranslation, ("text",)),
    ):
        for row in model.objects.filter(language="it").order_by("pk"):
            for name in names:
                text = getattr(row, name)
                if data.previous_wordings("it", text):
                    out.append((model, row.pk, name, text))
    return out


@pytest.mark.django_db
@pytest.mark.parametrize("generation", [-1, 0], ids=["seeded before ILE-7.5", "refreshed by ILE-7.5"])
def test_the_seed_brings_a_database_of_any_earlier_generation_to_tu_and_spares_an_editor_s_text(generation):
    from orientation.seeds import seed_ruleset_v1

    seed_ruleset_v1()
    call_command("seed_team_translations", stdout=StringIO())
    fields = _fields()
    assert len(fields) >= 15, "questions, helps, outcomes and next steps"
    assert not any(FORMAL.search(text) for _model, _pk, _name, text in fields)
    # the state of an earlier database: the team's own words of that generation, word for word
    for model, pk, name, text in fields:
        model.objects.filter(pk=pk).update(**{name: data.previous_wordings("it", text)[generation]})
    # … except one text an editor rewrote
    edited = fields[0]
    rewritten = "Una domanda riscritta da un redattore, che dà del Lei a modo suo."
    edited[0].objects.filter(pk=edited[1]).update(**{edited[2]: rewritten})
    out = StringIO()
    call_command("seed_team_translations", stdout=out)
    brought = {(model, pk) for model, pk, name, _text in fields if (model, pk, name) != edited[:3]}
    assert "0 team translation row(s) created" in out.getvalue()
    assert f"{len(brought)} brought to the current wording" in out.getvalue(), out.getvalue()
    for model, pk, name, text in fields:
        now = getattr(model.objects.get(pk=pk), name)
        assert now == (rewritten if (model, pk, name) == edited[:3] else text), (model.__name__, name)
    # a second run changes nothing more
    again = StringIO()
    call_command("seed_team_translations", stdout=again)
    assert "brought to the current wording" not in again.getvalue()
    assert getattr(edited[0].objects.get(pk=edited[1]), edited[2]) == rewritten

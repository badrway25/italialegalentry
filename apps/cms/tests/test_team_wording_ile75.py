"""
ILE-7.5 — the questionnaire's Italian team texts name the individuals' space «Area privati» (the owner's mandate of
28 Nov 2026 §13), and ``seed_team_translations`` brings a row that still holds the team's earlier wording to the
current one — never a row an editor changed (``core.seeds``: «never overwrite editorial changes»).
"""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from cms import team_translations as data

pytestmark = pytest.mark.django_db


def test_the_italian_team_texts_say_area_privati_and_only_italian_changed():
    source = repr((data.OUTCOMES, data.CHECKLIST_ITEMS, data.EXPLANATION))
    assert "Area Persone" not in source and source.count("nell’Area privati") == 4
    assert "Individuals Area" in source and "فضاء الأفراد" in source, "the English and the Arabic names are unchanged"
    assert data.previous_wording("it", "Consultare la pagina del percorso nell’Area privati.") == (
        "Consultare la pagina del percorso nell’Area Persone."
    )
    assert data.previous_wording("it", "Una frase senza quel nome.") is None
    assert data.previous_wording("en", "Consult the pathway page in the Individuals Area.") is None


def _rows():
    from orientation.models import ChecklistItemTranslation, OutcomeTranslation

    return list(OutcomeTranslation.objects.filter(language="it", explanation__contains="Area ")) + list(
        ChecklistItemTranslation.objects.filter(language="it", text__contains="Area ")
    )


def _text(row):
    return row.explanation if hasattr(row, "explanation") else row.text


def _set(row, text):
    field = "explanation" if hasattr(row, "explanation") else "text"
    type(row).objects.filter(pk=row.pk).update(**{field: text})


def test_the_seed_brings_the_team_s_earlier_wording_to_the_current_one_and_spares_an_editor_s(db):
    from orientation.seeds import seed_ruleset_v1

    seed_ruleset_v1()
    call_command("seed_team_translations", stdout=StringIO())
    rows = _rows()
    assert len(rows) >= 3 and all("Area privati" in _text(row) and "Area Persone" not in _text(row) for row in rows)
    current = {(type(row).__name__, row.pk): _text(row) for row in rows}
    # the state of a database seeded before the wording changed: the team's earlier words, word for word
    # RESTATED for ILE-7.7 (the questionnaire's Italian says «tu»: a second generation of wordings). Was: the earlier
    # words rebuilt here by undoing the one replacement of ILE-7.5. Now: the earlier words as the module gives them —
    # the team's FIRST wording, «Area Persone» and «Lei» together, which is what such a database holds.
    for row in rows:
        first = data.previous_wording("it", _text(row))
        assert first and "nell’Area Persone" in first and "nell’Area privati" not in first
        _set(row, first)
    # … except one that an editor rewrote, and one that an editor took over (another source)
    edited, taken = rows[0], rows[1]
    _set(edited, "Un testo riscritto da un redattore, che nomina l’Area Persone a modo suo.")
    type(taken).objects.filter(pk=taken.pk).update(source="redazione")
    out = StringIO()
    call_command("seed_team_translations", stdout=out)
    assert "0 team translation row(s) created" in out.getvalue(), "nothing is created: the rows exist"
    assert f"{len(rows) - 2} brought to the current wording" in out.getvalue(), "the summary counts what it brought"
    for row in rows:
        row.refresh_from_db()
        key = (type(row).__name__, row.pk)
        if row.pk == edited.pk and type(row) is type(edited):
            assert _text(row) == "Un testo riscritto da un redattore, che nomina l’Area Persone a modo suo."
        elif row.pk == taken.pk and type(row) is type(taken):
            assert "Area Persone" in _text(row) and row.source == "redazione", "another source: never touched"
        else:
            assert _text(row) == current[key], "the team's own earlier wording, brought to the current one"
    # a second run changes nothing more
    before = [(type(row).__name__, row.pk, _text(row), row.updated_at) for row in _rows()]
    again = StringIO()
    call_command("seed_team_translations", stdout=again)
    assert [(type(row).__name__, row.pk, _text(row), row.updated_at) for row in _rows()] == before
    assert "brought to the current wording" not in again.getvalue()

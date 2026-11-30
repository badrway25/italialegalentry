"""
``manage.py seed_team_translations`` — the team's translation rows for the reference data the seeds create in French
only
(V5.24 §4–§5, the Arabic completeness audit's W2; lane AR): the pathway sheets' five generic stages, the orientation
questionnaire, the FAQ's general category — in Arabic, Italian and English (``cms.team_translations``).

Idempotent: one ``get_or_create`` per ``(master, language)``, defaults on creation only — a row an editor changed is
never
overwritten (``core.seeds``: «never overwrite editorial changes to non-locked fields»). ILE-7.5: a row that still holds
the team's own EARLIER wording, word for word, is brought to the current one (``team_translations.SUPERSEDED`` —
in Italian: «Area Persone» → «Area privati» (ILE-7.5), «Lei» → «tu» in the questionnaire (ILE-7.7)); nothing else is
ever updated. Registered as the seed
``cms.team_translations`` (order 99, after the masters' seeds), so ``seed_all`` — the preview's and the tests' — loads
it on
every environment.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from cms import team_translations as data
from cms.models import TranslationStatus


def _ensure(model, master, language: str, **fields) -> tuple[bool, bool]:
    """(created, brought to the current wording) for one ``(master, language)`` row."""
    row, created = model.objects.get_or_create(
        master=master,
        language=language,
        defaults={**fields, "status": TranslationStatus.PUBLISHED, "source": data.SOURCE},
    )
    return created, (not created and _refresh(row, language, fields))


def _refresh(row, language: str, fields: dict) -> bool:
    """ILE-7.5, ILE-7.7 — bring the team's OWN earlier wording, of any generation, to the current one
    (``cms.team_translations.SUPERSEDED``).

    Only a row that is still the team's (same ``source``) and still says, word for word, what the team wrote before
    the wording changed: an editor's change — any other text, or another source — is never overwritten."""
    if row.source != data.SOURCE:
        return False
    changed = []
    for name, wanted in fields.items():
        current = getattr(row, name)
        if wanted and current != wanted and current in data.previous_wordings(language, wanted):
            setattr(row, name, wanted)
            changed.append(name)
    if changed:
        row.save(update_fields=[*changed, "updated_at"])
    return bool(changed)


def seed() -> str:
    """Load the rows; returns a one-line summary («n created, m present», and how many rows were brought to the
    current wording when any was)."""
    from faq.models import FAQCategory, FAQCategoryTranslation
    from orientation.models import (
        ChecklistItem,
        ChecklistItemTranslation,
        Choice,
        ChoiceTranslation,
        Outcome,
        OutcomeTranslation,
        Question,
        QuestionTranslation,
    )
    from pathways.models import PathwayStep, PathwayStepTranslation

    created = present = refreshed = 0

    def count(result: tuple[bool, bool]) -> None:
        nonlocal created, present, refreshed
        made, brought = result
        created += int(made)
        present += int(not made)
        refreshed += int(brought)

    for row in data.PATHWAY_STEPS:
        for step in PathwayStep.objects.filter(order=row["order"], title_fr=row["fr"]):
            for language in data.LANGUAGES:
                count(_ensure(PathwayStepTranslation, step, language, title=row[language], text=""))
    for row in data.FAQ_CATEGORIES:
        for category in FAQCategory.objects.filter(slug=row["slug"]):
            for language in data.LANGUAGES:
                count(_ensure(FAQCategoryTranslation, category, language, name=row[language]))
    for row in data.QUESTIONS:
        for question in Question.objects.filter(key=row["key"]):
            for language in data.LANGUAGES:
                texts = row[language]
                count(_ensure(QuestionTranslation, question, language, text=texts["text"], help=texts["help"]))
    for row in data.CHOICES:
        for choice in Choice.objects.filter(question__key=row["question"], key=row["key"]):
            for language in data.LANGUAGES:
                count(_ensure(ChoiceTranslation, choice, language, label=row[language]))
    for row in data.OUTCOMES:
        for outcome in Outcome.objects.filter(pathway_key=row["pathway_key"]):
            for language in data.LANGUAGES:
                title = row[language]["title"]
                explanation = data.outcome_explanation(row, language)
                count(_ensure(OutcomeTranslation, outcome, language, title=title, explanation=explanation))
    for row in data.CHECKLIST_ITEMS:
        for item in ChecklistItem.objects.filter(text_fr=row["fr"]):
            for language in data.LANGUAGES:
                count(_ensure(ChecklistItemTranslation, item, language, text=row[language]))
    summary = f"{created} team translation row(s) created, {present} already present"
    return f"{summary}, {refreshed} brought to the current wording" if refreshed else summary


class Command(BaseCommand):
    help = "Load the team's it/en/ar translation rows for the seeded reference data (idempotent; V5.24 W2)."

    def handle(self, *args, **options):
        self.stdout.write(seed())

"""«Area privati» — the fourteen subjects a person may come to explore (ILE-6.2B, owner's mandate of 28 Nov 2026).

A category is a SUBJECT, not a sheet: it carries a key, its French label (the catalogue's source — it, en and ar live in
the catalogues), one icon of the registry (``core.icons``), its family and, where a real page already answers for it,
the URL name of that page. Nothing legal is stated here — no requirement, document, deadline or authority — and nothing
duplicates the eight prescribed pathways (``pathways.seeds``): when a subject grows into a sheet of its own, it grows
from this key. The tuple's order is the owner's order; ``families()`` regroups it, each family keeping that order.

One shared partial (templates/pathways/_categorie.html) draws these on both states of /parcours/. A destination is
resolved through ``core.links.public_url``: «never link to a page that answers 404» — while gate G3 is closed the
diplomas and the living pages answer 404, so every category is plain text; once it opens, those two become links.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils.translation import gettext, pgettext_lazy
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Family:
    key: str
    label: object  # a lazy French-source string


@dataclass(frozen=True)
class Category:
    key: str
    label: object  # a lazy French-source string
    icon: str  # an id of the registry (core.icons.SYMBOLS); never a twin of another category's icon
    family: str  # a Family.key
    destination: str = ""  # the URL name of the page that answers for the subject today, or ""
    pathway: str = ""  # the key of the prescribed pathway whose sheet answers for the subject (a link while it is live)


FAMILIES: tuple[Family, ...] = (
    Family("work", _("Travail et entreprise")),
    Family("study_family", _("Études, famille et visites")),
    Family("stay_life", _("Séjour et vie en Italie")),
)

#: the owner's order (1–14)
CATEGORIES: tuple[Category, ...] = (
    Category(
        "salaried_work_flows",
        _("Travail salarié et décret flux"),
        "briefcase-business",
        "work",
        pathway="salaried_work",
    ),
    Category("seasonal_work", pgettext_lazy("categorie", "Travail saisonnier"), "sprout", "work"),
    Category(
        "self_employment",
        _("Travail indépendant"),
        "store",
        "work",
        pathway="self_employment_entrepreneurship",
    ),
    Category(
        "study_and_training",
        _("Études et formation"),
        "university",
        "study_family",
        pathway="study_and_training_in_italy",
    ),
    Category("family_reunion", _("Regroupement familial"), "users", "study_family", pathway="family_reunification"),
    Category("tourism_and_visits", _("Tourisme et visites"), "map", "study_family"),
    Category("eu_blue_card", _("Carte bleue européenne"), "id-card", "work", pathway="skilled_work_eu_blue_card"),
    Category("digital_nomads", _("Nomades numériques"), "earth", "work"),
    Category("investment_and_business", _("Investissements et activités entrepreneuriales"), "building-2", "work"),
    Category("permits_and_renewals", _("Titres de séjour et renouvellements"), "stamp", "stay_life"),
    Category("citizenship", _("Citoyenneté"), "landmark", "stay_life"),
    Category(
        "recognition_of_qualifications",
        _("Reconnaissance des diplômes et des qualifications"),
        "file-badge",
        "study_family",
        "pathways:diplomas",
    ),
    Category("rejections_and_refusals", _("Rejets et refus"), "scale", "stay_life"),
    Category("living_and_settling", _("Vivre et s’intégrer en Italie"), "house", "stay_life", "living:index"),
)


def for_pathway(pathway_key: str) -> Category | None:
    """The subject whose prescribed pathway is `pathway_key`, or None (three pathways have no subject of their own:
    training in the country of origin, research, the other routes). ILE-7.11: the questionnaire's result leads to
    its subject's family in the Area privati — the link the categories already declare, read the other way."""
    return next((c for c in CATEGORIES if c.pathway and c.pathway == pathway_key), None)


def _url(category: Category, sheet_urls: dict[str, str]) -> str:
    """Where a category leads right now: its own page when that page is public, else the sheet of its prescribed
    pathway when that sheet is live (``sheet_urls``: the live sheets' addresses by key), else nothing — plain text."""
    from core.links import public_url

    if category.destination:
        return public_url(category.destination)
    return sheet_urls.get(category.pathway, "") if category.pathway else ""


def families(sheet_urls: dict[str, str] | None = None) -> list[dict]:
    """The families in their order, each with its categories (the owner's order kept) and the URL of each one that has a
    public destination right now — for the shared partial:
    ``[{key, label, items: [{key, label, icon, url, subject}]}]``.
    ``sheet_urls`` is ``{pathway key: address}`` of the sheets that are live (empty while gate G3 is closed).

    ILE-7.2 (the owner's mandate of 28 Nov 2026 §13: «each category must be able to grow towards … access to the
    orientation; a request for assistance»): ``subject`` is the subject of a message about the category to the site's
    one public address — the audience's name as on the contact page, then the category, in the page's language (this is
    called inside the request). No new recipient, no form."""
    sheet_urls = sheet_urls or {}
    audience = gettext("Particuliers")

    groups = []
    for family in FAMILIES:
        items = [
            {
                "key": c.key,
                "label": c.label,
                "icon": c.icon,
                "url": _url(c, sheet_urls),
                "subject": f"Italy Legal Entry — {audience} — {c.label}",
            }
            for c in CATEGORIES
            if c.family == family.key
        ]
        groups.append({"key": family.key, "label": family.label, "items": items})
    return groups

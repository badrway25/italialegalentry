"""The areas a collaboration proposal can be about (ILE-7.6; the owner's directive of 29 Nov 2026: «pages become useful,
interactive digital tools»). The two collaboration pages (/collaboration/institutions/ and
/collaboration/universites-formation/) draw them as a list of checkable rows — «compose your proposal» — beside a panel
that turns the chosen rows into a mail to the site's one address (static/js/src/aziende.js, the businesses' composer).

The rows NAME WHAT A PROPOSER OFFERS TO DISCUSS. They never present a course, a certificate or a service of Italy Legal
Entry, never a partner, never a result. Most strings are the owner's own, already in the catalogue: they are read from
where they live (pages.content, pathways.categories), never retyped, so they keep their reviewed translations.

Data only — no gate, no form, no URL: the form section of the page is untouched.
"""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

from pages import content
from pathways import categories

_LANES = dict(zip(("professional", "economic", "training"), content.COOPERATION_LANES, strict=True))
_PLACES = {"forum": content.COOPERATION_PLACES[0], "pilot": content.COOPERATION_PLACES[2]}


def _lane(key: str) -> dict:
    title, line, icon = _LANES[key]
    return {"key": key, "title": title, "line": line, "icon": icon}


def _place(key: str) -> dict:
    title, line, _url, icon = _PLACES[key]
    return {"key": key, "title": title, "line": line, "icon": icon}


#: an institution: six rows, a title and one line each, a glyph each (a register's glyphs are all or none)
INSTITUTION_AREAS: tuple[dict, ...] = (
    _lane("professional"),
    _lane("economic"),
    _lane("training"),
    _place("pilot"),
    _place("forum"),
    {
        "key": "exchange",
        "title": _("Échange institutionnel"),
        "line": _("Un premier échange avec l’équipe du projet."),
        "icon": "message-square-text",  # recorded meaning: a written message
    },
)

_RECOGNITION = next(item for item in categories.CATEGORIES if item.key == "recognition_of_qualifications")

#: a university or a training body: six rows, titles only, no glyph
UNIVERSITY_AREAS: tuple[dict, ...] = (
    {"key": "language", "title": _("Langue italienne"), "line": "", "icon": ""},
    {"key": "civic", "title": _("Éducation civique : droits et devoirs"), "line": "", "icon": ""},
    {"key": "culture", "title": _("Contexte culturel et intégration"), "line": "", "icon": ""},
    {"key": "vocational", "title": _("Formation professionnelle"), "line": "", "icon": ""},
    {"key": "titles", "title": _RECOGNITION.label, "line": "", "icon": ""},
    {"key": "training", "title": content.COOPERATION_LANES[2][0], "line": "", "icon": ""},
)

AREAS = {"institution": INSTITUTION_AREAS, "university": UNIVERSITY_AREAS}

#: the mail's subject names the audience with the page's existing label of it (pages.content.CONTACT_AUDIENCES)
AUDIENCE_LABELS = {
    "institution": _("Organismes et institutions"),
    "university": _("Universités et organismes de formation"),
}

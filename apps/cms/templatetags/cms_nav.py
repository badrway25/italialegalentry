"""
Navigation template tags (design system) — ``{% load cms_nav %}``.

{% main_menu as menu %}          → tree of NavItem for the header (location "main")
{% footer_menu as items %}       → flat list of NavItem for the footer navigation column
{% brand %}                      → the trademark wordmark, always from the locked registry

Menu rows come from ``cms.MenuItem`` (back-office editable). When no visible row exists for a
location, a static fallback structure is used so the site is navigable from day one. Items are
filtered by publication gates (``requires_gate``) and feature flags (``requires_flag``); items
whose URL name is not (yet) resolvable are hidden, so a menu never links to a missing route.

«Il portico» (docs/design-v5/V5_4_EXECUTION_PLAN.md §1.12, W2-C1): a section whose destination is one of
the four audiences' spaces is a DOOR. ``_portico()`` gives every door what its panel draws, from live
content only — nothing is written here: the door's locked gloss (the door card's own text), its CMS
children or, when it has none, the door card's two live task links, a second line under an entry only
where a short live sentence exists (shown whole, never cut), the door's audience glyph and photograph,
and the anti-fraud foot where the menu carries that page. The IA is the owner's D-U3: four doors, a
hairline, Forum, Projet; «Actualités» moves into the Projet panel.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from django import template
from django.db.utils import DatabaseError, ProgrammingError
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils import translation
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

from cms import locked_content, locked_renderings
from cms.models import MenuItem, MenuLocation
from core import flags, gates
from core.links import path_is_open, public_url

register = template.Library()


@dataclass
class NavItem:
    id: str
    label: str
    url: str = ""
    description: str = ""
    children: list[NavItem] = field(default_factory=list)
    new_tab: bool = False
    is_current: bool = False
    is_section: bool = False
    # «Il portico» (_portico below): what a panel draws. All of it is derived, never typed in.
    url_name: str = ""
    audience: str = ""  # person · company · institution · university — a door; "" for a plain panel
    icon: str = ""  # a door: its audience glyph (the sheet's row); a row (ILE-7.9): its glyph, before the URL's own
    gloss: str = ""  # the panel's lede: the door's locked gloss, or the section's own description
    gloss_lang: str = ""  # its lang attribute when it is not in the page's language
    description_message: object = None  # the gettext source of `description` (the static fallback), so the
    # plain panel's gloss can say in which language it is (an already-translated string cannot)
    photo: dict = field(default_factory=dict)
    foot_url: str = ""  # the anti-fraud page, drawn as the panel's one-line foot
    after_doors: bool = False  # the first item after the doors: the hairline stands before it
    notice: str = ""  # a door's own space's legal line («… ne délivre pas de visas …»): whole, in the panel's foot
    notice_lang: str = ""  # its lang attribute when the locked text is not yet in the page's language
    groups: list[NavGroup] = field(default_factory=list)  # ILE-7.9: what the panel draws, in its link groups
    #: ILE-7.9: the entry the panel's feature card leads to INSTEAD of a row (the individuals' questionnaire): the card
    #: carries its current-page mark (`_mark_current` runs after the panels are built, on this same object)
    feature_entry: NavItem | None = None
    space_label: str = ""  # ILE-7.9: the name of the panel's own space (its CMS child), the feature card's kicker


@dataclass
class NavGroup:
    """ILE-7.9 — one group of a panel's links: a small heading (or none) over its rows. Its entries are the section's
    own CMS children and the anchors `_facets()` derives from data the site already holds; never a link of its own."""

    id: str
    heading: str = ""
    entries: list[NavItem] = field(default_factory=list)


# ---------------------------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------------------------
_GATE_FUNCTIONS = {
    "phase3_public": gates.phase3_public,
    "virtual_forum": gates.virtual_forum_enabled,
    "forum_permanent_mode": gates.forum_permanent_mode,
    "forum_banner": gates.forum_banner_visible,
    "newsletter": gates.newsletter_enabled,
    "legal_pages": gates.legal_pages_available,
    "public_forms": lambda: gates.public_forms_enabled().open,
    "news_public": gates.news_public,
    "forum_public": gates.forum_public,
    "partners_public": gates.partners_public,
}


def gate_open(name: str) -> bool:
    """True when the named gate is open. Unknown names fall back to the feature-flag registry."""
    if not name:
        return True
    func = _GATE_FUNCTIONS.get(name)
    if func is not None:
        return bool(func())
    return flags.is_enabled(name)


def resolve_url(url_name: str, url: str = "") -> str:
    """Reverse ``url_name`` if possible; otherwise the manual ``url``; "" when nothing resolves — or when the
    destination is a registered route whose gate is closed (``core.links.path_is_open``): a menu row typed in the
    back-office never links to a page that answers 404, «Actualités» before its first article included (V5.12 §8)."""
    if url_name:
        try:
            resolved = reverse(url_name)
        except NoReverseMatch:
            return ""
    else:
        resolved = url or ""
    return resolved if resolved and path_is_open(resolved) else ""


# ---------------------------------------------------------------------------------------------
# Static fallback (French source strings; translated through .po files)
# ---------------------------------------------------------------------------------------------
# (label, url_name, requires_gate, description, children)
_FALLBACK_MAIN: tuple = (
    # ILE-7.0 (the owner's decision of 29 Nov 2026: «Persone → Privati; Imprese → Aziende; Progetto → Chi siamo», the
    # four languages; no URL changes): the two audiences' names and the project's, and — so that a door's panel is never
    # one lonely entry while gate G3 is closed — the destination that is public today beside the area itself (the
    # orientation questionnaire; the businesses' own area beside their needs). The contact page stays the project's
    # entry alone: listed under a door too, it would light that door on the contact page.
    (
        _("Particuliers"),
        "pathways:index",
        "",
        _("Orientation, parcours réguliers et préparation avant le départ."),
        (
            (_("Votre parcours"), "pathways:index", ""),
            (_("Questionnaire d’orientation"), "orientation:start", ""),
            (_("Diplômes et titres"), "pathways:diplomas", "phase3_public"),
            (_("Formation"), "pathways:training", "phase3_public"),
            (_("Vivre en Italie"), "living:index", "phase3_public"),
            (_("Attention aux fraudes"), "pages:antifraud", "phase3_public"),
            (_("FAQ"), "faq:index", "phase3_public"),
            (_("Glossaire"), "glossary:index", "phase3_public"),
        ),
    ),
    (
        _("Entreprises"),
        "ecosystem:companies",
        "",
        _("Faites connaître les métiers et les compétences dont votre entreprise a besoin."),
        (
            (_("Espace Entreprises"), "ecosystem:companies", ""),
            (_("Besoins professionnels"), "enquiries:company_needs", ""),
            (_("Projet pilote"), "ecosystem:pilot", "phase3_public"),
        ),
    ),
    # Institutions and Universités have no CMS children: their panels carry the door card's two live task
    # links (_DOOR_TASKS), so every door has a panel with the same anatomy (CD §7, «all or none»).
    (_("Institutions"), "ecosystem:institutions", "phase3_public", "", ()),
    (_("Universités & Formation"), "ecosystem:universities", "phase3_public", "", ()),
    (_("Forum Vénétie–Maroc"), "forum:index", "", "", ()),
    # D-U3: «Actualités» leaves the top row for the Projet panel, until it has a publishing cadence.
    (
        _("À propos"),  # «Chi siamo» — the short French form: the bar is one row with six items from 80 rem
        "pages:project",
        "",
        _("Le projet, son promoteur et son réseau."),
        (
            (_("Italy Legal Entry"), "pages:project", ""),
            (_("AGAMI"), "pages:agami", ""),
            (_("Réseau"), "pages:network", ""),
            (_("Coopération internationale"), "pages:cooperation", ""),
            (_("Actualités"), "news:index", "phase3_public"),
            (_("Contact"), "pages:contact", ""),
        ),
    ),
)

# ---------------------------------------------------------------------------------------------
# «Il portico» — the doors' panels (plan §1.12). Live content only.
# ---------------------------------------------------------------------------------------------
#: A section is a door when it leads to one of the four audiences' spaces (the home's four entrances).
_DOOR_ROUTES = {
    "pathways:index": "person",
    "ecosystem:companies": "company",
    "ecosystem:institutions": "institution",
    "ecosystem:universities": "university",
}
_DOOR_ICONS = {"person": "person", "company": "building", "institution": "institution", "university": "university"}
#: The door card's two live task links: the labels and destinations the door's own page already uses
#: (templates/ecosystem/institutions.html, universities.html). A door without CMS children carries them.
_DOOR_TASKS: dict[str, tuple] = {
    "institution": (
        (_("Proposer une collaboration institutionnelle"), "enquiries:institution_proposal"),
        (_("Le Forum Vénétie–Maroc"), "forum:index"),
    ),
    "university": (
        (_("Proposer un partenariat"), "enquiries:university_proposal"),
        (_("Formation : avant le départ et après l’arrivée"), "pathways:training"),
    ),
}
#: ILE-7.9 (the owner's directive of 30 Nov 2026, §2: «Riprogetta o migliora i mega menu esistenti senza duplicarne la
#: logica … raggruppamento intelligente dei collegamenti; icone coerenti; descrizioni sintetiche; immagini contestuali;
#: una card editoriale in evidenza … Il contenuto deve essere differenziato secondo la sezione»). The three panels the
#: owner names draw two groups each: anchors and cross-links into pages the menu already reaches (`_facets`, each from
#: data the site already holds, each only while its page is public), then the section's own CMS children — the door's
#: own space is not a row there: the lede's «Voir l'espace» or the feature card leads to it. url name of the section →
#: (the facets' heading, their kind, the children's heading). A section not listed keeps one group of its children.
_PANELS: dict[str, tuple] = {
    "pathways:index": (_("Explorer par objectif"), "finder", _("Outils")),
    "ecosystem:companies": (_("Domaines d’intervention"), "areas", _("Agir")),
    "pages:project": (_("Le projet"), "project", _("Le réseau")),
}
#: Under each of the Area privati's three families (the hero's explorer rows, pages.content.HERO_FINDER), one short line
#: that names what it holds — the families' own categories (pathways.categories), in a few words. Keyed by its anchor.
_FAMILY_LINES = {
    "privati-work": _("Salarié, saisonnier, indépendant, carte bleue UE"),
    "privati-study_family": _("Études, famille, visites, diplômes"),
    "privati-stay_life": _("Titres de séjour, citoyenneté, vie en Italie"),
}
#: The businesses' three groups of areas (ecosystem.services.company_area_groups): each drawn with the glyph of one of
#: its own areas (core.icons.COMPANY_AREA: the European Blue Card, the requirements checked, the staff's mobility).
_AREA_GROUP_ICONS = {"assunzione": "id-card", "conformita": "file-search", "formazione": "earth"}
#: The project page's chapters, in the page's order (templates/pages/partials/projet/_chi_siamo.html): the name its own
#: index gives each (pages.content.CHI_SIAMO_*, read in `_facets`), its anchor, a glyph of the registry — the people,
#: the competences listed, the mission's compass (the page's own), the values' balance (the page's register).
_PROJECT_CHAPTERS = (
    ("CHI_SIAMO_TITLE", "chi-siamo", "users"),
    ("CHI_SIAMO_COMPETENCES_TITLE", "chi-competenze", "list-checks"),
    ("CHI_SIAMO_INTENTS_LABEL", "chi-missione-visione", "compass"),
    ("CHI_SIAMO_VALUES_TITLE", "chi-valori", "scale"),
)
#: Each door's own audience photograph, in colour, in the V5 grade — the Image Art Director's recorded panel
#: crop of ASSET_USAGE_MATRIX rows 2–5 (Persona: the wide 4:5). static/img/portico/PROVENANCE.json holds the
#: licence, the author, the crop and the redaction of each file.
#: ILE-7.8 (the owner's directive of 30 Nov 2026, §4–§5 «Navbar e mega menu: immagini specifiche per ogni area …
#: coerenti con la destinazione»): the company door's frame is a hand on the lever of a bench press, in a light
#: workshop (Pexels 6654752) — the cellar hand of `chai-cuve-chene` said «wine», not «enterprises», and stays the
#: dormant door hero's. The person door's is two students seen from behind on their way to a campus (Pexels 5965524):
#: the library's reader sat at the foot of the card, under its words.
_DOOR_PHOTOS = {
    "person": "etudiantes-dos-campus-4x5",
    "company": "main-levier-presse-atelier-4x5",
    "institution": "table-en-seance-4x5",
    "university": "cours-tableau-dos-4x5",
}
#: Where a frame's subject stands when it is not its middle: the card's window then shows that part of the 4:5 file
#: (`object-position`, v5/_portico.css `.portico__photo--<focus>`). «alto»: the upper part.
_DOOR_FOCUS = {"company": "alto"}
#: The individuals' feature card and feature strip lead here (main_nav.html: `safe_url 'orientation:start'`).
_FEATURE_ROUTE = "orientation:start"
#: The phone's sheet draws the same file as a 16:7 strip — a third of its height: where the subject stands there
#: (`.nav-sheet__photo--<focus>`, v5/chrome.css). The lever's hand and the two students' heads are in the upper part;
#: framed on the middle the strip showed a sleeve, and backpacks under a cut head.
_STRIP_FOCUS = {"company": "alto", "person": "alto"}
#: ILE-7.9: the plain panel «Chi siamo» has its feature card too — an editorial frame of the menu's own family (Pexels
#: 6457480: hands over a laptop and documents, seen from above; no face). url name of the section → slug.
_SECTION_PHOTOS = {"pages:project": "mains-ordinateur-documents-4x5"}
#: The anti-fraud page is the panel's foot, not an entry (CD §7: «the anti-fraud entry as one line»).
_FOOT_ROUTE = "pages:antifraud"
#: A second line under an entry: the destination's own live sentence — as its page, or the door's page
#: beside the same link, already says it. Keyed (door audience, url name); "" = in any panel. Kinds:
#: "ui" a gettext string of that page · "ui-first" the first sentence of one · "locked" a locked text ·
#: "locked-first" the first sentence of one. Shown only when short (≤ _SECOND_LINE_MAX, whole, never cut)
#: and in the page's own language: a panel never mixes a French line into an Arabic list.
_SECOND_LINES: dict[tuple[str, str], tuple[str, object]] = {
    # the Personnes door: its own space's line is the panel's legal notice (below); its six entries stand as titles
    # alone, all alike (V5.18 stabilisation, P-4): «Diplômes et titres» and «Vivre en Italie» have no short live
    # sentence (their locked bodies run 268 and 245 characters, never cut), so Formation, FAQ and Glossaire no longer
    # carry one either — a panel half described read as half filled
    ("person", "pathways:index"): ("locked-first", "p3.persons.intro"),
    ("institution", "enquiries:institution_proposal"): (
        "ui",
        _("Présentez votre institution et votre proposition : chaque demande est lue par l’équipe du projet."),
    ),
    ("institution", "forum:index"): ("locked", "p2.forum.header.subtitle"),
    # the Entreprises door: the pilot's line from the companies' page's row of «Pour aller plus loin»; the needs form's
    # entry carries its title alone — its page's line («Signalez les besoins professionnels de votre entreprise.») is
    # the opening of the door's own locked gloss just above it, so the panel said it twice (V5.18 §2, B3)
    ("company", "ecosystem:pilot"): ("ui", _("Présentation du projet et de la séquence proposée.")),
    ("university", "enquiries:university_proposal"): (
        "ui",
        _("Présentez votre établissement et votre proposition : chaque demande est lue par l’équipe du projet."),
    ),
    ("university", "pathways:training"): ("ui", _("Deux temps d’un même parcours, dans l’Espace Personnes.")),
    ("", "news:index"): ("locked", "p3.news.body"),
    # the Projet panel: each page's own standfirst (apps/pages/content.py HERO_INTERIM «subtitle», reused by the
    # project page; templates/pages/network.html and contact.html `page_lead`)
    ("", "pages:project"): (
        "ui",
        _("Orientation, formation avant le départ et accompagnement, avec les acteurs compétents."),
    ),
    ("", "pages:agami"): ("ui", _("Le promoteur du projet")),  # the AGAMI page's first chapter head
    ("", "pages:network"): ("ui", _("Un projet construit avec les acteurs compétents, chacun dans son rôle.")),
    # ILE-7.1: the cooperation page's own standfirst (templates/pages/cooperation.html, the model's title)
    ("", "pages:cooperation"): ("ui", _("Trois dimensions, un même cadre : la mobilité régulière.")),
    ("", "pages:contact"): ("ui", _("Une adresse unique pour toutes les demandes relatives au projet.")),
    # ILE-7.9: the businesses' way to the contact page (its businesses' panel, #pubblici-entreprises) is said by that
    # panel's own title (pages.content.CONTACT_AUDIENCES); the Forum, listed in «Chi siamo», by its own subtitle
    ("company", "pages:contact"): ("ui", _("Votre entreprise recrute ou organise la mobilité de son personnel.")),
    ("", "forum:index"): ("locked", "p2.forum.header.subtitle"),
}
_SECOND_LINE_MAX = 160  # cms.MenuItem.description_fr's own limit: a line the back-office could have written

_FALLBACK_FOOTER: tuple = (
    (_("Personnes"), "pathways:index", ""),
    (_("Entreprises"), "ecosystem:companies", ""),
    (_("Institutions"), "ecosystem:institutions", "phase3_public"),
    (_("Universités & Formation"), "ecosystem:universities", "phase3_public"),
    (_("Forum Vénétie–Maroc"), "forum:index", ""),
    (_("Actualités"), "news:index", "phase3_public"),
    (_("Projet"), "pages:project", ""),
    (_("Contact"), "pages:contact", ""),
)


def _slug(prefix: str, index: int) -> str:
    return f"{prefix}-{index}"


#: A page linked from two panels belongs to ONE section, so the row carries one aria-current (V5.15 round 1, label
#: v515-c-improve1): the pilot is the project's (its breadcrumb is the project's, its head the mission's night band),
#: even though the Entreprises panel links it; Formation is the Personnes space's, even though the Universités panel
#: carries it as a task link. url name of the page → url name of its section.
_OWNER_SECTION = {
    "ecosystem:pilot": "pages:project",
    "pathways:training": "pathways:index",
    "pages:antifraud": "pathways:index",  # round 2 of W3 (m-6): the page's folio is «Espace Personnes»
}


def _owner_section(path: str) -> str:
    """The URL of the one section that owns ``path`` when the page is linked from several panels; "" otherwise."""
    for page, section in _OWNER_SECTION.items():
        try:
            if reverse(page) == path:
                return reverse(section)
        except NoReverseMatch:
            continue
    return ""


def _one_current(items: list[NavItem], path: str, lang: str) -> None:
    """A page that is a top-level item of the row is current there only (finishing round F1): on the Forum, the
    Institutions door — whose panel lists the Forum — carries neither the architrave nor aria-current."""
    top = {item.url for item in items if not item.is_section and item.url and item.is_current}
    for item in items:
        if not (item.is_section and any(child.is_current and child.url in top for child in item.children)):
            continue
        for child in item.children:
            child.is_current = child.is_current and child.url not in top
        own = bool(item.url) and item.url != f"/{lang}/" and path.startswith(item.url)
        item.is_current = own or any(child.is_current for child in item.children)


def _mark_current(item: NavItem, path: str, lang: str, owner: str = "") -> None:
    home = f"/{lang}/"
    if owner and item.url != owner:
        # another section's panel links the page: none of its rows is current
        for child in item.children:
            child.is_current = False
        item.is_current = False
        return
    if owner and item.url == owner:
        for child in item.children:
            child.is_current = bool(child.url) and child.url == path
        item.is_current = True
        return
    for child in item.children:
        child.is_current = bool(child.url) and child.url == path
    if item.url:
        if item.url == home:
            # A section whose own link is the home page is "current" only on the home page itself —
            # unless one of its children is the page being displayed.
            item.is_current = path == home or any(c.is_current for c in item.children)
        else:
            item.is_current = path == item.url or path.startswith(item.url) or any(c.is_current for c in item.children)
    else:
        item.is_current = any(c.is_current for c in item.children)


def _fallback_main() -> list[NavItem]:
    items: list[NavItem] = []
    for i, (label, url_name, gate, description, children) in enumerate(_FALLBACK_MAIN):
        if not gate_open(gate):
            continue
        url = resolve_url(url_name)
        kids = []
        for j, (c_label, c_url_name, c_gate) in enumerate(children):
            if not gate_open(c_gate):
                continue
            c_url = resolve_url(c_url_name)
            if c_url:
                kids.append(NavItem(id=_slug(f"nav-{i}", j), label=str(c_label), url=c_url, url_name=c_url_name))
        if not url and not kids:
            continue
        items.append(
            NavItem(
                id=_slug("nav", i),
                label=str(label),
                url=url,
                description=str(description),
                description_message=description,
                children=kids,
                is_section=bool(kids),
                url_name=url_name,
            )
        )
    return items


def _fallback_footer() -> list[NavItem]:
    items = []
    for i, (label, url_name, gate) in enumerate(_FALLBACK_FOOTER):
        if not gate_open(gate):
            continue
        url = resolve_url(url_name)
        if url:
            items.append(NavItem(id=_slug("footer-nav", i), label=str(label), url=url))
    return items


# ---------------------------------------------------------------------------------------------
# Database rows
# ---------------------------------------------------------------------------------------------
def _row_visible(row: MenuItem) -> bool:
    if not row.is_visible:
        return False
    if row.requires_flag and not flags.is_enabled(row.requires_flag):
        return False
    return gate_open(row.requires_gate)


def _rows(location: str) -> list[MenuItem]:
    try:
        return list(MenuItem.objects.filter(location=location).order_by("order", "id"))
    except (DatabaseError, ProgrammingError):  # pragma: no cover - before migrations
        return []


def _tree_from_rows(rows: list[MenuItem], lang: str, prefix: str) -> list[NavItem]:
    by_parent: dict[int | None, list[MenuItem]] = {}
    for row in rows:
        by_parent.setdefault(row.parent_id, []).append(row)
    items: list[NavItem] = []
    for row in by_parent.get(None, []):
        if not _row_visible(row):
            continue
        url = resolve_url(row.url_name, row.url)
        kids = []
        for child in by_parent.get(row.id, []):
            if not _row_visible(child):
                continue
            c_url = resolve_url(child.url_name, child.url)
            if c_url:
                kids.append(
                    NavItem(
                        id=f"{prefix}-{row.id}-{child.id}",
                        label=child.label(lang),
                        url=c_url,
                        description=child.description_fr,
                        new_tab=child.open_in_new_tab,
                        url_name=child.url_name,
                    )
                )
        if not url and not kids:
            continue
        items.append(
            NavItem(
                id=f"{prefix}-{row.id}",
                label=row.label(lang),
                url=url,
                description=row.description_fr,
                children=kids,
                new_tab=row.open_in_new_tab,
                is_section=bool(kids),
                url_name=row.url_name,
            )
        )
    return items


def build_menu(location: str, lang: str | None = None, path: str = "") -> list[NavItem]:
    """
    Public helper (also used by tests): menu tree for a location with gates applied.

    The whole tree is built under ``translation.override(lang)`` so that reversed URLs carry the
    same language prefix as the labels: a menu rendered in Italian must link to ``/it/…``.
    """
    lang = (lang or translation.get_language() or "fr").split("-")[0]
    with translation.override(lang):
        rows = _rows(location)
        if rows:
            items = _tree_from_rows(rows, lang, f"nav-{location}")
        elif location == MenuLocation.MAIN:
            items = _fallback_main()
        elif location in (MenuLocation.FOOTER_1, "footer_nav"):
            items = _fallback_footer()
        else:
            items = []
        if location == MenuLocation.MAIN:
            _portico(items, lang)
    if path:
        with translation.override(lang):
            owner = _owner_section(path)
        for item in items:
            _mark_current(item, path, lang, owner)
        _one_current(items, path, lang)
    return items


def _first_sentence(text: str) -> str:
    """The first sentence of a live text, kept whole: up to the first full stop followed by a space."""
    text = " ".join(str(text or "").split())
    for index, char in enumerate(text):
        if char in ".!?" and (index + 1 == len(text) or text[index + 1] == " "):
            return text[: index + 1]
    return text


def _live_line(kind: str, source, lang: str, phase3: bool) -> tuple[str, str]:
    """(text, lang attribute) of a live sentence; ("", "") when it does not exist in a usable form."""
    from pages import services as page_services  # pages imports cms: imported here, not at module load

    if kind.startswith("locked"):
        if str(source).startswith("p3.") and not phase3:
            return "", ""  # a Phase 3 prescribed text never shows before gate G3
        text = page_services.locked(str(source), lang)
    else:
        text = page_services.ui(source)
    value = str(text.value or "")
    if kind.endswith("-first"):
        value = _first_sentence(value)
    return value, text.lang


def _listed(words: list[str], lang: str) -> str:
    """Short names as one line: commas, the Arabic comma on an Arabic page."""
    return ("، " if lang == "ar" else ", ").join(words)


def _photo(slug: str, focus: str = "", strip_focus: str = "") -> dict:
    if not slug:
        return {}
    small, large = static(f"img/portico/{slug}-640.webp"), static(f"img/portico/{slug}-960.webp")
    # ILE-7.8 (the owner's directive of 30 Nov 2026, §1: «le immagini previste nella navigazione superiore non vengono
    # visualizzate … Identifica la causa effettiva … Correggi il problema alla radice»). THE CAUSE: the template draws a
    # panel's photograph only from a frame of the menu's own (`menu_only`, V5.15 §2 «do not repeat the same image»: the
    # four frames were then also the home's door tiles) — and nothing ever set that key, so no photograph was drawn in
    # any panel or in the sheet, with the files, the sheet's rules and the script's loading policy all in place. Since
    # ILE-7.0 the home's hero is the brand hero and draws none of these four: they ARE the menu's own frames.
    return {
        "src": small,
        "srcset": f"{small} 640w, {large} 960w",
        "width": 640,
        "height": 800,
        "menu_only": True,
        "focus": focus,
        "strip_focus": strip_focus,
    }


def _portico(items: list[NavItem], lang: str) -> None:
    """Give every door and every plain panel what «Il portico» draws (plan §1.12). Runs inside the menu's
    ``translation.override(lang)``; reads live texts only and writes none."""
    from pages import services as page_services

    phase3 = gate_open("phase3_public")
    glosses = {e["actor"]: (e["text"], e["text_lang"]) for e in page_services.entrances(lang, phase3)}
    previous_was_door = False
    for item in items:
        item.audience = _DOOR_ROUTES.get(item.url_name, "")
        if item.audience and not item.children:
            for j, (label, url_name) in enumerate(_DOOR_TASKS.get(item.audience, ())):
                url = public_url(url_name)
                if url:
                    item.children.append(
                        NavItem(id=f"{item.id}-task-{j}", label=str(label), url=url, url_name=url_name)
                    )
        # the anti-fraud page is the panel's foot, drawn once, not an entry
        for child in list(item.children):
            if child.url_name == _FOOT_ROUTE:
                item.foot_url = child.url
                item.children.remove(child)
        item.is_section = bool(item.children)
        if item.audience and item.is_section:
            item.icon = _DOOR_ICONS[item.audience]
            item.photo = _photo(
                _DOOR_PHOTOS.get(item.audience, ""),
                _DOOR_FOCUS.get(item.audience, ""),
                _STRIP_FOCUS.get(item.audience, ""),
            )
            item.gloss, item.gloss_lang = glosses.get(item.audience, ("", ""))
        elif item.is_section and (item.description_message is not None or item.description):
            # a gettext source is translated by the catalogues (its lang attribute says when it was not); a text
            # written in the back-office is French, and says so on the other pages
            text = (
                page_services.ui(item.description_message)
                if item.description_message is not None
                else page_services.editorial(item.description)
            )
            item.gloss, item.gloss_lang = str(text.value), text.lang
        for child in item.children:
            own_space = bool(item.audience) and child.url_name == item.url_name
            if child.description:  # written in the back-office (French): only on the French page
                if lang == locked_content.FALLBACK_LANGUAGE and len(child.description) <= _SECOND_LINE_MAX:
                    if own_space:
                        item.notice, child.description = child.description, ""
                    continue
                child.description = ""
            source = _line_source(item.audience, child.url_name)
            if not source:
                continue
            text, text_lang = _line(source, lang, phase3)
            if own_space and source[0].startswith("locked"):
                # the door's own space's line is a LEGAL notice, not a second line (finishing round F1, M-2): it stands
                # whole in the panel's foot on every page — in the locked French, said with lang="fr", until the
                # prescribed text exists in the page's language (a gloss of the same door does the same)
                if text and len(text) <= _SECOND_LINE_MAX:
                    item.notice, item.notice_lang = text, text_lang
                continue
            if text and not text_lang and len(text) <= _SECOND_LINE_MAX:
                child.description = text
        if item.is_section:
            if not item.photo and _SECTION_PHOTOS.get(item.url_name):
                item.photo = _photo(_SECTION_PHOTOS[item.url_name])
            item.groups = _groups(item, lang, phase3)
        is_door = bool(item.audience and item.is_section)
        item.after_doors = previous_was_door and not is_door
        previous_was_door = is_door


def _line_source(audience: str, url_name: str):
    """Where a row's second line comes from (`_SECOND_LINES`): its panel's own entry, else the one for any panel."""
    return _SECOND_LINES.get((audience, url_name)) or _SECOND_LINES.get(("", url_name))


def _line(source, lang: str, phase3: bool) -> tuple[str, str]:
    """(text, lang attribute) of a row's live line; ("", "") when it may not be said in this menu."""
    if source[0].startswith("locked") and not locked_renderings.menu_notice_allowed(str(source[1]), lang):
        # V5.27 (R7′ (3); lane AR): a substantive prescribed block pending its Arabic validation is not said in the
        # menu of an Arabic page — its own page carries it, identified; here it would be a French legal line or a
        # pointer in a panel's foot (hiding is preferable to mixed-language content, V5.27 §2)
        return "", ""
    return _live_line(source[0], source[1], lang, phase3)


def _said(message) -> str:
    """A catalogue string as a row's line, only when the catalogue says it in the page's language (never a French line
    in an Arabic list); "" otherwise."""
    from pages import services as page_services

    text = page_services.ui(message)
    return "" if text.lang else str(text.value)


def _facets(item: NavItem, kind: str, lang: str) -> list[NavItem]:
    """ILE-7.9 — the anchors of a panel's first group, each derived from what the site already holds and drawn only
    while its page is public (`public_url`): never a label typed here, never a link that answers 404."""
    from pages import content as page_content

    url = public_url(item.url_name)
    rows: list[NavItem] = []
    if not url:
        return rows
    if kind == "finder":
        # the Area privati's three families, as the home's explorer names them and where it leads (/parcours/#privati-…)
        for j, (label, _tag, url_name, fragment, icon) in enumerate(page_content.HERO_FINDER["rows"]):
            if url_name == item.url_name:
                line = _said(_FAMILY_LINES[fragment]) if fragment in _FAMILY_LINES else ""
                href = f"{url}#{fragment}"
                rows.append(NavItem(id=f"{item.id}-f{j}", label=str(label), url=href, icon=icon, description=line))
    elif kind == "areas":
        # the businesses' tool: its three groups of areas, the group chosen at arrival (filtro.js: data-filtro-anchor,
        # /entreprises/#aree-<group>), each line the short names of the areas it holds (ecosystem.services)
        from ecosystem import services as ecosystem

        areas = ecosystem.company_areas()
        for j, group in enumerate(ecosystem.company_area_groups()):
            shorts = [_said(area["short"]) for area in areas if area["group"] == group["key"]]
            rows.append(
                NavItem(
                    id=f"{item.id}-f{j}",
                    label=str(group["label"]),
                    url=f"{url}#aree-{group['key']}",
                    icon=_AREA_GROUP_ICONS.get(group["key"], ""),
                    # a list in a sentence's own punctuation (the Arabic comma in Arabic), as the families' lines
                    # of the individuals' panel are written — not middle dots between labels
                    description=_listed(shorts, lang) if all(shorts) else "",
                )
            )
    elif kind == "project":
        # the project page's own chapters, by the names its index gives them
        for j, (name, fragment, icon) in enumerate(_PROJECT_CHAPTERS):
            label = str(getattr(page_content, name))
            rows.append(NavItem(id=f"{item.id}-f{j}", label=label, url=f"{url}#{fragment}", icon=icon))
    return rows


def _link(
    item: NavItem, j: int, label, url_name: str, fragment: str, lang: str, phase3: bool, icon: str = ""
) -> NavItem | None:
    """A cross-link of a panel into a page another section owns: its live line, never current (the page's section
    carries its one aria-current); None while the page is not public. `icon` overrides the destination's glyph where
    two neighbours would otherwise wear the same one."""
    url = public_url(url_name)
    if not url:
        return None
    source = _line_source(item.audience, url_name)
    text, text_lang = _line(source, lang, phase3) if source else ("", "")
    line = text if text and not text_lang and len(text) <= _SECOND_LINE_MAX else ""
    href = f"{url}#{fragment}" if fragment else url
    return NavItem(id=f"{item.id}-x{j}", label=str(label), url=href, url_name=url_name, description=line, icon=icon)


def _groups(item: NavItem, lang: str, phase3: bool) -> list[NavGroup]:
    """ILE-7.9 — the panel's link groups (`_PANELS`). The CMS children are the panel's entries as before — the same
    objects, so a current page stays marked — beside the derived anchors; nothing of the menu's logic is repeated."""
    spec = _PANELS.get(item.url_name)
    if not spec:
        # the feature card's kicker: the door's own name where no child names its space
        item.space_label = item.label if item.audience else ""
        return [NavGroup(id=f"{item.id}-g0", entries=list(item.children))]
    first_heading, kind, rest_heading = spec
    own = [child for child in item.children if child.url_name == item.url_name]
    rest = [child for child in item.children if child.url_name != item.url_name]
    item.space_label = own[0].label if own else ""
    if kind == "finder" and item.photo.get("menu_only"):
        # one way to a destination: the individuals' feature card (the bar) and feature strip (the sheet) lead to the
        # questionnaire, so it is not a row as well — as a door's own space is not a row where its card leads to it.
        # With the gate closed it was the tools' ONLY row, beside a card of the same name: the panel then has its one
        # group, its rows in columns
        for child in rest:
            if child.url_name == _FEATURE_ROUTE:
                item.feature_entry = child
        rest = [child for child in rest if child is not item.feature_entry]
    first = _facets(item, kind, lang)
    if kind == "project":
        # the project's own page heads its chapters; the network's entries are today's, the Forum beside them
        first = own + first
        # the Forum wears its editions' glyph here: the cooperation's handshake is the row above it
        forum = _link(item, 0, _("Le Forum Vénétie–Maroc"), "forum:index", "", lang, phase3, "calendar-range")
        if forum:
            at = next((n for n, child in enumerate(rest) if child.url_name == "pages:contact"), len(rest))
            rest.insert(at, forum)
    elif kind == "areas":
        # what a business can do next: its needs, the economic cooperation, a request for assistance (the contact
        # page's businesses' panel)
        extra = (
            _link(item, 0, _("Coopération internationale"), "pages:cooperation", "", lang, phase3),
            _link(item, 1, _("Contactez-nous"), "pages:contact", "pubblici-entreprises", lang, phase3),
        )
        rest += [link for link in extra if link]
    groups = [
        NavGroup(id=f"{item.id}-g0", heading=str(first_heading), entries=first),
        NavGroup(id=f"{item.id}-g1", heading=str(rest_heading), entries=rest),
    ]
    return [group for group in groups if group.entries]


_BRAND_RUN = re.compile(r"Italy Legal Entry™?")


@register.filter
def brand_bdi(text) -> str:
    """A menu line with the brand isolated as one left-to-right run (finishing round F1, M-2): in an Arabic line the
    Latin name and its ™ stay one unit — a line clamp never cuts between them and the bidi algorithm never reorders
    the sentence around them (the round-3 review: the ar 375 sheet's line broke after the ™). Escapes first."""
    return mark_safe(_BRAND_RUN.sub(lambda m: f'<bdi dir="ltr">{m.group(0)}</bdi>', str(conditional_escape(text))))


# ---------------------------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------------------------
@register.simple_tag(takes_context=True)
def main_menu(context) -> list[NavItem]:
    request = context.get("request")
    path = getattr(request, "path", "") if request else ""
    return build_menu(MenuLocation.MAIN, path=path)


@register.simple_tag(takes_context=True)
def footer_menu(context, location: str = MenuLocation.FOOTER_1) -> list[NavItem]:
    request = context.get("request")
    path = getattr(request, "path", "") if request else ""
    return build_menu(location, path=path)


@register.simple_tag(takes_context=True)
def site_context(context) -> dict:
    """
    The ``site`` dict from ``core.context_processors.site``. Some third-party views (django-allauth)
    put a ``django.contrib.sites.Site`` instance under the same ``site`` name, shadowing the
    processor; base.html re-binds the dict with ``{% site_context as site %}`` before using it.
    """
    current = context.get("site")
    if isinstance(current, dict) and "project_name" in current:
        return current
    from core.context_processors import site as site_processor

    return site_processor(context.get("request"))["site"]


@register.simple_tag
def brand(css_class: str = "brand__wordmark"):
    """The wordmark, sourced from the locked registry (p1.trademark.mark): «Italy Legal Entry™»."""
    mark = locked_content.text("p1.trademark.mark", "fr")
    # dir="ltr": the trademark sign must stay on the right of the name in Arabic pages, whatever class
    # the caller uses (« ™Italy Legal Entry » was rendered in the footer). lang="en": the mark is an
    # English name, and a screen reader on an Arabic page must not read it as Arabic.
    return format_html('<span class="{}" translate="no" dir="ltr" lang="en">{}</span>', css_class, mark)


@register.simple_tag
def brand_lockup(variant: str = "") -> str:
    """
    The official lock-up: the mark, the wordmark, the tagline — as the current site draws them.

    The wordmark is the locked trademark text (p1.trademark.mark), split into its three words only
    so the stylesheet can colour them green / navy / red as the official lock-up does. The text
    content of the element is the locked string, character for character: the spans add colour,
    not words.

    THE TAGLINE IS NOT RENDERED, and that is a decision, not an omission. The current site sets an
    English tagline under the wordmark; the client's own implementation document (p.7 §3.1) orders
    that exact string removed "everywhere, including the logo's alt/ARIA", it is in
    cms.forbidden.FORBIDDEN_PHRASES, and the visual rebase directive §2 states that a redesign does
    not authorise changes to prohibited wording. The addendum of 23 September 2026 restores the
    client's MARK and the doorway IMAGERY; it says nothing about that line of text. So the mark is
    used exactly as drawn and the forbidden line stays out. If the client wants it back, the
    implementation document is what has to change first — and then this docstring.

    `variant="dark"` is the one variant that exists: on a dark surface the mark sits on a paper
    tile and the wordmark goes monochrome, because green and red measure 3.23:1 and 2.90:1 on
    midnight (docs/design-v2/BRAND_ASSETS.md §1). The mark itself is never recoloured.
    """
    mark = str(locked_content.text("p1.trademark.mark", "fr"))
    words = mark.split()
    if len(words) >= 3:
        first, middle, last = words[0], " ".join(words[1:-1]), words[-1]
        tm = ""
        if last.endswith("™"):
            last, tm = last[:-1], "™"
        wordmark = format_html(
            '<span class="lock__w1">{}</span> <span class="lock__w2">{}</span> <span class="lock__w3">{}</span>{}',
            first,
            middle,
            last,
            format_html('<span class="lock__tm">{}</span>', tm) if tm else "",
        )
    else:
        wordmark = format_html("{}", mark)
    css = "lock lock--dark" if variant == "dark" else "lock"
    return format_html(
        '<span class="{css}" translate="no" dir="ltr" lang="en">'
        '<img class="lock__mark" src="{src}" alt="" width="38" height="38" decoding="async">'
        '<span class="lock__text"><span class="lock__wm">{wm}</span></span></span>',
        css=css,
        src=static("brand/original/logo-mark.svg"),
        wm=wordmark,
    )


@register.simple_tag
def brand_words() -> str:
    """Prescribed wording in letters for FR («marque déposée») and IT («marchio depositato»)."""
    lang = (translation.get_language() or "fr").split("-")[0]
    if lang == "fr":
        return locked_content.text("p1.trademark.words_fr", "fr")
    if lang == "it":
        return locked_content.text("p1.trademark.words_it", "fr")
    return mark_safe("")  # noqa: S308 - empty string

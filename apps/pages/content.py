"""
Editorial (NON-prescribed) French source strings of the homepage and institutional pages.

* Everything here is a neutral UI / connective string written by the team, wrapped in
  ``gettext_lazy`` (French source, IT/EN/AR through the ``.po`` files).
* Nothing here may copy, shorten or rephrase a prescribed text: prescribed texts are read from
  ``cms.locked_content`` at render time (see ``pages.services``).
* No legal or immigration statement is invented: the few sentences about what the platform does
  not do mirror the meaning of the official Disclaimer and of sentences already public on the
  orientation and Espace Personnes pages.

The seeds store the French msgid in the database (``HomeSection.heading_fr`` …). At render time
``pages.services.editorial()`` passes the stored value through gettext: an untouched default is
therefore translated by the ``.po`` catalogues, while a value rewritten by an editor is shown as
written (tagged ``lang="fr"`` on non-French pages) until a PUBLISHED translation row exists.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from pages.models import SectionKey


# --------------------------------------------------------------------------------------------
# Homepage sections — prescribed order (master brief §21), gate and default editorial texts
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SectionDefault:
    key: str
    order: int
    requires_gate: str = ""
    heading: object = ""
    intro: object = ""
    note: object = ""


SECTION_DEFAULTS: tuple[SectionDefault, ...] = (
    SectionDefault(SectionKey.HERO, 10),
    SectionDefault(SectionKey.BANNER, 20, requires_gate="forum_banner"),
    SectionDefault(
        SectionKey.ENTRANCES,
        30,
        heading=_("Quatre accès à l’écosystème"),
        intro=_(
            "Personnes, entreprises, institutions, universités et organismes de formation : chaque acteur dispose "
            "de son espace."
        ),
    ),
    SectionDefault(
        SectionKey.ORIENTATION,
        40,
        heading=_("Comment fonctionne l’orientation"),
        intro=_("Un questionnaire progressif pour identifier les voies régulières à explorer."),
        note=_(
            "Le résultat du questionnaire est une pré-évaluation à caractère informatif : les décisions relèvent "
            "des autorités compétentes."
        ),
    ),
    SectionDefault(
        SectionKey.PATHWAYS,
        50,
        heading=_("Les parcours réguliers"),
        intro=_(
            "Plusieurs voies régulières existent : le questionnaire d’orientation aide à identifier celles à explorer."
        ),
    ),
    SectionDefault(
        SectionKey.PILOT,
        60,
        requires_gate="phase3_public",
        # V5.22 (SECTION_SYSTEM_V2 §3.1 S4): the panel shows the same gesture on two materials — the lead says what it
        # shows; the pilot's sequence is said by the hero's path and on the pilot's own page (once)
        intro=_("Le même geste, sur le cèdre et sur le marbre : deux savoir-faire, deux rives, un même projet."),
    ),
    SectionDefault(
        SectionKey.TRUST,
        70,
        heading=_("Ce que fait la plateforme, et ce qu’elle ne fait pas"),
        intro=_(
            "Italy Legal Entry™ informe, oriente et aide à se préparer. Elle ne se substitue jamais aux autorités "
            "compétentes."
        ),
    ),
    SectionDefault(SectionKey.ANTIFRAUD, 80, requires_gate="phase3_public"),
    SectionDefault(SectionKey.NEWS, 90, heading=_("Actualités")),
    SectionDefault(
        SectionKey.ECOSYSTEM,
        100,
        heading=_("Un écosystème institutionnel"),
        intro=_(
            "Le projet est porté par son promoteur et se construit avec des partenaires, présentés uniquement "
            "avec leur accord écrit."
        ),
    ),
    SectionDefault(SectionKey.RESERVED, 110, requires_gate="phase3_public"),
)

SECTION_DEFAULTS_BY_KEY: dict[str, SectionDefault] = {d.key: d for d in SECTION_DEFAULTS}

#: A default the team has rewritten since it was seeded, per (section, field): the words the seed once wrote. A row
#: that still holds them word for word was never edited — the seed brings it to the team's current default; a row an
#: editor changed is never touched (pages.seeds). Plain strings, not msgids: they are compared, never shown.
SUPERSEDED_DEFAULTS: dict[tuple[str, str], tuple[str, ...]] = {
    # V5.22 (SECTION_SYSTEM_V2 §3.1 S4): the pilot's lead promised a sequence the panel does not draw
    (SectionKey.PILOT, "intro_fr"): (
        "Des besoins des entreprises au suivi : la séquence du projet pilote, étape par étape.",
    ),
}

# Sections that render Phase 3 prescribed texts only: they stay hidden while gate G3 is closed,
# whatever an editor types in ``requires_gate`` (defence in depth).
PHASE3_ONLY_SECTIONS: frozenset[str] = frozenset({SectionKey.PILOT, SectionKey.ANTIFRAUD, SectionKey.RESERVED})


# --------------------------------------------------------------------------------------------
# Interim hero (before Phase 3) — editorial, never a Phase 3 sentence
# --------------------------------------------------------------------------------------------
LOCKED_PREFIX = "locked:"

HERO_INTERIM = {
    "eyebrow_fr": _("Orientation · Formation · Mobilité régulière"),
    "title_fr": _("Un écosystème pour les parcours réguliers vers l’Italie"),
    "subtitle_fr": _("Orientation, formation avant le départ et accompagnement, avec les acteurs compétents."),
    # The body is a Phase 1 prescribed fragment: stored as a reference, resolved through the registry.
    "body_fr": f"{LOCKED_PREFIX}p1.persons.replacement_1",
    "primary_cta_label_fr": _("Découvrir le questionnaire d’orientation"),
    "primary_cta_url_name": "orientation:start",
    "secondary_cta_label_fr": _("Espace entreprises"),
    "secondary_cta_url_name": "enquiries:company_needs",
}

# The brand hero (ILE-6.1, the owner's mandate of 28 Nov 2026 §10–§11): the official logo in place of the monument and
# the key, the gateway statement, and the two doors — individuals and businesses. French sources; the Italian is the
# owner's own wording (locale/it). ILE-7.7 (the owner's directive of 30 Nov 2026, §3): the hero's MAIN line is
# ``promise_fr`` in the page's language — «La tua porta d’accesso legale all’Italia.» / «Votre porte d’entrée légale
# vers l’Italie.» / «Your Legal Gateway to Italy.» / «بوابتك القانونية إلى إيطاليا.» — and the English line stays as the
# brand's small signature on the other three pages (templates/pages/home/_hero_brand.html writes it).
#: ILE-6.3 (the owner's mandate of 28 Nov 2026, §11 «a clear narrative path», §14, §17, §18, §19): the home's chapters
#: that are NOT back-office rows — international cooperation (the Veneto–Morocco pilot), businesses and training,
#: professional assistance. Editorial, never prescribed, shown in both states of gate G3. French sources (the
#: catalogue's msgids); the Italian catalogue carries the owner's wording, character for character
#: (apps/pages/tests/test_home_chapters_v63.py holds it). No partner, meeting, course or result is claimed.
HOME_CHAPTERS = {
    "cooperation": {
        "title": _("Coopération internationale"),
        "lead": _(
            "Italy Legal Entry se développe à travers un parcours de dialogue et de coopération "
            "internationale, en valorisant les relations entre acteurs professionnels, économiques, de la "
            "formation et institutionnels. Le projet entend favoriser l’échange de compétences et la "
            "construction de modèles durables de mobilité internationale."
        ),
        "pilot": _(
            "La Vénétie et le Maroc constituent le premier cadre territorial retenu pour le développement "
            "d’un projet pilote, dans le cadre d’une vision internationale plus large."
        ),
        # the pilot's first territorial scope, named by the owner's text: two territories, never two partners
        "shores": (_("Vénétie"), _("Maroc")),
        # the call leads to «Le réseau» — the ecosystem's actors, each in its role: a page that says the cooperation
        # in the present. (Not to the Forum's page, which presents the event of 2 October 2026.)
        "cta": (_("Découvrir la coopération internationale"), "pages:cooperation"),
    },
    # (key, title, text, the link's label, url name)
    "ambiti": (
        (
            "imprese",
            _("Mobilité internationale et solutions pour les entreprises."),
            _(
                "Italy Legal Entry s’adresse aux entreprises italiennes et étrangères intéressées par l’embauche "
                "de travailleurs étrangers, la mobilité internationale du personnel et le développement "
                "d’opportunités de coopération économique."
            ),
            _("Découvrir l’espace entreprises"),
            "ecosystem:companies",
        ),
        (
            "formazione",
            _("Formation et intégration"),
            _(
                "La connaissance de la langue italienne, de ses droits et devoirs et du contexte culturel est un "
                "élément fondamental d’une mobilité internationale éclairée. Italy Legal Entry entend favoriser "
                "l’accès aux informations et aux opportunités de formation proposées par des organismes et des "
                "opérateurs qualifiés."
            ),
            _("Universités et organismes de formation"),  # the name of the page the link leads to, in both gate states
            "ecosystem:universities",
        ),
    ),
    "assistance": {
        "title": _("Besoin d’une évaluation personnalisée ?"),
        "questions": (
            _("Vous avez reçu un refus de visa ?"),
            _("Vous rencontrez des difficultés dans les démarches administratives ?"),
            _("Vous souhaitez approfondir votre situation juridique ?"),
        ),
        "text": _(
            "Par l’intermédiaire d’Italy Legal Entry, il est possible de transmettre une demande d’assistance "
            "pour une évaluation individuelle par des professionnels habilités. Les éventuelles prestations "
            "juridiques seront assurées de manière autonome par les professionnels mandatés, dans le cadre "
            "d’un mandat professionnel spécifique."
        ),
        "cta": (_("Demander une assistance"), "pages:contact"),
    },
}

HERO_BRAND = {
    "promise_fr": _("Votre porte d’entrée légale vers l’Italie."),
    "lead_fr": _("Information, orientation et innovation numérique pour une mobilité internationale éclairée."),
    "body_fr": _(
        "Italy Legal Entry est un projet numérique international et multilingue, conçu pour faciliter l’accès à "
        "l’information et orienter les particuliers et les entreprises dans les parcours d’entrée, de séjour et "
        "d’intégration légale en Italie."
    ),
    # (key, label, gloss, url name, the door's photograph — static/img/photos/hero/he-<slug>-1x1-*)
    "doors": (
        (
            "person",
            _("Je suis un particulier"),
            _("Orientation, parcours et démarches pour entrer et séjourner légalement en Italie."),
            "orientation:start",
            "lectrice-bibliotheque-dos",
        ),
        (
            "company",
            _("Je suis une entreprise"),
            _("Mobilité internationale du personnel et procédures pour les entreprises."),
            "ecosystem:companies",
            "chai-cuve-chene",
        ),
    ),
    "links": (
        (_("Découvrir les parcours légaux"), "pathways:index"),
        (_("Demander une assistance"), "pages:contact"),
    ),
    # over the institutions' and the universities' entrances (their names and routes are the four entrances' own)
    "partners_fr": _("Autres acteurs de l’écosystème"),
}

#: ILE-7.0 «LegalTech 2027» — the hero's explorer, «explore by goal»: four REAL destinations, each the section of a
#: public page that answers for it (the three families of the individuals' area, templates/pathways/_categorie.html;
#: the businesses' areas, templates/ecosystem/companies.html). (label, the audience's name, url name, fragment, icon)
HERO_FINDER = {
    "title_fr": _("Explorer par objectif"),
    "rows": (
        (_("Travail et entreprise"), _("Particuliers"), "pathways:index", "privati-work", "briefcase-business"),
        (_("Études, famille et visites"), _("Particuliers"), "pathways:index", "privati-study_family", "school"),
        (_("Séjour et vie en Italie"), _("Particuliers"), "pathways:index", "privati-stay_life", "house"),
        (_("Recrutement et mobilité du personnel"), _("Entreprises"), "ecosystem:companies", "aree", "building"),
    ),
}

# Phase 3 hero: title / subtitle / body are locked (p3.hero.*); only the calls to action are editorial.
HERO_PHASE3 = {
    "eyebrow_fr": "",
    "title_fr": "",
    "subtitle_fr": "",
    "body_fr": "",
    "primary_cta_label_fr": _("Découvrir le questionnaire d’orientation"),
    "primary_cta_url_name": "orientation:start",
    "secondary_cta_label_fr": _("Espace entreprises"),
    "secondary_cta_url_name": "ecosystem:companies",
}


# --------------------------------------------------------------------------------------------
# Four entrances — neutral interim copy (gate G3 closed). Exactly four, never more.
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class EntranceDefault:
    actor: str  # person | company | institution | university (suffix of p3.entrances.<actor>.*)
    title: object
    text: object
    button: object
    illustration: str
    icon: str
    open_targets: tuple[str, ...]  # URL names tried in order when gate G3 is open
    interim_targets: tuple[str, ...]  # URL names tried in order while gate G3 is closed


ENTRANCES: tuple[EntranceDefault, ...] = (
    EntranceDefault(
        "person",
        _("Personnes"),
        _("S’orienter vers une voie régulière et se préparer avant le départ."),
        _("Découvrir l’espace"),
        "img/illustrations/entrance-person.svg",
        "person",
        ("pathways:index",),
        ("pathways:index",),
    ),
    EntranceDefault(
        "company",
        _("Entreprises"),
        _("Exprimer les besoins de votre entreprise en métiers et en compétences."),
        _("Signaler vos besoins"),
        "img/illustrations/entrance-company.svg",
        "building",
        ("ecosystem:companies", "enquiries:company_needs"),
        ("enquiries:company_needs", "ecosystem:companies"),
    ),
    EntranceDefault(
        "institution",
        _("Institutions"),
        _("Construire des coopérations institutionnelles autour de la formation et de la mobilité régulière."),
        _("Proposer une collaboration"),
        "img/illustrations/entrance-institution.svg",
        "institution",
        ("ecosystem:institutions", "enquiries:institution_proposal"),
        ("enquiries:institution_proposal", "ecosystem:institutions"),
    ),
    EntranceDefault(
        "university",
        _("Universités et organismes de formation"),
        _("Développer des partenariats de formation, de stages et d’échanges."),
        _("Proposer un partenariat"),
        "img/illustrations/entrance-university.svg",
        "university",
        ("ecosystem:universities", "enquiries:university_proposal"),
        ("enquiries:university_proposal", "ecosystem:universities"),
    ),
)

ENTRANCES_BY_ACTOR: dict[str, EntranceDefault] = {e.actor: e for e in ENTRANCES}

# The word each entrance goes by in the hero's legend (design V4, CREATIVE_DIRECTION.md §4.2):
# the navigation's own labels, one or two words, never the prescribed question, which is a title
# and a sentence. Translated through the catalogues like the navigation.
ENTRANCE_LABELS: dict[str, object] = {
    "person": _("Personnes"),
    "company": _("Entreprises"),
    "institution": _("Institutions"),
    "university": _("Universités & Formation"),
}


# --------------------------------------------------------------------------------------------
# Orientation — neutral four-step explanation used while gate G3 is closed
# --------------------------------------------------------------------------------------------
ORIENTATION_STEPS: tuple = (
    _("Répondre aux questions d’orientation"),
    _("Recevoir une pré-évaluation informative"),
    _("Se préparer avant le départ"),
    _("Suivre la procédure régulière"),
)

# --------------------------------------------------------------------------------------------
# Pathway families — neutral labels shown while gate G3 is closed (no prescribed title, no
# description, no eligibility statement: labels only, all pointing to the Espace Personnes).
# --------------------------------------------------------------------------------------------
PATHWAY_FAMILIES: tuple = (
    _("Travail"),
    _("Formation avant le départ"),
    _("Études et formation"),
    _("Famille"),
    _("Recherche"),
)

#: Each family's tile on the V2 home (V5.22 round 1, QA_ROUND1 m1): the registry's glyph (apps/core/icons.PATHWAY) of
#: the regular pathway the family gathers, in the families' order — decorative, the word beside it names the family.
PATHWAY_FAMILY_KEYS: tuple[str, ...] = (
    "salaried_work",
    "training_in_origin_country",
    "study_and_training_in_italy",
    "family_reunification",
    "scientific_research",
)

# --------------------------------------------------------------------------------------------
# Trust / transparency
# --------------------------------------------------------------------------------------------
# Prescribed FAQ entries quoted when gate G3 is open (answers rendered verbatim from p3.faq.items).
TRUST_FAQ_KEYS: tuple[str, ...] = (
    "faq_visas",
    "faq_recruitment_agency",
    "faq_preassessment_guarantee",
    "faq_diplomas",
)
# Phase 1 prescribed fragments shown as "what the platform does" while gate G3 is closed.
TRUST_DOES_LOCKED_KEYS: tuple[str, ...] = ("p1.persons.replacement_1", "p1.persons.replacement_2")
# Neutral statements mirroring the meaning of the official Disclaimer (no legal text invented).
TRUST_DOES_NOT: tuple = (
    _("Elle ne délivre aucun visa, permis ou autorisation : ces décisions relèvent des autorités compétentes."),
    _("Elle ne promet ni ne garantit aucun résultat administratif."),
    _("Ses pré-évaluations ont un caractère informatif et ne constituent pas un conseil juridique individualisé."),
)

#: ILE-7.7 — the glyph of each statement of «la chiarezza», by MEANING (core.icons: each symbol in its recorded sense):
#: the orientation (the compass), a company's needs (the briefcase of needs); a competent public body (the landmark),
#: an authority's own act (the stamp), information (the notice's mark). Never a check or a cross: the two sides are
#: told by their surfaces and their titles (the owner's directive of 30 Nov 2026, §4).
TRUST_DOES_GLYPHS: tuple[str, ...] = ("compass", "briefcase-business")
TRUST_DOES_NOT_GLYPHS: tuple[str, ...] = ("landmark", "stamp", "info")

# Prescribed FAQ entry presenting the promoter (rendered only when gate G3 is open).
PROMOTER_FAQ_KEY = "faq_who"
# Prescribed FAQ entry the anti-fraud page points to.
ANTIFRAUD_FAQ_KEY = "faq_guaranteed_visa_offer"


# --------------------------------------------------------------------------------------------
# Network page — the actors of the ecosystem (neutral, derived from the list of actors that the
# prescribed presentation texts enumerate; no role, power or promise is attributed to anyone).
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ActorDefault:
    key: str
    icon: str
    title: object
    text: object
    link_label: object
    entrance: str = ""  # reuse the target of the corresponding entrance
    url_name: str = ""


NETWORK_ACTORS: tuple[ActorDefault, ...] = (
    ActorDefault(
        "persons",
        "person",
        _("Personnes"),
        _("Elles s’informent, s’orientent vers une voie régulière et se préparent avant le départ."),
        _("Espace Personnes"),
        entrance="person",
    ),
    ActorDefault(
        "companies",
        "building",
        _("Entreprises"),
        _("Elles font connaître leurs besoins professionnels, point de départ des parcours de formation."),
        _("Espace Entreprises"),
        entrance="company",
    ),
    ActorDefault(
        "institutions",
        "institution",
        _("Institutions"),
        _("Elles participent à la construction de coopérations et de partenariats entre les territoires."),
        _("Espace Institutions"),
        entrance="institution",
    ),
    ActorDefault(
        "universities",
        "university",
        _("Universités et organismes de formation"),
        _("Ils contribuent à la formation, aux stages, aux échanges et à la coopération académique."),
        _("Espace Universités et Formation"),
        entrance="university",
    ),
    ActorDefault(
        "professionals",
        "briefcase",
        _("Professionnels"),
        _("Ils apportent leurs compétences à l’accompagnement des parcours, chacun dans son domaine."),
        _("Contacter le projet"),
        url_name="pages:contact",
    ),
)


# --------------------------------------------------------------------------------------------
# Le projet — «Chi siamo» (ILE-6.2A, the owner's mandate of 28 Nov 2026)
# --------------------------------------------------------------------------------------------
# The owner's wording is the Italian catalogue entry of each string below (French source here). Editorial and neutral:
# it states who the project is, where it comes from, what it aims at and which values it holds — no promise, no
# biography of the person named, no figure. None of it is a prescribed text.
@dataclass(frozen=True)
class ProjectValue:
    key: str
    label: object
    icon: str


CHI_SIAMO_TITLE = _("Qui sommes-nous")
CHI_SIAMO_PRESENTATION: tuple[object, ...] = (
    _(
        "Italy Legal Entry est un projet numérique italien à vocation internationale, né de la rencontre entre "
        "compétences juridiques, innovation technologique et coopération interculturelle."
    ),
    _(
        "L’initiative répond à la nécessité de dépasser la fragmentation des informations en matière de mobilité "
        "internationale, en offrant aux citoyens et aux entreprises un point de référence accessible, multilingue et "
        "orienté vers la compréhension des procédures prévues par l’ordre juridique italien."
    ),
    _(
        "Le projet adopte une approche pluridisciplinaire, en valorisant les compétences juridiques, technologiques, "
        "de formation et interculturelles."
    ),
)
CHI_SIAMO_ORIGINS_TITLE = _("Les origines du projet")
CHI_SIAMO_ORIGINS = _(
    "Italy Legal Entry naît d’une idée de Me Kaoutar Badrane, mûrie au fil d’une expérience professionnelle de "
    "plusieurs années dans le domaine du droit international, comparé et de l’immigration. De l’observation des "
    "difficultés rencontrées par les citoyens et les entreprises dans les procédures transnationales prend forme un "
    "projet qui intègre connaissance juridique, outils numériques et orientation personnalisée."
)
CHI_SIAMO_MISSION_TITLE = _("Mission")
CHI_SIAMO_MISSION = _(
    "Rendre les informations accessibles, simplifier la compréhension des procédures et favoriser des parcours de "
    "mobilité internationale conscients, transparents et respectueux de la légalité."
)
CHI_SIAMO_VISION_TITLE = _("Vision")
CHI_SIAMO_VISION = _(
    "Construire un écosystème numérique international capable d’orienter les personnes et les entreprises avant, "
    "pendant et après l’entrée en Italie, au moyen d’outils innovants et d’un réseau qualifié de compétences."
)
CHI_SIAMO_VALUES_TITLE = _("Valeurs")
CHI_SIAMO_VALUES: tuple[ProjectValue, ...] = (
    ProjectValue("legality", _("Légalité"), "landmark"),
    ProjectValue("transparency", _("Transparence"), "book-text"),
    ProjectValue("accessibility", _("Accessibilité de l’information"), "languages"),
    ProjectValue("innovation", _("Innovation technologique responsable"), "layers"),
    ProjectValue("rights", _("Protection des droits"), "scale"),
    ProjectValue("cooperation", _("Coopération internationale"), "handshake"),
    ProjectValue("inclusion", _("Inclusion et respect des diversités culturelles"), "earth"),
)

#: ILE-7.2 — «Chi siamo» becomes a page one moves in (the owner's directive of 29 Nov 2026, 18:15: «pages become useful,
#: interactive digital tools»; his mandate §14: «presentation of the multidisciplinary dimension»). The four competences
#: are the ones his own sentence names (CHI_SIAMO_PRESENTATION[2]: «juridiques, technologiques, de formation et
#: interculturelles»). Each is said by WHERE a visitor meets it on the site today — a real page, linked only while it is
#: public (pages.services.chi_siamo): (key, name, line, link label, url name). A line describes a page, never a
#: service; no glyph (the page's cap of loose icons).
CHI_SIAMO_COMPETENCES_TITLE = _("Une approche multidisciplinaire")
CHI_SIAMO_COMPETENCES_LABEL = _("Les quatre compétences du projet")
CHI_SIAMO_COMPETENCES = (
    (
        "juridiques",
        _("Compétences juridiques"),
        _("Les voies régulières d’entrée et de séjour en Italie, présentées par catégorie."),
        _("Espace Personnes"),
        "pathways:index",
    ),
    (
        "technologiques",
        _("Compétences technologiques"),
        _("Un questionnaire d’orientation qui indique, à titre informatif, la famille de parcours à explorer."),
        _("Questionnaire d’orientation"),
        "orientation:start",
    ),
    (
        "formation",
        _("Compétences en matière de formation"),
        _("Des parcours d’information et de formation, dans le pays d’origine puis en Italie."),
        _("Universités & Formation"),
        "ecosystem:universities",
    ),
    (
        "interculturelles",
        _("Compétences interculturelles"),
        _("Un modèle de coopération entre territoires : ses dimensions et ses lieux."),
        _("Coopération internationale"),
        "pages:cooperation",
    ),
)
#: the page's own index names «Mission» and «Vision» as one stop (they share a band)
CHI_SIAMO_INTENTS_LABEL = _("Mission et vision")


# ---------------------------------------------------------------------------------------------------------------------
# ILE-7.1 — the contacts by audience (the owner's mandate of 28 Nov 2026 §20) and the cooperation page (§17)
# ---------------------------------------------------------------------------------------------------------------------
#: «Organise the contacts clearly for individuals, businesses, professionals, bodies and institutions.» Each audience:
#: (key, label, title, text, glyph concept (audience or actor), actions ((label, url name), …)). The first action whose
#: page is public is the panel's primary; every panel also offers the one public address (site.contact_email) with a
#: subject that names the audience. No new form, no new recipient, no new channel.
CONTACT_AUDIENCES = (
    (
        "particuliers",
        _("Particuliers"),
        _("Vous préparez un projet d’entrée ou de séjour en Italie."),
        _(
            "Commencez par le questionnaire d’orientation : il indique les voies régulières à explorer. Pour une "
            "question sur le projet, écrivez-nous."
        ),
        "person",
        ((_("Questionnaire d’orientation"), "orientation:start"), (_("Espace Personnes"), "pathways:index")),
    ),
    (
        "entreprises",
        _("Entreprises"),
        _("Votre entreprise recrute ou organise la mobilité de son personnel."),
        _(
            "Votre entreprise souhaite embaucher du personnel étranger ? Contactez-nous pour une évaluation de vos "
            "besoins."
        ),
        "company",
        ((_("Espace Entreprises"), "ecosystem:companies"), (_("Besoins professionnels"), "enquiries:company_needs")),
    ),
    (
        "professionnels",
        _("Professionnels"),
        _("Avocats, consultants et professionnels habilités."),
        _("Pour proposer une collaboration au projet, écrivez-nous en présentant votre activité."),
        "professional",
        ((_("Le réseau"), "pages:network"),),
    ),
    (
        "institutions",
        _("Organismes et institutions"),
        _("Institutions, universités et organismes de formation."),
        _("Pour un échange institutionnel ou une proposition de coopération, écrivez-nous."),
        "institution",
        ((_("Coopération internationale"), "pages:cooperation"), (_("Le Forum Vénétie–Maroc"), "forum:index")),
    ),
)

#: ILE-7.2 — the individuals' panel of /contact/ (the owner's mandate of 28 Nov 2026 §19 «Assistenza
#: professionale»): his three situations — the questions already said on the home
#: (HOME_CHAPTERS["assistance"]["questions"], in his order) — each with the few words that name it in the subject of
#: the message. No form, no document asked: the choice writes a subject, nothing else (static/js/src/contatto.js).
CONTACT_SITUATIONS = (
    _("Refus de visa"),
    _("Démarches administratives"),
    _("Situation juridique"),
)

#: The cooperation model's three dimensions (the mandate, §17: «cooperazione professionale, economica, formativa») —
#: (title, the sentence that restates the owner's own words about it, glyph). Aims, never results.
COOPERATION_LANES = (
    (
        _("Coopération professionnelle"),
        _("Favoriser le dialogue entre professionnels habilités, chacun dans le respect de son cadre juridique."),
        "briefcase",
    ),
    (
        _("Coopération économique"),
        _("Rapprocher les besoins des entreprises et les parcours de mobilité régulière."),
        "building",
    ),
    (
        _("Coopération en matière de formation"),
        _("Faciliter l’accès à l’information et aux possibilités de formation proposées par des organismes qualifiés."),
        "presentation",
    ),
)

#: The real pages that answer for the cooperation today — (title, text, url name, glyph). A page that is closed is not
#: drawn. The Forum's name is a proper name, kept as written in every language.
COOPERATION_PLACES = (
    (
        _("Le Forum Vénétie–Maroc"),
        _("Un espace de dialogue institutionnel entre les deux territoires."),
        "forum:index",
        "handshake",
    ),
    (
        _("Le réseau"),
        _("Un projet construit avec les acteurs compétents, chacun dans son rôle."),
        "pages:network",
        "waypoints",
    ),
    (_("Projet pilote"), _("Le projet pilote Vénétie–Maroc"), "ecosystem:pilot", "factory"),
    (_("AGAMI, le promoteur"), _("Le promoteur du projet"), "pages:agami", "badge-dot"),
)

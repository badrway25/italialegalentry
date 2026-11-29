"""The home's chapters (ILE-6.3 — the owner's mandate of 28 Nov 2026, §11 «a clear narrative path», §14, §17, §18, §19).

Three sections the back office does not hold (pages.services.home_chapters, pages.content.HOME_CHAPTERS):
«la cooperazione» (international cooperation and its first territorial scope, the Veneto–Morocco pilot), «gli ambiti»
(mobility for businesses; training and integration) and «l'assistenza» (the page's last invitation). They say in the
owner's editorial words what gate G3 still withholds and are drawn while it is closed; once it opens the prescribed
sections speak. The Italian is the owner's wording, character for character; nothing prescribed is typed; no partner,
meeting, course or result is claimed.
"""

from __future__ import annotations

import re

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import translation

from cms.forbidden import scan
from pages import content, services
from pages.tests.conftest import LANGS

pytestmark = pytest.mark.django_db

#: the owner's Italian (the mandate's §17, §14, §18, §19), with the site's typographic apostrophe
OWNER_IT = {
    "coop_title": "Cooperazione internazionale",
    "coop_lead": (
        "Italy Legal Entry si sviluppa attraverso un percorso di dialogo e cooperazione internazionale, valorizzando "
        "le relazioni tra realtà professionali, economiche, formative e istituzionali. Il progetto intende favorire lo "
        "scambio di competenze e la costruzione di modelli sostenibili di mobilità internazionale."
    ),
    "coop_pilot": (
        "Il Veneto e il Marocco rappresentano il primo ambito territoriale individuato per lo sviluppo di un progetto "
        "pilota, nell’ambito di una visione internazionale più ampia."
    ),
    "imprese_title": "Mobilità internazionale e soluzioni per le imprese.",
    "imprese_text": (
        "Italy Legal Entry si rivolge alle imprese italiane ed estere interessate all’assunzione di lavoratori "
        "stranieri, alla mobilità internazionale del personale e allo sviluppo di opportunità di cooperazione "
        "economica."
    ),
    "formazione_title": "Formazione e integrazione",
    "formazione_text": (
        "La conoscenza della lingua italiana, dei propri diritti e doveri e del contesto culturale rappresenta un "
        "elemento fondamentale per una mobilità internazionale consapevole. Italy Legal Entry intende favorire "
        "l’accesso alle informazioni e alle opportunità formative promosse da enti e operatori qualificati."
    ),
    "assist_title": "Hai bisogno di una valutazione personalizzata?",
    "assist_questions": [
        "Hai ricevuto il rigetto di un visto?",
        "Incontri difficoltà nelle procedure amministrative?",
        "Desideri approfondire la tua situazione giuridica?",
    ],
    "assist_text": (
        "Attraverso Italy Legal Entry è possibile inoltrare una richiesta di assistenza per una valutazione "
        "individuale da parte di professionisti abilitati. Le eventuali prestazioni legali saranno svolte "
        "autonomamente dai professionisti incaricati, mediante uno specifico incarico professionale."
    ),
    "assist_cta": "Richiedi assistenza",
}
PARTIALS = ("_cooperation.html", "_ambiti.html", "_assistance.html")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split())


def _main(page, lang: str) -> BeautifulSoup:
    response, html = page(f"/{lang}/")
    assert response.status_code == 200
    return BeautifulSoup(html, "html.parser").select_one("main")


def _sources() -> list:
    """every lazy string of the three chapters"""
    c = content.HOME_CHAPTERS
    coop, assist = c["cooperation"], c["assistance"]
    strings = [coop["title"], coop["lead"], coop["pilot"], *coop["shores"], coop["cta"][0]]
    for _key, title, text, label, _url in c["ambiti"]:
        strings += [title, text, label]
    return [*strings, assist["title"], *assist["questions"], assist["text"], assist["cta"][0]]


def test_the_italian_home_carries_the_owner_s_wording_verbatim(page, seeded):
    main = _main(page, "it")
    coop, ambiti, assist = (main.select_one(f"#home-{key}") for key in ("cooperation", "ambiti", "assistance"))
    assert _text(coop.select_one("h2.home-coop__titolo")) == OWNER_IT["coop_title"]
    assert _text(coop.select_one("p.home-coop__lead")) == OWNER_IT["coop_lead"]
    assert _text(coop.select_one("p.home-coop__pilota")) == OWNER_IT["coop_pilot"]
    imprese, formazione = ambiti.select(".home-ambito")
    assert imprese["data-ambito"] == "imprese" and formazione["data-ambito"] == "formazione"
    assert _text(imprese.select_one("h3")) == OWNER_IT["imprese_title"]
    assert _text(imprese.select_one("p.home-ambito__testo")) == OWNER_IT["imprese_text"]
    assert _text(formazione.select_one("h3")) == OWNER_IT["formazione_title"]
    assert _text(formazione.select_one("p.home-ambito__testo")) == OWNER_IT["formazione_text"]
    assert _text(assist.select_one("h2.home-assist__titolo")) == OWNER_IT["assist_title"]
    assert [_text(li) for li in assist.select("ul.home-assist__domande > li")] == OWNER_IT["assist_questions"]
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: the chapters are recomposed): the
    # assistance's
    # sentence, the owner's wording character for character, is the panel's note (p.home-assist__nota)
    assert _text(assist.select_one("p.home-assist__nota")) == OWNER_IT["assist_text"]
    assert _text(assist.select_one("a.btn--invito")) == OWNER_IT["assist_cta"]


@pytest.mark.parametrize("lang", LANGS)
def test_the_three_chapters_stand_in_the_narrative_while_the_gate_is_closed(page, seeded, lang):
    main = _main(page, lang)
    keys = [section["data-section"] for section in main.select(":scope > section[data-section]")]
    assert "pilot" not in keys, "gate G3 is closed"
    i = keys.index("pathways")
    assert keys[i + 1 : i + 3] == ["cooperation", "ambiti"], keys
    assert keys[-1] == "assistance", ("the page's last invitation", keys)
    assert keys.index("ambiti") < keys.index("trust") < keys.index("assistance"), keys
    # each chapter is said once, under one h2 per chapter (two for the two «ambiti»), in the page's language
    for key, minor in (("cooperation", 0), ("ambiti", 2), ("assistance", 0)):
        section = main.select_one(f"#home-{key}")
        # every band of the home is named by ONE h2 (the two «ambiti» are h3s under their band's quiet h2)
        assert len(section.select("h2")) == 1 and len(section.select("h3")) == minor and not section.select("h1"), key
        assert section.select_one("h2")["id"] == section["aria-labelledby"], key
        assert not section.select("[lang]"), (lang, key, "no text falls back to another language")
    shown = " ".join(_text(main.select_one(f"#home-{key}")) for key in ("cooperation", "ambiti", "assistance"))
    assert scan(shown) == [], lang
    with translation.override(lang):
        for source in _sources():
            assert " ".join(str(source).split()) in shown, (lang, str(source)[:60])


@pytest.mark.parametrize("lang", LANGS)
def test_with_the_gate_open_the_prescribed_sections_speak_and_the_chapters_are_not_drawn(
    page, seeded, phase3_open, lang
):
    """The three chapters say what gate G3 withholds: once it is open the prescribed sections say it — the pilot, the
    ecosystem's introduction, the questions — and the warning stays the page's last word on its paper."""
    main = _main(page, lang)
    keys = [section["data-section"] for section in main.select(":scope > section[data-section]")]
    assert not {"cooperation", "ambiti", "assistance"} & set(keys), keys
    assert "pilot" in keys and keys[-1] == "antifraud", keys


def test_no_two_neighbouring_grounds_are_of_one_kind_with_the_chapters(page, seeded):
    main = _main(page, "fr")
    sections = [s for s in main.select(":scope > section.sez") if s.get("data-section") != "hero"]
    grounds = [(s["data-section"], s["data-ground"]) for s in sections]
    kind = {"paper": "paper", "stone": "stone", "pietra": "stone"}
    for (_a, before), (_b, after) in zip(grounds, grounds[1:]):
        assert kind.get(before, before) != kind.get(after, after), grounds
    assert dict(grounds)["cooperation"] == "night" and dict(grounds)["ambiti"] in ("stone", "paper")


def test_the_pilot_tile_names_two_territories_and_no_partner(page, seeded):
    """«Il Veneto e il Marocco rappresentano il primo ambito territoriale…» (the owner's text): the chapter shows two
    TERRITORIES. Nothing presents a body as an acquired partner: no logo, no «Regione», no «partner» (the mandate, §17).

    RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: no arch, no bridge, no medallion, no plaque;
    «a photograph, a tile»): the drawing of the bridge (.home-coop__ponte) is gone; the two territories stand on a
    TILE at
    the photograph's foot (.home-coop__ambito), as text a reader and a screen reader both read — only the hyphen between
    them is decorative — and the chapter's one picture is its photograph (home.cooperation), whose alt text and caption
    claim no body either."""
    main = _main(page, "it")
    coop = main.select_one("#home-cooperation")
    assert not coop.select(".home-coop__ponte, .home-coop__nome, [class*='arch'], [class*='medal']"), (
        "the bridge is gone"
    )
    tile = coop.select_one(".home-coop__ambito")
    assert tile and not tile.get("aria-hidden")
    terre = tile.select_one(".home-coop__terre")
    assert [_text(n) for n in terre.find_all("span", recursive=False) if not n.get("aria-hidden")] == [
        "Veneto",
        "Marocco",
    ]
    assert terre.select_one(".home-coop__tratto")["aria-hidden"] == "true"
    assert len(coop.select("figure")) == 1 and coop.select_one("figure")["data-slot"] == "home.cooperation"
    assert not coop.select("svg.logo, [data-mark]")
    said = (_text(coop) + " " + " ".join(img.get("alt", "") for img in coop.select("img"))).lower()
    for claim in ("regione", "partner", "accordo", "protocollo", "convenzione"):
        assert claim not in said, claim


def test_the_calls_lead_where_they_say_and_nothing_else_is_opened(page, seeded, client):
    main = _main(page, "it")
    coop_call = main.select_one("#home-cooperation a.btn--invito")
    # ILE-7.1 (the owner's mandate of 28 Nov 2026 §17): the cooperation's call leads to the cooperation's own page
    # (it led to «La rete» while that page did not exist) — never to the Forum's page, which presents a dated event
    assert coop_call["href"] == "/it/cooperation-internationale/", coop_call["href"]
    assist_call = main.select_one("#home-assistance a.btn--invito")
    links = [coop_call, assist_call, *main.select("#home-ambiti a.home-ambito__link")]
    assert len(links) >= 3
    for link in links:
        assert client.get(link["href"]).status_code == 200, link["href"]
    # one call per band; no form, no input: the assistance leads to the contact page's authorised channels
    for key in ("cooperation", "ambiti", "assistance"):
        section = main.select_one(f"#home-{key}")
        assert len(section.select("a.btn")) <= 1 and not section.select("form, input, textarea, select, button"), key
    assert "btn--primary" not in " ".join(
        c for a in main.select("#home-assistance a, #home-cooperation a") for c in a["class"]
    )


def test_the_italian_catalogue_is_the_owner_s_wording_and_the_others_are_translations():
    c = content.HOME_CHAPTERS
    with translation.override("it"):
        assert str(c["cooperation"]["title"]) == OWNER_IT["coop_title"]
        assert str(c["cooperation"]["lead"]) == OWNER_IT["coop_lead"]
        assert str(c["cooperation"]["pilot"]) == OWNER_IT["coop_pilot"]
        assert [str(s) for s in c["cooperation"]["shores"]] == ["Veneto", "Marocco"]
        assert (
            str(c["ambiti"][0][1]) == OWNER_IT["imprese_title"] and str(c["ambiti"][0][2]) == OWNER_IT["imprese_text"]
        )
        assert str(c["ambiti"][1][1]) == OWNER_IT["formazione_title"]
        assert str(c["ambiti"][1][2]) == OWNER_IT["formazione_text"]
        assert str(c["assistance"]["title"]) == OWNER_IT["assist_title"]
        assert [str(q) for q in c["assistance"]["questions"]] == OWNER_IT["assist_questions"]
        assert str(c["assistance"]["text"]) == OWNER_IT["assist_text"]
        assert str(c["assistance"]["cta"][0]) == OWNER_IT["assist_cta"]
    with translation.override("fr"):
        french = [str(s) for s in _sources()]
    for lang in ("it", "en", "ar"):
        with translation.override(lang):
            shown = [str(s) for s in _sources()]
        assert all(t.strip() for t in shown), lang
        same = [f for f, t in zip(french, shown) if f == t and f not in ("Italy Legal Entry",)]
        assert same == [], (lang, same)
        assert all(scan(t) == [] for t in shown), lang
    with translation.override("ar"):
        assert not re.search("[٠-٩]", " ".join(str(s) for s in _sources())), "no Arabic-Indic digit"


@pytest.mark.parametrize("lang", ("ar", "it"))
def test_a_translated_text_carries_no_foreign_lang_attribute(seeded, lang):
    """str() of a lazy msgid is already its translation: services._say reads the French source first, so a translated
    text is not taken for an untranslated French one (it would be marked lang="fr" — and on an Arabic page a Latin
    lang takes the Latin display face back: the Arabic title was drawn in the serif's fallback and the serif was
    fetched)."""
    with translation.override(lang):
        views = services.home_chapters(lang)
        assert [view.key for view in views] == ["cooperation", "ambiti", "assistance"]
        for view in views:
            data = view.data
            texts = [data.get("title"), data.get("lead"), data.get("pilot"), data.get("text")]
            texts += list(data.get("shores", ())) + list(data.get("questions", ()))
            for chapter in data.get("chapters", ()):
                texts += [chapter["title"], chapter["text"]]
            for text in filter(None, texts):
                assert text.lang == "", (lang, view.key, str(text)[:40])


def test_the_partials_have_no_inline_style_script_external_resource_or_hand_written_image():
    # the photographs come from the `photo` tag (the slot registry: licensed, self-hosted, with its provenance) — a
    # partial never writes an <img>, <picture> or <figure> by hand (ILE-7.0 added the tag to the three partials)
    for name in PARTIALS:
        source = (settings.BASE_DIR / "templates" / "pages" / "home" / name).read_text(encoding="utf-8")
        body = source.split("{% endcomment %}", 1)[1]
        assert "style=" not in body and "<script" not in body and "http" not in body, name
        assert "<img" not in body and "<picture" not in body and "<figure" not in body, name
        assert "ILE-6.3" in source and "mandate" in source, name


def test_the_chapters_rules_use_the_scale_the_tokens_and_logical_properties_only():
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: the chapters are recomposed, the section's
    # banner carries «recomposed by ILE-7.0»; «space, type, hierarchy, colour, depth and movement»): the rules keep the
    # scale, the tokens, the logical properties and the page-only selectors; the plaque's «flat, no shadow, no gradient»
    # becomes «depth through the tokens only» — a shadow is a --shadow-* token, a gradient a mix of --aurora-* lights.
    css = (settings.BASE_DIR / "static" / "css" / "v5" / "_home-a.css").read_text(encoding="utf-8")
    assert "THE HOME'S CHAPTERS (ILE-6.3" in css and "recomposed by ILE-7.0" in css
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = plain[plain.index(".page-home [data-sec-state] [data-enter]") :]
    sizes = re.findall(r"font-size:\s*([^;]+);", rules)
    assert sizes and all(re.fullmatch(r"var\(--t-[a-z0-9-]+\)", s.strip()) for s in sizes), sizes
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", rules), "no raw hex"
    assert not re.search(
        r"\b(?:margin|padding|border)-(?:left|right)\b|\b(?:left|right)\s*:|text-align:\s*(?:left|right)", rules
    )
    assert "animation" not in rules and "backdrop-filter" not in rules, "transitions on the motion tokens only"
    for shadow in re.findall(r"box-shadow:\s*([^;]+);", rules):
        assert "var(--shadow-" in shadow, shadow
    for gradient in re.findall(r"background(?:-image)?:\s*([^;]*gradient[^;]*);", rules):
        assert "var(--aurora-" in gradient and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", gradient), gradient
    assert "var(--shadow-" in rules and "gradient" in rules, "the depth and the lights of the recomposed chapters"
    # a selector list is split at its top-level commas only (the shared title rule is `:is(a, b)`), and the one mirrored
    # rule — the link's arrow in a right-to-left page — may carry its [dir="rtl"] prefix; every rule is the home's
    selectors = [s.strip() for chunk in re.findall(r"([^{}]+)\{", rules) for s in re.split(r",(?![^(]*\))", chunk)]
    selectors = [s for s in selectors if s and not s.startswith("@")]
    page_only = (".page-home ", '[dir="rtl"] .page-home ')
    assert selectors and all(s.startswith(page_only) for s in selectors), [
        s for s in selectors if not s.startswith(page_only)
    ]
    assert "--f-display-inst" not in rules and "--f-inst-lat" not in rules, "the serif is gone"
    weights = set(re.findall(r"font-family:\s*var\(--f-display\);\s*font-weight:\s*([^;]+);", rules))
    assert weights == {"var(--w-heading)"}, weights

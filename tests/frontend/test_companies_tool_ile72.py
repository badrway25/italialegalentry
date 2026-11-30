"""
ILE-7.2 — «Area aziende» as a tool, «compose your request» (the owner's directive of 29 Nov 2026, 18:15: «pages become
useful, interactive digital tools»). The areas' band (#aree of /entreprises/) gains the shared filter's three groups, a
real checkbox on each of the eleven areas and the panel «Votre sélection» (count, removable chips, a mail to the site's
one address, a copy of the list).

Held here: the markup in four languages (server), the module's source and the sheet (static). The tool is judged in a
browser in test_companies_tool_browser_ile72.py. Nothing is a form: no <form>, no name attribute, nothing posted, stored
or fetched; without the script the band is the plain list of the eleven areas with the owner's call and note.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

import pytest
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import translation

from cms import forbidden
from ecosystem import services

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
SOURCE = ROOT / "static" / "js" / "src" / "aziende.js"
SHEET = ROOT / "apps" / "ecosystem" / "static" / "ecosystem" / "_aziende.css"
ENTRY = ROOT / "apps" / "ecosystem" / "static" / "ecosystem" / "companies.css"

GROUPS_IT = ("Assunzione e ingresso", "Requisiti e adempimenti", "Formazione e mobilità")
GROUP_KEYS = {
    "assunzione": ["decreto-flussi", "nulla-osta", "stagionale", "carta-blu"],
    "conformita": ["requisiti", "scadenze", "rigetti", "adempimenti"],
    "formazione": ["formazione", "mobilita", "internazionalizzazione"],
}
# the owner's order: areas 1, 2, 4, 5 | 3, 8, 9, 10 | 6, 7, 11
GROUP_INDEXES = {"assunzione": [0, 1, 3, 4], "conformita": [2, 7, 8, 9], "formazione": [5, 6, 10]}


def _band(client, lang: str, path: str = "/entreprises/") -> BeautifulSoup:
    response = client.get(f"/{lang}{path}")
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    band = BeautifulSoup(html, "html.parser").select_one("section#aree")
    assert band is not None
    return band


@pytest.fixture
def band_it(client, seeded, legal_published):
    return _band(client, "it")


# ---- data ----------------------------------------------------------------------------------------------------------
def test_each_area_has_a_stable_key_and_a_group_and_the_owner_s_order_is_kept():
    areas = services.company_areas()
    assert [a["key"] for a in areas] == [
        "decreto-flussi", "nulla-osta", "requisiti", "stagionale", "carta-blu", "formazione", "mobilita",
        "scadenze", "rigetti", "adempimenti", "internazionalizzazione",
    ]  # fmt: skip
    for group, indexes in GROUP_INDEXES.items():
        assert [areas[i]["key"] for i in indexes] == GROUP_KEYS[group], group
        assert {areas[i]["group"] for i in indexes} == {group}
    assert [g["key"] for g in services.company_area_groups()] == list(GROUP_KEYS)
    assert all(str(a["short"]) for a in areas) and len({str(a["short"]) for a in areas}) == 11


def test_the_three_groups_are_named_in_italian_as_the_brief_says(client, seeded, legal_published):
    band = _band(client, "it")
    chips = band.select("[data-filtro-chip]")
    assert [c.get_text(strip=True) for c in chips[1:]] == list(GROUPS_IT)
    assert chips[0].get_text(strip=True) == "Tutti gli ambiti"


# ---- the markup, in four languages -----------------------------------------------------------------------------------
@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_tool_is_in_the_band_in_every_language_and_never_forbidden(client, seeded, legal_published, lang):
    band = _band(client, lang)
    root = band.select_one("[data-aziende]")
    assert root is not None and root.find_parent("section") is band
    # the filter: «all» + the three groups, each chip names its anchor; no search field
    tools = band.select_one("[data-filtro-tools]")
    assert tools.has_attr("hidden"), "the tools are the script's"
    chips = band.select("[data-filtro-chip]")
    assert [c["data-filtro-chip"] for c in chips] == ["", *GROUP_KEYS]
    assert [c.get("data-filtro-anchor", "") for c in chips] == ["", *[f"aree-{k}" for k in GROUP_KEYS]]
    assert [c["aria-pressed"] for c in chips] == ["true", "false", "false", "false"]
    assert all(c.name == "button" and c["type"] == "button" for c in chips)
    assert not band.select("[data-filtro-search], input[type=search], input[type=text]")
    assert tools.select_one(".filtro__chips")["aria-label"]
    # eleven areas, each a labelled checkbox in its group, none hidden by the server
    items = band.select("ul.imprese-aree__lista > li[data-filtro-item]")
    assert len(items) == 11 and not band.select("li[hidden]")
    for group, keys in GROUP_KEYS.items():
        assert [li["data-area"] for li in items if li["data-filtro-keys"] == group] == keys
    for li in items:
        box = li.select_one("input[type=checkbox]")
        label = li.select_one("label.imprese-aree__nome")
        assert box["id"] == label["for"] == f"area-{li['data-area']}" and label.get_text(strip=True)
        assert box.has_attr("data-aziende-area") and not box.has_attr("name") and not box.has_attr("checked")
    # the panel: a live count, the call's way, the chosen chips' model, the mail, the copy, the clear
    panel = band.select_one("[data-aziende-panel]")
    assert panel["role"] == "group" and panel.select_one("h3").get_text(strip=True)
    count = panel.select_one("[data-aziende-count]")
    assert count["role"] == "status" and "{n}" in count["data-many"] and count["data-none"] and count["data-one"]
    assert count.get_text(strip=True) == count["data-none"]
    assert panel.select_one("[data-aziende-full]").has_attr("hidden")
    assert not panel.select_one("[data-aziende-empty]").has_attr("hidden")
    assert panel.select_one("[data-aziende-copy]").has_attr("hidden"), "where the clipboard is not available"
    assert panel.select_one("[data-aziende-clear]").name == "button"
    model = panel.select_one("template[data-aziende-model]")
    assert "{area}" in model["data-remove"] and model.select_one("button[type=button]")
    assert all(root.get(a) for a in ("data-email", "data-subject", "data-intro", "data-outro", "data-copied"))
    # not a form, nothing posted
    assert not band.select("form, [name], textarea, select, input:not([type=checkbox])")
    assert forbidden.scan(" ".join(band.get_text(" ").split())) == [], lang


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_mail_is_the_site_s_one_address_with_the_contact_page_s_subject(client, seeded, legal_published, lang):
    band = _band(client, lang)
    root = band.select_one("[data-aziende]")
    contact = BeautifulSoup(client.get(f"/{lang}/contact/").content.decode("utf-8"), "html.parser")
    # the Aziende panel of /contact/ writes with this subject: the same, whole
    mails = [a["href"] for a in contact.select("a[href^='mailto:']") if "subject=" in a["href"]]
    assert f"mailto:{root['data-email']}?subject={quote(root['data-subject'], safe='')}" in [
        m.replace("%2B", "+") for m in mails
    ] or any(
        m.endswith(quote(root["data-subject"], safe="/")) or m.endswith(quote(root["data-subject"], safe=""))
        for m in mails
    )
    with translation.override(lang):
        audience = str(translation.gettext("Entreprises"))
    assert root["data-subject"] == f"Italy Legal Entry — {audience}"
    link = band.select_one("a[data-aziende-mail]")
    assert link["href"].startswith(f"mailto:{root['data-email']}?subject=")
    assert "btn--secondary" in link["class"] and "btn--primary" not in link["class"]
    assert "@" in root["data-email"] and root["data-email"].count("@") == 1


def test_the_owner_s_call_and_note_are_there_with_and_without_the_script(band_it):
    call = (
        "Sei un’azienda interessata ad assumere personale straniero? Contattaci per una valutazione delle tue esigenze."
    )
    texts = [
        " ".join(p.get_text(" ").split())
        for p in band_it.select("p.imprese-aree__invito-testo, p.imprese-aree__selezione-testo")
    ]
    assert texts == [call, call], "the plain band's call, and the panel's while nothing is chosen"
    note = band_it.select_one("p.imprese-aree__nota[data-notice='company-areas']")
    assert note is not None and not note.has_attr("hidden") and not note.find_parent(attrs={"hidden": True})
    assert not note.find_parent("details") and not band_it.select("details, summary")
    plain = band_it.select_one(".imprese-aree__invito a.btn--invito")
    assert plain["href"] == "#formulaire"


@pytest.mark.parametrize("state", ["closed", "opened"])
def test_the_page_is_right_with_gate_g3_closed_and_open(request, state):
    request.getfixturevalue("seeded")
    request.getfixturevalue("legal_published")
    if state == "opened":
        request.getfixturevalue("phase3_open")
    client = request.getfixturevalue("client")
    response = client.get("/it/entreprises/")
    html = response.content.decode("utf-8")
    soup = BeautifulSoup(html, "html.parser")
    assert len(soup.select("section#aree")) == 1 and len(soup.select("h1")) == 1
    assert len(soup.select("[data-ground=night]")) == 1 or len(soup.select("section.sez[data-ground=night]")) == 1
    assert len(soup.select("main .btn--primary")) <= 1, "the page's one primary is the needs form's submit"
    assert html.count('src="/static/js/dist/aziende.js') == 1 and html.count('src="/static/js/dist/filtro.js') == 1
    assert '<script type="module" src="/static/js/dist/aziende.js' in html
    assert "style=" not in html.split("<main", 1)[1].split("</main>", 1)[0]


# ---- the module ------------------------------------------------------------------------------------------------------
def _code(path: Path) -> str:
    code = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    return re.sub(r"(?m)^\s*//[^\n]*|(?<=[;{}\s])//[^\n]*", "", code)


def test_the_module_fetches_nothing_stores_nothing_and_writes_no_markup():
    source = SOURCE.read_text(encoding="utf-8")
    code = _code(SOURCE)
    for banned in (
        "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "import(", "localStorage", "sessionStorage",
        "document.cookie", "indexedDB", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
        "new Function", ".submit(", "FormData",
    ):  # fmt: skip
        assert banned not in code, banned
    assert not re.search(r"https?://", source)
    # the motion gate: never its own animation clock
    assert ".animate(" not in code and "requestAnimationFrame" not in code
    # RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: Motion in the interior pages, «the composition
    # of the businesses' requests»). Was: the module moves with the gate's play() on token curves. Now: it moves through
    # the engine's door (static/js/src/moto/pronto.js — springs, FLIP), which asks the gate itself and falls back to
    # play(); the module still imports neither the engine nor the library, and animates nothing by its own hand.
    assert 'from "./moto/pronto.js"' in code and "moto/engine" not in code
    assert "springTo(" in code and "glide(" in code and ".animate(" not in code and "requestAnimationFrame" not in code
    # the clipboard is written on a click only, and only where it exists
    assert "navigator.clipboard.writeText" in code and "navigator.clipboard &&" in code
    assert code.count("writeText(") == 1 and "click" in code
    assert "encodeURIComponent" in code and "mailto:" in code


def test_the_sheet_uses_tokens_logical_properties_and_hides_nothing_without_script():
    raw = SHEET.read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css), "tokens only"
    assert "clamp(" not in css and "text-transform" not in css and "backdrop-filter" not in css
    sizes = re.findall(r"font-size:\s*([^;]+);", css)
    assert sizes and all(size.startswith("var(--t-") for size in sizes), sizes
    assert not re.search(r"(?<![a-z-])(margin|padding|border)-(left|right)\b|(?<![a-z-])(left|right):", css)
    assert not re.search(r"text-align:\s*(left|right)", css)
    assert "@keyframes" not in css and "animation:" not in css, "the motion is a transition and the script's gate"
    assert not re.search(r"\btranslate[XY(]|transform:\s*translate", css), "no numeric offset to mirror"
    known = (ROOT / "static" / "css" / "v5" / "tokens.css").read_text(encoding="utf-8")
    known += (ROOT / "static" / "css" / "v5" / "_filtro.css").read_text(encoding="utf-8")  # the filter's own properties
    for var in set(re.findall(r"var\((--[a-z0-9-]+)", css)):
        assert f"{var}:" in known, var
    # the plain band: panel, checkboxes and ticks are not drawn; the tool is drawn under html.js only
    assert re.search(r"\.imprese-aree__selezione \{ display: none; \}", css)
    assert re.search(r"\.imprese-aree__casella,\s*\.imprese-aree__spunta \{ display: none; \}", css)
    assert "html.js .imprese-aree__invito { display: none; }" in css
    assert re.search(r"html\.js \.imprese-aree__selezione \{[^}]*display: grid", css)
    assert "position: sticky" in css and "--header-h-scrolled" in css
    # the three custom properties of the shared filter are restated for the night
    assert all(f"{p}:" in css for p in ("--filtro-on", "--filtro-on-ink", "--filtro-field"))
    assert ":focus-visible" in css and "outline: 2px solid" in css
    assert ".btn--primary" not in css


def test_the_entry_imports_the_shared_filter_and_the_tool_s_sheet_and_not_main_css():
    entry = ENTRY.read_text(encoding="utf-8")
    assert '@import url("../css/v5/_filtro.css");' in entry
    assert entry.index("_companies.css") < entry.index("_aziende.css")
    assert "_filtro" not in (ROOT / "static" / "css" / "main.css").read_text(encoding="utf-8")
    assert (ROOT / "static" / "js" / "dist" / "aziende.js").exists(), "npm run build:js"
    assert (ROOT / "static" / "css" / "dist" / "ecosystem" / "companies.css").exists()


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_phone_s_bar_is_in_the_markup_hidden_and_leads_to_the_panel(client, seeded, legal_published, lang):
    """ILE-7.2 integration (the lane's QA): under 64 rem the panel stands after the eleven rows; while something is
    chosen a one-line bar stays at the foot of the list's view. In the markup it is `hidden` (the script's), its count
    is for the eye only (the panel's status says it aloud, once) and its link leads to the panel's title."""
    band = _band(client, lang)
    bar = band.select_one("[data-aziende-dock]")
    assert bar is not None and bar.has_attr("hidden") and bar.find_parent(attrs={"data-filtro": True}) is not None
    count = bar.select_one("[data-aziende-dock-count]")
    assert count["aria-hidden"] == "true" and not count.get_text(strip=True) and not bar.has_attr("role")
    link = bar.select_one("a")
    assert link["href"] == "#aree-selezione" and link.get_text(strip=True) and not bar.select("svg, button")
    assert band.select_one("[data-aziende-panel] h3")["id"] == "aree-selezione"
    if lang == "it":
        assert link.get_text(strip=True) == "Vedi la selezione"

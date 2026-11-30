"""
ILE-7.8 — the result's next steps as a checklist a person can use (the owner's mandate of 29 Nov 2026, 18:15: «le
pagine diventino progressivamente strumenti digitali utili e interattivi»; roadmap §9, orientation, checklists).

Server: every step but the cautions («warnings») carries a real checkbox with its words as the label; the boxes, the
progress line and the two buttons are `hidden` in the markup (the script shows them: without it the list reads as
before); the words of each step are unchanged; the session's id keys the ticks; the same in four languages, gate G3
closed and open. Static: the script (tests/frontend/test_orientation_ile72.py bans storage from orienta.js; this one is
its own entry) — no request, no cookie, no localStorage, no markup injected, ONE sessionStorage key under one prefix.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from django.conf import settings

from orientation.tests.conftest import walk

pytestmark = pytest.mark.django_db

WORK = [("objective", "work"), ("work_profile", "salaried"), ("training_interest", "true")]
SRC = Path(settings.BASE_DIR) / "static" / "js" / "src" / "lista.js"


def _page(client, lang="fr", answers=WORK):
    response = client.post(f"/{lang}/orientation/")
    done = walk(client, response["Location"], answers)
    response = client.get(done["Location"])
    return response, BeautifulSoup(response.content, "html.parser")


def _check(client, lang):
    response, page = _page(client, lang)
    section = page.select_one("section.wizard-result__checklist")
    assert section is not None
    groups = section.select(".wizard-result__group")
    assert groups
    ticks = 0
    for group in groups:
        items = group.select(".wizard-result__list > li")
        assert items
        if "wizard-result__group--warnings" in group["class"]:
            assert not group.select("input"), "a caution is not a task"
            assert "wizard-result__list--steps" not in group.select_one("ul")["class"]
            continue
        for item in items:
            box, label = item.select_one("input[type=checkbox]"), item.select_one("label")
            assert box is not None and label is not None and label["for"] == box["id"]
            assert box.has_attr("hidden") and box.has_attr("data-checklist-item"), "shown by the script only"
            assert " ".join(label.get_text().split()), "the step's words are its label"
            ticks += 1
    assert ticks >= 1
    assert section.select_one("[data-checklist-tools]").has_attr("hidden")
    # RESTATED for ILE-7.9 (one «print this page» on the page: the foot's). Was: the hooks "progress", "copy", "print",
    # the last two `hidden`. Now: "progress" and "copy" — the copy and its row `hidden` until the script finds a
    # clipboard —, no print button of the checklist's own, and the page's one print button where it was
    for hook in ("progress", "copy"):
        assert section.select_one(f"[data-checklist-{hook}]") is not None
    copy = section.select_one("[data-checklist-copy]")
    assert copy.has_attr("hidden") and copy.find_parent("p").has_attr("hidden")
    assert section.select_one("[data-checklist-print]") is None
    assert len(page.select(".js-print")) == 1, "one print button on the page"
    assert section.select_one("[data-checklist-progress]")["aria-live"] == "polite"
    assert section.select_one("[data-checklist-feedback]")["aria-live"] == "polite"
    assert re.fullmatch(r"[0-9a-f-]{36}", section["data-session"]), "the questionnaire session's id keys the ticks"
    assert "{done}" in section["data-progress"] and "{total}" in section["data-progress"]
    assert section["data-copied"] and section["data-failed"]
    scripts = [s["src"] for s in page.select("script[src]")]
    assert any(s.endswith("js/dist/lista.js") for s in scripts) and any(
        s.endswith("js/dist/orienta.js") for s in scripts
    )
    return page, ticks


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_steps_are_ticked_with_real_checkboxes_and_nothing_is_shown_without_script(
    client, seeded, active_ruleset, lang
):
    _check(client, lang)


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_same_with_the_pathways_gate_open(client, seeded, active_ruleset, phase3_open, legal_published, lang):
    page, _ = _check(client, lang)
    warnings = page.select_one(".wizard-result__group--warnings")
    assert warnings is not None and not warnings.select("input"), "the anti-fraud link is a caution's line, not a task"


def test_the_words_of_each_step_are_those_of_the_presentation(client, seeded, active_ruleset):
    from orientation import services

    response, page = _page(client, "fr")
    section = page.select_one("section.wizard-result__checklist")
    session = response.context["session"]
    groups = services.present_result(session.result)["checklist_groups"]
    for group, block in zip(groups, section.select(".wizard-result__group"), strict=True):
        shown = [" ".join(li.get_text().split()) for li in block.select(".wizard-result__list > li")]
        wanted = [" ".join(item["text"].split()) for item in group["items"]]
        assert shown[: len(wanted)] == wanted, group["key"]


def test_the_new_words_exist_in_the_four_languages(client, seeded, active_ruleset):
    for lang, progress in (
        ("it", "Passaggi spuntati"),
        ("en", "Steps ticked"),
        ("fr", "Étapes cochées"),
        ("ar", "الخطوات"),
    ):
        _, page = _page(client, lang)
        assert page.select_one("[data-checklist]")["data-progress"].startswith(progress)
    _, page = _page(client, "it")
    assert "Copia l’elenco" in page.select_one("[data-checklist-copy]").get_text()
    assert "Le caselle che spunti" in page.select_one(".wizard-result__tools-note").get_text(), "«tu» in Italian"


# ---- static --------------------------------------------------------------------------------------------------------


def test_the_script_asks_nothing_stores_one_tab_key_and_writes_no_markup():
    src = re.sub(r"(?m)^\s*(//|\*|/\*\*).*$", "", SRC.read_text(encoding="utf-8"))  # the code, not its comments
    for banned in (
        "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "document.cookie", "localStorage", "indexedDB",
        "innerHTML", "outerHTML", "insertAdjacentHTML", "setAttribute(\"style\"", ".style.cssText", "eval(",
    ):  # fmt: skip
        assert banned not in src, banned
    assert src.count("sessionStorage") == 1, "one door to the storage"
    assert src.count("KEY_PREFIX") == 2 and 'const KEY_PREFIX = "ile:orientation:checklist:";' in src
    assert src.count("setItem(") == 1 and "JSON.stringify(ticked)" in src, "the indexes only"
    assert "navigator.clipboard.writeText" in src and "typeof navigator.clipboard.writeText" in src
    # RESTATED for ILE-7.9 (the owner's directive of 30 Nov 2026, 08:36 §3 and 13:41 §9: no needless duplication).
    # Was: `"window.print()" in src` — the checklist had its own «Imprimer cette page» beside the foot's identical
    # button. Now: ONE print button on the page, the foot's (orienta.js); this script prints nothing.
    assert "print" not in re.sub(r"/[*].*?[*]/", "", src, flags=re.S) and "style.setProperty(" in src
    assert not re.search(r"^\s*import\s", src, re.M), "a script of its own, no shared chunk"

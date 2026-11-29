"""
ILE-7.2 — the contact page: an individual says what the request is about (the owner's mandate of 28 Nov 2026, §19
«Assistenza professionale»; his directive of 29 Nov 2026, 18:15: «pages become useful, interactive digital tools»).

The individuals' panel of «À qui s'adresse votre demande ?» says the owner's three situations — the questions already
said on the home, in his order and his words — and his sentence about the professionals. Without script they are three
lines of text. With it each is a button (one pressed at a time; pressing it again releases it) and the chosen
situation is written in the SUBJECT of the panel's message and said in a live line.

What is held: his words character for character; no form, no field, no document asked; the same ONE public address;
the default subject untouched until the visitor chooses; the three other panels unchanged.
"""

from __future__ import annotations

import os
from urllib.parse import unquote

import pytest
from bs4 import BeautifulSoup
from django.utils import translation

from cms.forbidden import scan
from pages import content
from pages.tests.conftest import LANGS

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

QUESTIONS_IT = [
    "Hai ricevuto il rigetto di un visto?",
    "Incontri difficoltà nelle procedure amministrative?",
    "Desideri approfondire la tua situazione giuridica?",
]
PROFESSIONALS_IT = (
    "Attraverso Italy Legal Entry è possibile inoltrare una richiesta di assistenza per una valutazione individuale "
    "da parte di professionisti abilitati. Le eventuali prestazioni legali saranno svolte autonomamente dai "
    "professionisti incaricati, mediante uno specifico incarico professionale."
)


def _block(client, lang: str) -> BeautifulSoup:
    response = client.get(f"/{lang}/contact/")
    assert response.status_code == 200
    return BeautifulSoup(response.content.decode(), "html.parser").select_one("[data-pubblici]")


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_the_individuals_panel_says_the_three_situations_and_the_others_do_not(client, seeded, lang):
    block = _block(client, lang)
    boxes = block.select("[data-pubblici-situazioni]")
    assert len(boxes) == 1 and boxes[0].find_parent(id="pubblici-particuliers") is not None
    box = boxes[0]
    with translation.override(lang):
        questions = [str(q) for q in content.HOME_CHAPTERS["assistance"]["questions"]]
        shorts = [str(s) for s in content.CONTACT_SITUATIONS]
        title = str(content.HOME_CHAPTERS["assistance"]["title"])
        professionals = str(content.HOME_CHAPTERS["assistance"]["text"])
        audience = str(content.CONTACT_AUDIENCES[0][1])
    rows = box.select("li[data-pubblici-caso]")
    assert [row.get_text(strip=True) for row in rows] == questions, "the owner's three questions, in his order"
    assert [row["data-pubblici-caso"] for row in rows] == shorts
    assert box.select_one("h4.pubblici__domanda").get_text(strip=True) == title
    assert box.select_one("p.pubblici__professionisti").get_text(strip=True) == professionals
    assert box["data-subject"] == f"Italy Legal Entry — {audience}"
    status = box.select_one("p[role='status'][data-pubblici-oggetto]")
    assert status is not None and "{s}" in status["data-said"] and not status.get_text(strip=True)
    # not a form: no control at all in the markup (the script makes the buttons), nothing asked, nothing hidden
    assert not box.select("form, input, textarea, select, button, [hidden], [name]")
    assert scan(box.get_text(" ", strip=True)) == []
    # the message's default subject is untouched, and the address is the panel's one
    mail = box.find_parent(id="pubblici-particuliers").select_one("a[data-pubblici-posta]")
    assert unquote(mail["href"].partition("?subject=")[2]) == f"Italy Legal Entry — {audience}"
    assert len(block.select("a[data-pubblici-posta]")) == 4, "each panel's message is marked for the script"


@pytest.mark.django_db
def test_the_italian_words_are_the_owner_s(client, seeded):
    box = _block(client, "it").select_one("[data-pubblici-situazioni]")
    assert [row.get_text(strip=True) for row in box.select("li[data-pubblici-caso]")] == QUESTIONS_IT
    assert box.select_one("h4").get_text(strip=True) == "Hai bisogno di una valutazione personalizzata?"
    assert box.select_one("p.pubblici__professionisti").get_text(strip=True) == PROFESSIONALS_IT


# ------------------------------------------------------------------------------------------------------- in a browser
STATE = """() => { const box = document.querySelector('[data-pubblici-situazioni]');
  const mail = box.closest('[data-pubblici-panel]').querySelector('[data-pubblici-posta]').getAttribute('href');
  return {pressed: [...box.querySelectorAll('button.pubblici__scelta')].map((b) => b.getAttribute('aria-pressed')),
          to: mail.split('?')[0], subject: decodeURIComponent(mail.split('subject=')[1] || ''),
          said: box.querySelector('[data-pubblici-oggetto]').textContent,
          over: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }"""


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        try:
            instance = p.chromium.launch()
        except Exception as exc:  # pragma: no cover - browser not installed
            pytest.skip(f"Chromium not available: {exc}")
        yield instance
        instance.close()


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("lang, width", [("it", 1440), ("ar", 390)])
def test_a_chosen_situation_is_written_in_the_subject_and_released_by_a_second_press(
    browser, live_server, seeded, lang, width
):
    context = browser.new_context(viewport={"width": width, "height": 900})
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server.url}/{lang}/contact/", wait_until="networkidle")
        rest = page.evaluate(STATE)
        base = rest["subject"]
        assert rest["pressed"] == ["false", "false", "false"] and rest["said"] == "" and rest["over"] <= 0, rest
        short = page.evaluate("document.querySelectorAll('button.pubblici__scelta')[0].dataset.subject")
        # with the keyboard: the buttons are reached and pressed
        page.locator("button.pubblici__scelta").first.focus()
        page.keyboard.press("Enter")
        first = page.evaluate(STATE)
        assert first["pressed"] == ["true", "false", "false"] and first["subject"] == f"{base} — {short}", first
        assert first["subject"] in first["said"] and first["to"] == rest["to"], "said, and the address untouched"
        page.locator("button.pubblici__scelta").nth(2).click()
        third = page.evaluate(STATE)
        assert third["pressed"] == ["false", "false", "true"] and third["subject"].startswith(f"{base} — "), third
        page.locator("button.pubblici__scelta").nth(2).click()
        back = page.evaluate(STATE)
        assert back["pressed"] == ["false", "false", "false"] and back["subject"] == base and back["said"] == "", back
        assert errors == []
    finally:
        context.close()


@pytest.mark.browser
@pytest.mark.django_db(transaction=True)
def test_without_javascript_the_situations_are_three_lines_of_text(browser, live_server, seeded):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/it/contact/", wait_until="load")
        assert page.locator("[data-pubblici-caso]:visible").count() == 3
        assert page.locator("button.pubblici__scelta").count() == 0
        assert page.locator(".pubblici__professionisti:visible").count() == 1
    finally:
        context.close()

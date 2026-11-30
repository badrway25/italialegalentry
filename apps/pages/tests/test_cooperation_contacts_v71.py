"""ILE-7.1 — the cooperation page and the contacts by audience (the owner's mandate of 28 Nov 2026, §17 and §20; his
corrective mandate of 29 Nov 2026, §14 «Cooperazione», «Contatti e assistenza»).

/cooperation-internationale/ presents a MODEL and the real pages that answer for it today: the owner's two paragraphs,
the pilot's two territories (never two partners), the three dimensions the mandate names, the places. Nothing that has
not happened is shown: no partner, no logo, no meeting held, no agreement, no result; the agenda lists only the
appointments an editor has published.

/contact/ organises the contacts for four audiences — individuals, businesses, professionals, bodies and institutions —
with the ways forward that exist today and the one public address. No new form, no new recipient, no new channel.
"""

from __future__ import annotations

import datetime as dt
import re
from urllib.parse import unquote

import pytest
from bs4 import BeautifulSoup
from django.urls import reverse
from django.utils import translation

from cms.forbidden import scan
from cms.models import PublicationStatus
from forum.models import ForumNextEvent
from pages import content
from pages.tests.conftest import LANGS

pytestmark = pytest.mark.django_db

COOPERATION = {
    "fr": "/fr/cooperation-internationale/",
    "it": "/it/cooperation-internationale/",
    "en": "/en/cooperation-internationale/",
    "ar": "/ar/cooperation-internationale/",
}
OWNER_IT = (
    "Italy Legal Entry si sviluppa attraverso un percorso di dialogo e cooperazione internazionale, valorizzando le "
    "relazioni tra realtà professionali, economiche, formative e istituzionali."
)
PILOT_IT = (
    "Il Veneto e il Marocco rappresentano il primo ambito territoriale individuato per lo sviluppo di un progetto "
    "pilota"
)


def _soup(client, path):
    response = client.get(path)
    assert response.status_code == 200, path
    return BeautifulSoup(response.content.decode(), "html.parser")


# ------------------------------------------------------------------------------------------------ the cooperation page
@pytest.mark.parametrize("lang", LANGS)
def test_the_cooperation_page_answers_in_every_language_with_one_h1_and_its_model(client, seeded, lang):
    soup = _soup(client, COOPERATION[lang])
    main = soup.find("main")
    assert len(main.find_all("h1")) == 1
    lanes = main.select(".coop-corsia")
    assert len(lanes) == 3, "the three dimensions the mandate names: professional, economic, training"
    assert all(lane.find("h3").get_text(strip=True) and lane.find("p").get_text(strip=True) for lane in lanes)
    assert len(main.select(".coop-terra")) == 2, "two territories"
    assert scan(main.get_text(" ", strip=True)) == [], "no forbidden claim"
    assert soup.find("html")["dir"] == ("rtl" if lang == "ar" else "ltr")


def test_the_page_says_the_owners_words_and_names_two_territories_never_two_partners(client, seeded):
    soup = _soup(client, COOPERATION["it"])
    text = soup.find("main").get_text(" ", strip=True)
    assert OWNER_IT in text and PILOT_IT in text, "the owner's two paragraphs, character for character"
    assert [t.get_text(strip=True) for t in soup.select(".coop-terra")] == ["Veneto", "Marocco"]
    lowered = text.lower()
    for claim in (
        "regione del veneto",
        "regione veneto",
        "partner ufficiale",
        "accordo firmato",
        "protocollo d’intesa",
    ):
        assert claim not in lowered, claim
    # RESTATED for ILE-7.10 (the owner's directive of 30 Nov 2026, 13:41 §5 «Cooperazione internazionale: … i territori
    # interessati»). Was: one photograph, the towers of an unnamed city («tours-quartier-contemporain»). Now: a diptych
    # for the pilot's two territories — a street corner, a harbour on a strait —, still no logo of anyone: the only
    # images of the page's body are the registry's two frames. Stock is never documentary: no caption, no label, and
    # neither the alts nor the file names say a place
    images = soup.find("main").find_all("img")
    frames = [image["src"].rsplit("/", 1)[-1].split("-4x5-")[0] for image in images]
    assert frames == ["cyclistes-immeuble-volets-verts", "port-detroit-ville-blanche"], images
    assert all(image.get("alt") for image in images), "each frame says what it shows"
    head = soup.find("main").select_one(".coop-testa")
    assert len(head.select(".coop-testa__terra figure[data-slot]")) == 2 and not head.find("figcaption")
    said = " ".join([image["alt"] for image in images] + [image["src"] for image in images]).lower()
    for place in ("veron", "vérone", "tang", "venet", "vénétie", "maroc", "morocc"):
        assert place not in said, place


@pytest.mark.parametrize("lang", LANGS)
def test_every_place_of_the_cooperation_is_a_real_page_that_answers(client, seeded, lang):
    soup = _soup(client, COOPERATION[lang])
    places = soup.select("a.coop-luogo")
    assert len(places) >= 3, "the Forum, the network, the promoter (the pilot's page once gate G3 opens)"
    for place in places:
        assert place.select_one(".coop-luogo__nome").get_text(strip=True)
        assert client.get(place["href"]).status_code == 200, place["href"]
    assert not any("projet-pilote" in place["href"] for place in places), (
        "gate G3 is closed: the pilot's page is not offered"
    )


def test_the_agenda_is_drawn_only_when_an_editor_published_an_appointment(client, seeded):
    from forum import services as forum_services

    assert "coop-agenda" not in client.get(COOPERATION["fr"]).content.decode(), "never «to be announced»"
    event = forum_services.current_event()
    assert event is not None
    ForumNextEvent.objects.create(event=event, title="Brouillon", date=dt.date(2027, 1, 20))
    assert "Brouillon" not in client.get(COOPERATION["fr"]).content.decode()
    row = ForumNextEvent.objects.create(
        event=event, title="Rencontre publiée", date=dt.date(2027, 1, 22), place="Venise"
    )
    row.status = PublicationStatus.PUBLISHED
    row.save()
    html = client.get(COOPERATION["fr"]).content.decode()
    assert "coop-agenda" in html and "Rencontre publiée" in html and "Venise" in html


def test_the_page_is_in_the_sitemap_the_navigation_and_the_homes_chapter(client, seeded):
    assert reverse("pages:cooperation").endswith("/cooperation-internationale/")
    assert "cooperation-internationale/" in client.get("/sitemap.xml").content.decode()
    home = _soup(client, "/it/")
    nav = [a["href"] for a in home.select(".site-header a[href]")]
    assert "/it/cooperation-internationale/" in nav, "an entry of the «Chi siamo» panel"
    call = home.select_one("[data-section='cooperation'] a.btn")
    assert call and call["href"] == "/it/cooperation-internationale/", (
        "the home's cooperation chapter leads to its page"
    )


# ------------------------------------------------------------------------------------------------ the contacts
@pytest.mark.parametrize("lang", LANGS)
def test_the_contact_page_organises_four_audiences_with_real_ways_forward(client, seeded, lang):
    soup = _soup(client, f"/{lang}/contact/")
    block = soup.select_one("[data-pubblici]")
    assert block is not None
    tabs = block.select("[data-pubblici-tab]")
    panels = block.select("[data-pubblici-panel]")
    assert [t["href"] for t in tabs] == [f"#pubblici-{key}" for key, *_ in content.CONTACT_AUDIENCES]
    assert [p["id"] for p in panels] == [f"pubblici-{key}" for key, *_ in content.CONTACT_AUDIENCES]
    assert len(panels) == 4, "individuals, businesses, professionals, bodies and institutions"
    with translation.override(lang):
        labels = [str(label) for _key, label, *_ in content.CONTACT_AUDIENCES]
    assert [t.get_text(strip=True) for t in tabs] == labels
    for panel in panels:
        assert panel.find("h3").get_text(strip=True) and panel.find("p").get_text(strip=True)
        links = [a["href"] for a in panel.find_all("a")]
        pages = [href for href in links if not href.startswith("mailto:")]
        for href in pages:
            assert client.get(href).status_code == 200, (lang, href, "never a dead link")
        mails = [href for href in links if href.startswith("mailto:")]
        assert len(mails) == 1, "the one public address, once in each panel"


def test_every_panel_writes_to_the_one_public_address_with_a_subject_that_names_the_audience(client, seeded, settings):
    soup = _soup(client, "/it/contact/")
    address = soup.select_one("#contact-address").get_text(strip=True)
    assert address and "@" in address
    subjects = []
    for panel in soup.select("[data-pubblici-panel]"):
        href = next(a["href"] for a in panel.find_all("a") if a["href"].startswith("mailto:"))
        to, _sep, query = href[len("mailto:") :].partition("?subject=")
        assert to == address, "no second address: the site's one public address"
        subjects.append(unquote(query))
    assert subjects == [
        "Italy Legal Entry — Privati",
        "Italy Legal Entry — Aziende",
        "Italy Legal Entry — Professionisti",
        "Italy Legal Entry — Enti e istituzioni",
    ]


def test_the_audiences_open_no_form_and_ask_no_document(client, seeded):
    """Mandate §19: «do not get round the gate with a parallel form; ask no document and no sensitive datum»."""
    soup = _soup(client, "/it/contact/")
    block = soup.select_one("[data-pubblici]")
    assert block.find("form") is None and block.find("input") is None and block.find("textarea") is None
    note = block.select_one(".pubblici__nota").get_text(" ", strip=True)
    assert re.search(r"Non inviare documenti né dati sensibili", note), note
    assert soup.find("main").find("form") is None, "gate G2 is closed: the page's own form is not drawn either"


def test_without_script_every_panel_is_readable_and_reachable(client, seeded):
    """Progressive enhancement: the four names are links to four panels that all stand in the page."""
    soup = _soup(client, "/fr/contact/")
    block = soup.select_one("[data-pubblici]")
    assert not block.select("[hidden]"), "nothing is hidden in the markup: the script hides, never the server"
    assert not block.select("[role='tablist'], [role='tab'], [role='tabpanel']"), "the roles are the script's"
    for tab in block.select("[data-pubblici-tab]"):
        assert block.select_one(tab["href"]) is not None

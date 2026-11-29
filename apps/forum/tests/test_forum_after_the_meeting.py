"""The Forum's page once its launch meeting is over, gate G4 still closed (ILE-6.4 — the owner's decision of 29 Nov
2026:
«an event of 2 October 2026 must not be presented as future»; «distinguish past events, future initiatives and the
permanent project»; «do not invent meetings held, speakers, results»; «do not open G4 indiscriminately»).

forum.services.page_context sets `event_is_past` when the mode is still EVENT and the edition's end has passed. The page
then presents: the Forum as the permanent space its prescribed texts describe; the launch meeting as a past fact — its
date, place and patronage in the hero's card, its programme AS ANNOUNCED; the next appointments an editor published.
Nothing else: no registration, no «are expected», no announced speaker, no event markup, nothing of gate G4's own.
"""

from __future__ import annotations

import datetime as dt
import re

import pytest
from django.utils.html import escape

from cms import locked_content
from cms.forbidden import scan
from forum import services
from forum.models import ForumMode, ForumNextEvent, ForumOutcome

pytestmark = pytest.mark.django_db

LANGS = ("fr", "it", "en", "ar")


def _page(client, lang="fr"):
    response = client.get(f"/{lang}/forum/")
    assert response.status_code == 200
    return response.content.decode()


def _text(key: str) -> str:
    return escape(locked_content.text(key, "fr"))


def test_the_mode_is_still_the_event_s_and_the_page_knows_the_meeting_is_over(after_midnight_in_rome, rf, event):
    """Gate G4 is not opened by the clock: the mode stays EVENT; only the presentation follows the date."""
    assert event.effective_mode() == ForumMode.EVENT and event.has_ended()
    ctx = services.page_context(rf.get("/fr/forum/"), event)
    assert ctx["event_is_past"] is True and ctx["is_permanent"] is False
    assert ctx["registration_open"] is False and ctx["jsonld"] == ""
    assert ctx["next_events"] == []
    for gated in ("outcomes", "media_items", "documents", "interventions", "agreements", "partners"):
        assert gated not in ctx, (gated, "gate G4's own")


def test_before_the_meeting_nothing_changes(before_the_forum, rf, event):
    ctx = services.page_context(rf.get("/fr/forum/"), event)
    assert ctx["event_is_past"] is False and ctx["jsonld"]


@pytest.mark.parametrize("lang", LANGS)
def test_the_meeting_is_no_longer_announced(after_midnight_in_rome, client, event, lang):
    html = _page(client, lang)
    # nothing that speaks of the meeting in the future
    for anchor in ("forum-speakers", "forum-registration"):
        assert f'id="{anchor}"' not in html, anchor
    # (by structure, in every language: the Arabic page renders the prescribed words in Arabic)
    assert "forum-programme__note" not in html, "«the detailed programme is being defined»"
    assert "forum-speakers" not in html, "«are expected, among others…» and the announced functions"
    assert 'type="application/ld+json"' not in html, "no scheduled-event markup for a past date"
    assert "data-registration" not in html and "#forum-registration" not in html
    if lang != "ar":
        assert _text("p2.forum.programme.note") not in html and _text("p2.forum.speakers.body") not in html
    # the Forum itself, as the prescribed texts describe it
    for anchor in ("forum-who", "forum-why", "forum-what", "forum-objectives", "forum-audience", "forum-programme"):
        assert f'id="{anchor}"' in html, anchor
    assert _text("p2.forum.header.title") in html, "the Forum's name is kept in every language"
    assert 'id="forum-cta"' in html
    assert scan(re.sub(r"<[^>]+>", " ", html.split("<main", 1)[1].split("</main>", 1)[0])) == []


def test_the_launch_meeting_is_a_past_fact_with_its_date_its_place_and_its_patronage(
    after_midnight_in_rome, client, event
):
    """The patronage line stands in the launch meeting's own card, with its date and place — the meeting it was given
    for — never as a standing claim about the project."""
    html = _page(client)
    card = html.split('class="forum-hero__scheda"', 1)[1].split("</header>", 1)[0]
    assert "Rencontre de lancement :" in card
    assert _text("p2.forum.header.meta") in card and _text("p2.forum.header.patronage") in card
    assert "<time" not in card, "a past date is not marked up as an appointment"
    assert html.count(_text("p2.forum.header.patronage")) == 1, "said once, in the meeting's card"
    assert "Dialogue institutionnel permanent" in html and "Événement institutionnel" not in html


def test_its_programme_is_shown_as_announced_in_the_prescribed_order(after_midnight_in_rome, client, event):
    html = _page(client)
    chapter = html.split('id="forum-programme"', 1)[1].split("</section>", 1)[0]
    assert ">La rencontre de lancement<" in chapter and "Programme annoncé" in chapter
    assert f">{_text('p2.forum.programme.title')}<" not in chapter, "no longer the announcement's title"
    items = locked_content.get("p2.forum.programme.items", "fr")[0]
    positions = [chapter.index(escape(item.split(" — ")[-1])) for item in items]
    assert positions == sorted(positions) and len(positions) == 8
    nav = html.split('class="forum-localnav"', 1)[1].split("</nav>", 1)[0]
    assert 'href="#forum-programme">La rencontre de lancement<' in nav and "forum-registration" not in nav


def test_next_appointments_are_drawn_only_when_an_editor_published_one(
    after_midnight_in_rome, client, event, published
):
    assert 'id="forum-next-events"' not in _page(client), "never «to be announced»"
    ForumNextEvent.objects.create(event=event, title="Brouillon", date=dt.date(2026, 12, 10))
    assert "Brouillon" not in _page(client)
    published(
        ForumNextEvent.objects.create(
            event=event, title="Rencontre publiée", date=dt.date(2026, 12, 12), place="Venise"
        )
    )
    html = _page(client)
    assert 'id="forum-next-events"' in html and "Rencontre publiée" in html and 'href="#forum-next-events"' in html


def test_what_gate_g4_holds_stays_closed(after_midnight_in_rome, client, event, published):
    """Outcomes, interventions, documents, agreements and partners are the permanent Forum's (gate G4): a published
    row is not shown while the gate is closed, whatever the date."""
    published(ForumOutcome.objects.create(event=event, title="Résultat publié", text="Texte du résultat"))
    html = _page(client)
    assert "Résultat publié" not in html and 'id="forum-outcomes"' not in html
    assert "FORUM PERMANENT" not in html.split("<main", 1)[1].split('id="forum-objectives"', 1)[0], (
        "the permanent title is G4's"
    )

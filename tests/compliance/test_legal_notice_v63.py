"""The project's legal notice in the colophon (ILE-6.3 — the owner's mandate of 28 Nov 2026, §22).

«Italy Legal Entry è un'iniziativa privata, indipendente e complementare ai servizi istituzionali…»: on every public
page, in the footer's «Le projet» column, in the page's language, in both states of gate G3. Editorial (the catalogue):
it adds to the published legal pages and replaces none of their approved texts.
"""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup
from django.utils import translation

from cms.forbidden import scan

pytestmark = pytest.mark.django_db

LANGS = ("fr", "it", "en", "ar")
OWNER_IT = (
    "Italy Legal Entry è un’iniziativa privata, indipendente e complementare ai servizi istituzionali. Non costituisce "
    "un’autorità pubblica, non sostituisce le amministrazioni competenti e non garantisce il rilascio di visti, permessi "
    "di soggiorno o altri provvedimenti amministrativi. Le informazioni generali e gli strumenti automatizzati di "
    "orientamento non costituiscono consulenza legale individuale."
)
PAGES = ("/{lang}/", "/{lang}/le-projet/", "/{lang}/contact/", "/{lang}/parcours/", "/{lang}/entreprises/")


def _notice(client, path: str):
    response = client.get(path)
    assert response.status_code == 200, path
    footer = BeautifulSoup(response.content.decode("utf-8"), "html.parser").select_one("footer.site-footer")
    notices = footer.select("p[data-notice='legal']")
    assert len(notices) == 1, (path, "said once")
    return footer, " ".join(notices[0].get_text(" ", strip=True).split())


@pytest.mark.parametrize("state", ("closed", "open"))
def test_the_italian_notice_is_the_owner_s_wording_on_every_public_page(request, client, seeded, state):
    if state == "open":
        request.getfixturevalue("phase3_open")
    for path in PAGES:
        _footer, text = _notice(client, path.format(lang="it"))
        assert text == OWNER_IT, path


@pytest.mark.parametrize("lang", LANGS)
def test_the_notice_is_said_in_the_page_s_language_and_claims_nothing(client, seeded, lang):
    footer, text = _notice(client, f"/{lang}/")
    with translation.override("fr"):
        _f, french = _notice(client, "/fr/")
    assert text and scan(text) == [], lang
    assert (text == french) is (lang == "fr"), (lang, "a translation, never the French left in place")
    notice = footer.select_one("p[data-notice='legal']")
    assert not notice.has_attr("lang") and not notice.select("a, strong, em"), "plain words in the page's language"
    # it adds to the legal pages: it is not one of their links and stands outside the legal navigation
    assert notice.find_parent("nav") is None

"""
Browser tests (Playwright, Chromium) of the homepage and institutional pages.

Checks that need a real layout engine: no horizontal overflow at 360/768/1440 in LTR and RTL,
content never hidden by the reveal motion, the Forum banner in the flow (never an overlay) and its
client-side-only dismissal, no request outside the site. Skipped when Chromium is not installed.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

VIEWPORTS = {"mobile": (360, 780), "tablet": (768, 1024), "desktop": (1440, 900)}
PATHS = ("/{lang}/", "/{lang}/le-projet/", "/{lang}/agami/", "/{lang}/reseau/", "/{lang}/contact/")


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


@pytest.fixture
def before_the_forum_live(monkeypatch):
    """
    The run-up to the Forum for the live server — banner up — WITHOUT freezegun: a frozen
    ``time.monotonic`` stalls Playwright's event loop. The banner gate and the edition's mode are
    read through ``core.clock.now()``, so patching it is enough (as ``phase3_live`` does in
    tests/i18n/test_rtl_browser.py). On the real clock the banner expired on 2 Oct 2026: the two
    banner tests below were skipped instead of run, and the layout sweeps stopped laying it out.
    """
    from core import clock, flags
    from tests.conftest import BEFORE_THE_FORUM

    monkeypatch.setattr(clock, "now", lambda: BEFORE_THE_FORUM)
    flags.invalidate()
    yield BEFORE_THE_FORUM
    flags.invalidate()


def _page(browser, width, height):
    context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
    return context, context.new_page()


@pytest.mark.parametrize("lang", ["fr", "ar"])
@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_no_overflow_and_no_hidden_content(browser, live_server, seeded, lang, viewport):
    width, height = VIEWPORTS[viewport]
    context, page = _page(browser, width, height)
    try:
        for path in PATHS:
            page.goto(live_server.url + path.format(lang=lang), wait_until="networkidle")
            scroll_w, client_w = page.evaluate(
                "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
            )
            assert scroll_w <= client_w, (lang, viewport, path, scroll_w, client_w)
            assert page.evaluate("document.documentElement.dir") == ("rtl" if lang == "ar" else "ltr")
            hidden = page.evaluate(
                "Array.from(document.querySelectorAll('.reveal'))"
                ".filter(e => getComputedStyle(e).opacity === '0').length"
            )
            assert hidden == 0, (lang, viewport, path)
            assert page.locator("h1").count() == 1
    finally:
        context.close()


def test_homepage_loads_nothing_outside_the_site(browser, live_server, seeded):
    context, page = _page(browser, 1440, 900)
    requests: list[str] = []
    page.on("request", lambda r: requests.append(r.url))
    try:
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        assert [u for u in requests if not u.startswith(live_server.url)] == []
        assert any("/static/css/dist/pages/css/pages.css" in u for u in requests)
        # The only photographs requested are the hero's own (design V5.4, W2-D): the door's photograph — the one
        # preloaded, high-priority image — and the four audience photographs of static/img/photos/hero/, decorative
        # (alt=""), never a <figure>, their provenance recorded. No other photograph: a curated plate without its
        # caption is still a defect (art direction A §6.2); a stock frame carries none (V5.24 §2).
        photos = [u for u in requests if "/static/img/photos/" in u]
        # RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (§10, §28, lane B «il
        # viaggio»): the orientation right under the hero is photographed — at load the page asks for the hero's own
        # photographs and ONE frame more, the orientation's first moment, a library frame whose provenance the
        # manifest records; the other moments' and the explorer's frames wait for their panel (display: none defers
        # a lazy image) — never a twelfth frame at load
        from pathlib import Path

        from django.conf import settings

        others = [u for u in photos if "/static/img/photos/hero/he-" not in u]
        assert photos and len(others) == 1 and "/static/img/photos/orientation-ecran-" in others[0], photos
        manifest = (Path(settings.BASE_DIR) / "static" / "img" / "photos" / "manifest.json").read_text("utf-8")
        assert '"orientation-ecran' in manifest, "the frame's provenance is recorded"
        # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026 §7, §13: «a contemporary composition»,
        # «people, technology»): the hero asks for the official logo once, for ONE photograph of its own — the
        # registry's frame home.hero, static/img/v5/accueil/, licensed, its provenance beside it — and for no door
        # photograph any more (the two accesses carry a glyph); no stone, no door behind it
        assert len([u for u in requests if "/static/brand/official/ile-logo." in u]) == 1, "the logo, once"
        assert not [u for u in requests if "/static/brand/v5/doorway-arch-" in u], "no door behind the hero"
        assert not [u for u in photos if "/static/img/photos/hero/he-" in u], "the accesses carry no photograph"
        hero_frames = [u for u in requests if "/static/img/v5/accueil/telephone-en-main-ville-" in u]
        assert len(hero_frames) == 1, ("the hero's photograph, one file", hero_frames)
        assert not [u for u in requests if "pierre-appareillee" in u], "no stone wall is fetched at load"
    finally:
        context.close()


def test_forum_banner_is_in_the_flow_and_dismissible_client_side_only(
    browser, live_server, seeded, before_the_forum_live
):
    context, page = _page(browser, 1280, 900)
    try:
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        banner = page.locator("[data-dismissible='forum-banner']")
        assert banner.count() == 1, "the banner is up in the run-up to the Forum"
        assert banner.is_visible()
        # In the flow, and ATTACHED to the hero: the institution speaks, and this is what it is
        # announcing now. The hero drops its closing space when a banner follows it. (The selector
        # was `.home-plate` until design V2 replaced the navy plate with the midnight chapter.)
        assert page.evaluate("getComputedStyle(document.querySelector('.home-banner')).position") == "relative"
        hero_bottom = page.evaluate("document.querySelector('[data-section=\"hero\"]').getBoundingClientRect().bottom")
        banner_top = page.evaluate("document.querySelector('.home-banner').getBoundingClientRect().top")
        assert abs(banner_top - hero_bottom) < 2
        cookies_before = {c["name"] for c in context.cookies()}
        dismiss = page.locator("[data-dismiss]")
        assert dismiss.is_visible()  # enabled by the script (hidden without JS)
        box = dismiss.bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44  # WCAG 2.5.8 target size
        dismiss.focus()
        page.keyboard.press("Enter")
        assert not banner.is_visible()
        assert page.evaluate("document.activeElement.id") == "main-content"
        # No cookie written, nothing sent: the choice lives in sessionStorage for this tab only.
        assert {c["name"] for c in context.cookies()} == cookies_before
        assert page.evaluate("sessionStorage.getItem('ile.dismissed.forum-banner')") == "1"
        page.reload(wait_until="networkidle")
        assert not page.locator("[data-dismissible='forum-banner']").is_visible()
    finally:
        context.close()


def test_forum_banner_stays_without_javascript(browser, live_server, seeded, before_the_forum_live):
    context = browser.new_context(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
    page = context.new_page()
    try:
        page.goto(live_server.url + "/fr/", wait_until="load")
        assert page.locator("[data-dismissible='forum-banner']").count() == 1, "the banner is up"
        assert page.locator("[data-banner='forum']").is_visible()
        assert not page.locator("[data-dismiss]").is_visible()
        # V5.22 (SECTION_SYSTEM_V2 §3.1 S1; V5.20 strict rule): the four doors are the plates of «il passaggio»
        assert page.locator(".passaggio__porta").count() == 4
        # Without JavaScript the hero is its rested picture, and its four origins are the page's visible entrances at
        # 1280: the doors under the hero are not drawn there (the hero's review fix, W2-D, 9 October 2026 —
        # hero.css), but they stay in the document, the page's structure.
        # RESTATED for the owner's mandate of 28 Nov 2026 (ILE-6.1): the brand hero needs no script — the logo and its
        # four audiences (the two doors, the two quieter links) are there at rest; the register is still not drawn
        audiences = page.locator("[data-section='hero'] a[data-aud]")
        assert audiences.count() == 4
        assert all(audiences.nth(i).is_visible() for i in range(4))
        assert page.locator(".hb__logo").is_visible()
        assert not page.locator(".home-entrances").is_visible()
    finally:
        context.close()


def test_the_four_entrances_are_a_quay_and_the_dark_chapters_are_deliberate(browser, live_server, seeded):
    """
    The four entrances are not four identical cards, and the dark grounds are not scattered.

    Both halves of this test outlive the art directions that first wrote them; only their shapes
    changed. The entrances were four columns side by side, each with its own line drawing — the
    banned pattern twice over, applied to the four most important links on the site. They became a
    stacked register, on 24 September 2026 a quay of four piers (DESIGN_SYSTEM_V2.md §8.5: a zig-zag
    with an index, a landform glyph, a tint and a mooring line each), and with design V5.4 the hero
    itself carries the four — photograph, word, sentence, call. What is under the hero since W2-D
    step 3 is the register again, one frame of four rows without index or glyph (the four are never
    ranked), and it is drawn only where the hero's tiles carry words alone. What is still forbidden
    is what was always forbidden — four boxes of the same width, in the same row, telling the reader
    nothing about which door is theirs. On a phone they stack, because a list is what survives 320px.

    The ground change was "exactly one navy band per page". The V2 principle is the same rule with
    a number that fits an immersive page: at most two midnight chapters on HOME and FORUM, at most
    one anywhere else, and they begin and end at a section boundary. Two on the home — today the
    pilot's statement and the reserved row the footer continues — is the ceiling, not an invitation.
    """
    context, page = _page(browser, 1440, 900)
    try:
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        # V5.22 (SECTION_SYSTEM_V2 §3.1 S1 «il passaggio»; V5.20 strict rule): the four doors are four plates,
        # each one link
        piers = page.evaluate(
            """() => Array.from(document.querySelectorAll('.passaggio__porta')).map(e => {
                 const r = e.getBoundingClientRect();
                 return {top: Math.round(r.top), width: Math.round(r.width), link: e.tagName === 'A'};
               })"""
        )
        assert len(piers) == 4
        assert all(p["link"] for p in piers), "every pier is a link: the whole panel is the target"
        # Since the hero's review fix (design V5.4, W2-D, 9 October 2026): on the desktop the hero's four origins carry
        # the word, the sentence and the call at rest, so the register under the hero — the same four, the same four
        # sentences, the same four links — is not drawn there (hero.css: UX-1, design M-6; RH-5 «the audiences once»,
        # RH-6 «each block raises a new question»). The piers stay in the DOM: the list is the page's structure, and
        # the phone below is where the register is the only copy of the sentences.
        hidden = page.evaluate("getComputedStyle(document.querySelector('.home-entrances')).display")
        assert hidden == "none", "under the hero at 1440 the register repeats the hero's four: not drawn"
        # RESTATED for the owner's mandate of 28 Nov 2026 (ILE-6.1; it replaces «the hero's four sentences are drawn
        # on the desktop»): the brand hero draws the four audiences — individuals and businesses as its two doors,
        # each with its sentence, institutions and universities as two quieter links — so the register stays undrawn
        audiences = page.evaluate(
            """() => Array.from(document.querySelectorAll("[data-section='hero'] a[data-aud]"))
                 .map(a => [a.dataset.aud, a.getBoundingClientRect().width])"""
        )
        assert [name for name, _width in audiences] == ["person", "company", "institution", "university"], audiences
        assert all(width >= 44 for _name, width in audiences), audiences
        glosses = page.evaluate(
            "Array.from(document.querySelectorAll('.hb-door__gloss')).map(e => e.getBoundingClientRect().width)"
        )
        assert len(glosses) == 2 and all(w > 100 for w in glosses), "the two doors' sentences are drawn on the desktop"

        # V5.22 (SECTION_SYSTEM_V2 §1 rule 5: «one night band per page below the header (the home excepted: hero niche,
        # pilot panorama, reserved row)»; V5.20 strict rule): the sections' night grounds, the same ceiling of two
        chapters = page.locator(".sez[data-ground='night']").count()
        assert chapters <= 2, f"at most two midnight bands on an immersive page, found {chapters}"
        # Since design V5.4 (W2-D) the hero is not a midnight chapter: a light wall with ONE night niche, the door's,
        # at its end (HERO_FINAL.md §2); the midnight bands of the page start under it.
        first = page.evaluate("document.querySelector(\".sez[data-ground='night']\")?.getAttribute('data-section')")
        assert first != "hero", "the hero is a light wall with a night niche, not a midnight band"
        # ILE-6.1: the brand hero is the page's own light ground — no night niche in it
        assert page.locator("[data-section='hero'][data-hero-brand]").count() == 1
        assert page.locator("[data-section='hero'] .he-niche").count() == 0
    finally:
        context.close()

    context, page = _page(browser, 390, 844)
    try:
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        # RESTATED under V5.20 for the owner's FINAL HOMEPAGE VISUAL QA of 11 Nov 2026 (agent B, point 5: at 390 the
        # old rail «Quatre accès à l'écosystème» repeated the hero's four doors in an older style between the new
        # introduction and the orientation): the register under the hero is drawn at NO width — the list stays in the
        # document (asserted above) — and the four doors stay reachable where the hero draws them: four links, each
        # named and described, each a whole target inside the page, and the page never scrolls sideways
        doors = page.evaluate(
            """() => { const cw = document.documentElement.clientWidth;
              return {register: getComputedStyle(document.querySelector('.home-entrances')).display,
                      page: document.documentElement.scrollWidth - cw,
                      links: [...document.querySelectorAll("[data-section='hero'] a[data-aud]")].map((a) => {
                        const r = a.getBoundingClientRect();
                        return {w: r.width, h: r.height, inside: r.left >= -0.5 && r.right <= cw + 0.5,
                                href: a.getAttribute('href'), named: a.textContent.trim().length > 0}; })}; }"""
        )
        assert doors["register"] == "none", "the register repeats the hero's four doors: not drawn on a phone either"
        assert len(doors["links"]) == 4, doors
        for door in doors["links"]:
            assert door["href"] and door["named"] and door["inside"], ("a door of the hero, whole in the page", door)
            assert door["w"] >= 44 and door["h"] >= 44, ("a door is a target a thumb reaches", door)
        assert doors["page"] <= 0, doors
        # ILE-6.1: the two doors' names, never under the reading size
        words = page.evaluate(
            "Array.from(document.querySelectorAll('.hb-door__label'))"
            ".map(e => parseFloat(getComputedStyle(e).fontSize))"
        )
        assert len(words) == 2 and all(size >= 16 for size in words), words
    finally:
        context.close()


# ---- Reviewer additions: 390 px (common phone width), both gate states, anti-fraud page included ----
@pytest.fixture
def phase3_live(seeded):
    """Open gate G3 for the live server without freezing time (Playwright needs a real clock)."""
    from core import flags
    from core.models import FeatureFlag

    FeatureFlag.objects.update_or_create(
        key="phase3_public", defaults={"enabled": True, "enabled_from": None, "enabled_until": None}
    )
    flags.invalidate()
    yield
    flags.invalidate()


def _assert_fits(page, label):
    scroll_w, client_w = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    assert scroll_w <= client_w, (label, scroll_w, client_w)
    # No element of the main landmark may stick out of the viewport either (clipped overflow is still a defect).
    offenders = page.evaluate(
        """() => { const w = document.documentElement.clientWidth;
        // An element inside a box that CLIPS is not sticking out of the viewport: it is contained,
        // and the reader sees exactly the part the design meant them to see. The hero's territory
        // drawing is drawn with preserveAspectRatio="slice" precisely so it always covers, which
        // means its geometry always extends past the frame — inside `.hero { overflow: clip }`.
        // Without this exception the rule would forbid every full-bleed drawing on the site.
        const clipped = (el) => {
          for (let p = el.parentElement; p; p = p.parentElement) {
            const o = getComputedStyle(p).overflowX;
            if (o === 'hidden' || o === 'clip' || o === 'auto' || o === 'scroll') return true;
          }
          return false;
        };
        return Array.from(document.querySelectorAll('main *')).filter(e => {
          const r = e.getBoundingClientRect();
          return r.width > 0 && (r.left < -1 || r.right > w + 1)
                 && !e.closest('.visually-hidden') && !clipped(e);
        }).slice(0, 5).map(e => e.tagName + '.' + e.className); }"""
    )
    assert offenders == [], (label, offenders)
    assert page.locator("h1").count() == 1, label


@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_phone_390_gate_closed(browser, live_server, seeded, lang):
    context, page = _page(browser, 390, 844)
    try:
        for path in PATHS:
            page.goto(live_server.url + path.format(lang=lang), wait_until="networkidle")
            _assert_fits(page, (lang, path))
    finally:
        context.close()


@pytest.mark.parametrize("lang", ["fr", "ar"])
@pytest.mark.parametrize("viewport", [*VIEWPORTS, "phone-390"])
def test_the_homepage_with_the_forum_banner_fits_every_width(
    browser, live_server, seeded, before_the_forum_live, lang, viewport
):
    """
    The homepage of the run-up to the Forum, banner up, at every width the layout sweeps use, LTR and RTL.

    Those sweeps (``test_no_overflow_and_no_hidden_content``, ``test_phone_390_gate_closed``,
    tests/frontend/test_browser.py) read the real clock: from 2 October 2026 they lay out a homepage
    without the banner, and still pass. The banner can be scheduled again from the back office, so its
    layout is checked here at a named moment, and its presence is asserted rather than assumed.
    """
    width, height = VIEWPORTS.get(viewport, (390, 844))
    context, page = _page(browser, width, height)
    try:
        page.goto(live_server.url + f"/{lang}/", wait_until="networkidle")
        banner = page.locator("[data-banner='forum']")
        assert banner.count() == 1, "the page under test carries the banner"
        assert banner.is_visible()
        assert page.evaluate("document.documentElement.dir") == ("rtl" if lang == "ar" else "ltr")
        hidden = page.evaluate(
            "Array.from(document.querySelectorAll('.reveal')).filter(e => getComputedStyle(e).opacity === '0').length"
        )
        assert hidden == 0, (lang, viewport)
        _assert_fits(page, (lang, viewport))
    finally:
        context.close()


_BRAND_GEOMETRY = """() => {
  const q = (s) => document.querySelector(s), all = (s) => Array.from(document.querySelectorAll(s));
  const R = (el) => {
    const b = el.getBoundingClientRect();
    return {x: b.left, y: b.top, w: b.width, h: b.height, r: b.right, b: b.bottom};
  };
  const vw = document.documentElement.clientWidth, hero = q('[data-hero-brand]');
  const rtl = getComputedStyle(hero).direction === 'rtl';
  // an element's distance from the window's reading-start edge, and from its reading-end edge: what «stands on one
  // column» compares, in both directions
  const start = (el) => (el ? (rtl ? vw - R(el).r : R(el).x) : null);
  const end = (el) => (el ? (rtl ? R(el).x : vw - R(el).r) : null);
  // a sentence: its box, and whether it is in the document for everyone (never display: none, never aria-hidden)
  const said = (el) => {
    const cs = getComputedStyle(el), r = R(el);
    return {display: cs.display, w: r.w, h: r.h, text: el.textContent.trim().length, size: parseFloat(cs.fontSize),
            hidden: el.closest('[aria-hidden="true"]') !== null};
  };
  const doors = all('.hb-door__link'), body = q('.hb .he__body') || q('.hb__body');
  const photo = q('.hb__photo img');
  return {
    vw, vh: innerHeight, rtl, variant: hero.dataset.heroVariant, over: document.documentElement.scrollWidth - vw,
    header: R(q('.site-header')).b, hero: R(hero), scene: R(q('.hb__scene')), plaque: R(q('.hb__mark')),
    photo: {...R(photo), alt: photo.getAttribute('alt') || '', inside: R(q('.hb__layer--photo'))},
    finder: q('.hb-finder')
      ? {...R(q('.hb-finder')), rows: all('[data-finder-row]').map((a) => a.getAttribute('href'))}
      : null,
    ornaments: all('.hb__stage, .hb__wall, .hb__stone, .hb__niche').length,
    h1: all('h1').map((h) => ({h: R(h).h, hidden: h.closest('[aria-hidden="true"]') !== null})),
    logo: R(q('.hb__logo')), natural: q('.hb__logo').naturalWidth, title: R(q('.hb__title')),
    words: all('.hb__title .hb__w').map((w) => w.textContent.trim()),
    face: getComputedStyle(q('.hb__title')).fontFamily.split(',')[0].replace(/"/g, '').trim(),
    edges: {
      letterhead: start(q('.site-header .brand')), title: start(q('.hb__title')), route: start(q('.hb__route')),
      door: start(doors[0]), body: start(body), chapter: start(q('.sez:not(.home-entrances) .testa__title')),
      sceneEnd: end(q('.hb__scene')), columnEnd: end(body),
    },
    doors: doors.map(R), glosses: all('.hb-door__gloss').map(said), lead: q('.hb__lead') && said(q('.hb__lead')),
    nodes: all('.hb .he-station__node').map(R), labels: all('.hb .he-station__label').map(R), body: R(body),
    audiences: all("[data-section='hero'] a[data-aud]").map((a) => ({...R(a), aud: a.dataset.aud})),
    partners: all('.hb-partner').map((li) => {
      const g = li.querySelector('.hb-partner__gloss');
      return {top: R(li.querySelector('a')).y, gloss: g ? said(g) : null};
    }),
  };
}"""


def _brand_still(browser, live_server, width, height, lang="fr"):
    """The hero's measures on the settled still (reduced motion: no movement to wait for)."""
    context = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion="reduce"
    )
    page = context.new_page()
    try:
        page.goto(live_server.url + f"/{lang}/", wait_until="networkidle")
        page.wait_for_selector(".hb__logo")
        return page.evaluate(_BRAND_GEOMETRY)
    finally:
        context.close()


def test_the_hero_holds_its_geometry(browser, live_server, phase3_live):
    """
    The hero's geometry, on the settled still (reduced motion: no movement to wait for), Phase 3 (the route drawn).

    RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026, §3, §4, §7: «remove the look of a plaque set in
    stone», no arch, no stone, no gold fillet; «a contemporary composition» — photography, an integrated product
    interface, contents on several levels). It replaces the night stage's geometry (the wall, the niche, the plaque on
    the wall, the doors across the threshold). What that test protected is held for the new composition:
    - ONE reading edge: the gateway line, the route, the first access and the description start where the chapter
      under the hero starts, and the letterhead keeps its own shell (V5.29);
    - the page has one h1, the locked name, kept without a box: the logo's tile draws the name at every width;
    - the gateway line is the page's own sentence, each word in its mask, in the display face (RESTATED for ILE-7.7,
      the owner's directive of 30 Nov 2026, §3: «Non voglio che il titolo principale "Your Legal Gateway to Italy"
      rimanga in inglese». Was: five English words on every page, the Latin sans on the Arabic home);
    - the official logo is never drawn wider than its own pixels and stands on its tile with air around it; from
      64 rem the tile stands on the scene's corner and the scene ends on the column's end edge; below 64 rem the tile
      opens the hero, whole, over the gateway line, the logo at 200 px or more (the mandate of 28 Nov 2026 §10);
    - the scene holds ONE photograph (it says what it shows) and the explorer, whose every row is a link;
    - none of the removed ornaments is in the document (no stage, wall, stone picture or niche);
    - the route is six stations in their prescribed order, each label beside its node: three columns from 40 rem,
      one column below — in both directions; the origin stands on the reading edge;
    - the two accesses are one height side by side from 40 rem, one over the other below it; the description closes
      the hero; the two quieter entries carry their prescribed sentences, their names on one line from 40 rem.
    """
    cells = (
        (1440, 900, "fr"),
        (1440, 900, "ar"),
        (1920, 1080, "fr"),
        (1279, 900, "fr"),
        (1024, 768, "fr"),
        (768, 1024, "fr"),
        (390, 844, "fr"),
        (390, 844, "ar"),
    )
    for width, height, lang in cells:
        g, cell = _brand_still(browser, live_server, width, height, lang), (width, height, lang)
        edges, wide, columns = g["edges"], width >= 1024, 3 if width >= 640 else 1
        assert g["variant"] == "phase3" and g["over"] <= 0, cell
        assert g["ornaments"] == 0, (cell, "no stage, wall, stone picture or niche")
        assert len(g["h1"]) == 1 and g["h1"][0]["h"] == 0 and not g["h1"][0]["hidden"], (cell, g["h1"])
        # RESTATED for ILE-7.7 (§3 of the directive of 30 Nov 2026). Was: ["Your", "Legal", "Gateway", "to", "Italy"]
        # in every language. Now: the line in the page's language, word for word as the catalogue says it
        line = {
            "fr": ["Votre", "porte", "d’entrée", "légale", "vers", "l’Italie."],
            "ar": ["بوابتك", "القانونية", "إلى", "إيطاليا."],
        }[lang]
        assert g["words"] == line, (cell, g["words"])
        for part in ("title", "route", "door", "body"):
            assert abs(edges[part] - edges["chapter"]) <= 1.5, (cell, part, "one reading edge", edges)
        assert g["logo"]["w"] <= g["natural"] + 0.5 and g["natural"] == 454, (cell, g["logo"])
        assert abs(g["logo"]["w"] / g["logo"]["h"] - 454 / 236) < 0.02, (cell, "the logo in its own ratio", g["logo"])

        nodes, labels = g["nodes"], g["labels"]
        assert len(nodes) == 6 and len(labels) == 6, cell
        # a node's centre, as a distance from the reading-start edge
        centre = [(g["vw"] - (n["x"] + n["w"] / 2)) if g["rtl"] else (n["x"] + n["w"] / 2) for n in nodes]
        rows = sorted({round(n["y"] + n["h"] / 2) for n in nodes})
        order = sorted(range(6), key=lambda i: (round(nodes[i]["y"] + nodes[i]["h"] / 2), centre[i]))
        assert order == list(range(6)), (cell, "in their prescribed order, in reading order", centre)
        assert len(rows) <= 6 // columns + 2, (
            cell,
            f"{columns} column(s); a long label may take a row of its own",
            rows,
        )
        origin = centre[0] - nodes[0]["w"] / 2
        assert abs(origin - edges["title"]) <= 1.5, (cell, "the origin on the reading edge", origin, edges)
        for node, label in zip(nodes, labels, strict=True):
            gap = (node["x"] - label["r"]) if g["rtl"] else (label["x"] - node["r"])
            assert 6 <= gap <= 14, (cell, "a label beside its node", gap)

        first, second = g["doors"]
        assert first["h"] >= 44 and second["h"] >= 44, cell
        if columns == 3:
            assert abs(first["y"] - second["y"]) <= 1 and abs(first["h"] - second["h"]) <= 1, (cell, "one height")
        else:
            assert second["y"] >= first["b"], (cell, "one over the other on a phone")
        assert g["body"]["y"] >= max(first["b"], second["b"]), (cell, "the description closes the hero")

        # the scene: one photograph that says what it shows, the explorer whose every row leads somewhere
        scene, plaque, logo, photo, finder = g["scene"], g["plaque"], g["logo"], g["photo"], g["finder"]
        assert photo["alt"].strip(), (cell, "the photograph says what it shows")
        assert photo["w"] >= 200 and scene["y"] - 1 <= photo["inside"]["y"], (
            cell,
            "the photograph in the scene",
            photo,
        )
        assert finder and len(finder["rows"]) >= 2 and all(href and href.startswith("/") for href in finder["rows"]), (
            cell,
            "the explorer: real destinations only",
            finder,
        )
        assert finder["b"] <= scene["b"] + 0.5 and finder["y"] >= scene["y"], (
            cell,
            "the explorer in the scene",
            finder,
        )
        assert logo["x"] - plaque["x"] >= 6 and plaque["r"] - logo["r"] >= 6, (cell, "the logo on its tile", plaque)
        if wide:
            assert abs(edges["sceneEnd"] - edges["columnEnd"]) <= 1.5, (
                cell,
                "the scene ends on the column's end",
                edges,
            )
            assert scene["y"] - 1 <= plaque["y"] and plaque["b"] <= scene["b"], (cell, "the tile on the scene", plaque)
            assert scene["y"] < first["b"], (cell, "the scene beside the words", scene, first)
            assert logo["w"] >= 220, (cell, "the logo clear on the desktop", logo)
        else:
            assert plaque["b"] <= g["title"]["y"] and plaque["y"] >= g["header"] - 1, (cell, "the tile over the line")
            assert logo["w"] >= 200, (cell, "the logo clear on a phone and a tablet", logo)
            assert scene["y"] >= max(first["b"], second["b"]), (cell, "the scene under the words", scene)

        # the gateway line is set in the display face — on the Arabic home the Latin sans the page has already loaded
        # (an Arabic page never fetches the display file: tests/i18n/test_rtl_browser.py holds its ceiling)
        # RESTATED for ILE-7.7 (§3 of the directive of 30 Nov 2026: the line is said in Arabic on the Arabic home).
        # Was: "Host Grotesk" there, the Latin sans of an English line. Now: the Arabic display face, Readex Pro
        assert g["face"] == ("Readex Pro" if lang == "ar" else "Plus Jakarta Sans"), (cell, g["face"])
        partners = g["partners"]
        assert len(partners) == 2 and all(p["gloss"] and p["gloss"]["h"] > 10 for p in partners), (cell, partners)
        if width >= 640:
            assert abs(partners[0]["top"] - partners[1]["top"]) <= 1, (cell, "the two names on one line", partners)

    g = _brand_still(browser, live_server, 1440, 900)
    # V5.29 §2: the letterhead on the shell's 40 px gutter, out of the column the hero and the chapter share
    edges = g["edges"]
    assert abs(edges["letterhead"] - 40) <= 1.5 and edges["letterhead"] < edges["body"] - 40, edges


@pytest.mark.parametrize("gate", ["closed", "open"])
def test_the_hero_on_a_phone_keeps_its_logo_and_its_two_doors_in_the_first_screen(
    request, browser, live_server, seeded, gate
):
    """
    Gate G3 closed — what the site shows today: no station may be drawn (the senior review's M3) — and gate G3 open.

    RESTATED for the owner's mandate and directive of 28 Nov 2026 (ILE-6.1 §10: «the hero must show the original logo
    clearly, on a smartphone too»; it replaces the door hero's interim invariant, «4 / 4 tiles in the first screen, the
    door on the spine's axis, a floor line from pad to pad»). In BOTH states of the gate the brand hero on a phone
    keeps the official logo — whole, under the header, in its own ratio and never wider than its own pixels —, the
    gateway line and BOTH doors in the first screen, from 320 x 568 up; with the gate open the route follows the
    doors. Each door's sentence (and, gate closed, the lead) is always in the document and never hidden from assistive
    technology: drawn at rest on a tall phone, not drawn on a short one (the description says it one swipe lower).
    The four audiences are four targets a thumb reaches, whole in the page, and nothing scrolls sideways. On the
    desktop the lead is read at a reading size and the logo is clear on its tile.

    RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: no night stage, no plaque set in stone): the
    logo stands on a white tile that OPENS the hero on a phone; «the doors inside the night stage» is gone with the
    stage, «the logo at its own size on the desktop» with the plaque — the logo is still never wider than its pixels.
    """
    if gate == "open":
        request.getfixturevalue("phase3_live")
    cells = (
        (320, 568, "fr"),
        # ILE-7.7: the line is said in the page's language — the Italian one is the longest on the smallest phone
        (320, 568, "it"),
        (360, 640, "fr"),
        (390, 664, "fr"),
        (360, 800, "fr"),
        (390, 844, "fr"),
        (390, 844, "it"),
        (390, 844, "ar"),
    )
    for width, height, lang in cells:
        g, cell = _brand_still(browser, live_server, width, height, lang), (gate, width, height, lang)
        assert g["variant"] == ("phase3" if gate == "open" else "interim"), cell
        assert len(g["nodes"]) == (6 if gate == "open" else 0), (cell, "no station while the gate is closed")
        logo = g["logo"]
        assert logo["y"] >= g["header"] - 1 and logo["b"] <= g["title"]["y"], (cell, "the logo, whole, over the line")
        assert 200 <= logo["w"] <= g["natural"] == 454, (cell, "clear on a phone, never wider than its pixels", logo)
        assert abs(logo["w"] / logo["h"] - 454 / 236) < 0.02, (cell, "in its own ratio", logo)
        lowest = max(door["b"] for door in g["doors"])
        assert len(g["doors"]) == 2 and lowest <= g["vh"], (cell, "2 / 2 doors in the first screen", lowest)
        assert g["ornaments"] == 0, (cell, "no stage, wall, stone picture or niche")
        assert g["scene"]["y"] >= lowest, (cell, "on a phone the scene follows the two accesses", g["scene"])
        if gate == "open":
            assert min(node["y"] for node in g["nodes"]) >= lowest, (cell, "on a phone the route follows the doors")
        assert len(g["glosses"]) == 2 and (gate == "open" or g["lead"]), cell
        short = height <= 736
        for sentence in [*g["glosses"], *([g["lead"]] if g["lead"] else [])]:
            assert sentence["display"] != "none" and not sentence["hidden"] and sentence["text"] > 20, (cell, sentence)
            if short:
                assert sentence["w"] <= 1.5 and sentence["h"] <= 1.5, (cell, "not drawn on a short phone", sentence)
            else:
                assert sentence["w"] > 100 and sentence["h"] > 10, (cell, "drawn at rest", sentence)
        assert [a["aud"] for a in g["audiences"]] == ["person", "company", "institution", "university"], cell
        for a in g["audiences"]:
            assert a["w"] >= 44 and a["h"] >= 44, (cell, "a target a thumb reaches", a)
            assert a["x"] >= -0.5 and a["r"] <= g["vw"] + 0.5, (cell, "whole in the page", a)
        assert g["over"] <= 0, cell

    g = _brand_still(browser, live_server, 1440, 900)
    assert 220 <= g["logo"]["w"] <= g["natural"] == 454, (
        "on the desktop the logo clear, never wider than its pixels",
        g["logo"],
    )
    if gate == "closed":
        assert g["lead"]["display"] != "none" and g["lead"]["size"] >= 17, g["lead"]


_GESTURE_LOG = """() => {
  window.__log = [];
  const hero = document.querySelector('[data-hero-brand]'), door = document.querySelector('.hb-door__link');
  const watch = (el, name) => new MutationObserver(() => window.__log.push(name + ':' + el.className))
    .observe(el, { attributes: true, attributeFilter: ['class'] });
  watch(hero, 'hero');
  watch(door, 'door');
}"""
_TIMED_ANIMATIONS = """() => document.getAnimations().filter((a) => {
  const timed = !a.timeline || a.timeline instanceof DocumentTimeline;
  const forever = a.effect && a.effect.getComputedTiming().iterations === Infinity;
  return forever || timed;
}).map((a) => [a.animationName || a.constructor.name, a.playState])"""
_PAST_THE_HERO = "window.scrollTo(0, document.querySelector('[data-hero-brand]').offsetHeight + 600)"


def _timed_animations_left(page):
    """The time-based animations still applied once the entrances have had the time to end (read by a function, never
    by a polled expression: the page's CSP has no 'unsafe-eval')."""
    left = page.evaluate(_TIMED_ANIMATIONS)
    for _ in range(20):
        if not left:
            break
        page.wait_for_timeout(300)
        left = page.evaluate(_TIMED_ANIMATIONS)
    return left


def test_a_finger_on_the_tiles_scrolls_without_a_press_and_taps_with_one(browser, live_server, phase3_live):
    """
    A finger on the hero's doors (touch synthesised through the DevTools protocol; the senior review's M2 and M4).

    RESTATED for the owner's directive of 28 Nov 2026 (ILE-6.1; it replaces the door hero's four tiles, whose press and
    travelling light a script armed 100 ms after the finger landed). The brand hero has no script: its doors are plain
    links. The invariant is the same, and stronger: a scroll that starts on a door moves the page, opens nothing and
    writes no state on the hero; a tap opens the door's page. And the V5.20 rule the old test also held stays: once
    the entrance has played no time-based animation is left applied (a finite fill is `backwards`) and nothing loops —
    when the page has loaded, after a gesture, and when the hero leaves the view and comes back, under a finger and
    under a mouse.
    """
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True
    )
    try:
        page = context.new_page()
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        page.wait_for_selector(".hb-door__link")
        assert page.evaluate("matchMedia('(hover: none)').matches")
        assert _timed_animations_left(page) == [], "the entrance has played and left nothing applied"
        cdp = context.new_cdp_session(page)
        page.evaluate(_GESTURE_LOG)
        door = page.locator(".hb-door__link").first
        box, home = door.bounding_box(), page.url
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

        # 1 · a scroll that starts on the first door (a stalled machine can lose a synthesised gesture: made again)
        scrolled = 0
        for _attempt in range(3):
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(500)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
            for step in range(1, 13):
                point = {"x": x, "y": y - 18 * step, "id": 1}
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [point]})
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            page.wait_for_timeout(1000)
            scrolled = page.evaluate("scrollY")
            if scrolled > 100:
                break
        assert scrolled > 100, "the gesture scrolled the page"
        assert page.url == home, "a scroll that starts on a door opens nothing"
        assert page.evaluate("window.__log") == [], "and writes no state on the hero"

        # 2 · the hero leaves the view and comes back: nothing runs — there is no script to run it
        page.evaluate(_PAST_THE_HERO)
        page.wait_for_timeout(500)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        assert page.evaluate("window.__log") == []
        assert _timed_animations_left(page) == [], "nothing stays applied, nothing loops"

        # 3 · a tap opens the door's page — on a fresh page: a tap that follows a synthesised fling is the platform's
        # «stop the fling», not a click (measured: pointerdown, touchstart, pointerup, touchend and no click)
        fresh = context.new_page()
        fresh.goto(live_server.url + "/fr/", wait_until="networkidle")
        door = fresh.locator(".hb-door__link").first
        href = door.get_attribute("href")
        door.tap()
        fresh.wait_for_url(live_server.url + href, timeout=15000)
    finally:
        context.close()

    # under a mouse: the same stillness when the hero comes back
    context, page = _page(browser, 1440, 900)
    try:
        page.goto(live_server.url + "/fr/", wait_until="networkidle")
        assert _timed_animations_left(page) == []
        page.evaluate(_PAST_THE_HERO)
        page.wait_for_timeout(500)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        assert _timed_animations_left(page) == []
    finally:
        context.close()


_HERO_PICTURES_LOADED = """() => {
  const pictures = [document.querySelector('.hb__logo'), document.querySelector('.hb__photo img')];
  return pictures.every((i) => i && i.complete && i.naturalWidth > 0);
}"""
_HERO_PICTURES = """() => {
  const logo = document.querySelector('.hb__logo'), photo = document.querySelector('.hb__photo img');
  return {
    logo: {natural: logo.naturalWidth, drawn: logo.getBoundingClientRect().width,
           file: logo.currentSrc.split('/').pop()},
    doors: document.querySelectorAll('.hb-door__photo, .hb-door img').length,
    photo: {
      file: Number((photo.currentSrc.match(/-4x5-([0-9]+)[.]/) || [])[1]), told: photo.naturalWidth,
      drawn: photo.getBoundingClientRect().width, priority: photo.getAttribute('fetchpriority'),
      loading: photo.getAttribute('loading'),
    },
  };
}"""


def test_the_hero_photograph_is_told_its_width(browser, live_server, phase3_live):
    """
    The hero's photograph is told the width it is drawn at, and the mark is never stretched.

    RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026 §7, §13; it replaces «a door's photograph is
    told its width»: the two accesses carry a glyph, no photograph). The hero's pictures are now the official logo and
    ONE photograph (the registry's frame home.hero), and the same care holds them:
    - the logo is a raster of 454 px and is never drawn wider than that, in any window: at density 1 no pixel of the
      mark is stretched (above it the browser must scale it — a vector or a larger master is owed by the owner);
    - the photograph says in `sizes` the width it is drawn at (apps/pages/imagery.py, with hero-brand.css: 86 % of the
      scene): never less — the browser would take a file too small and stretch it — and not far more; at density 1 the
      file is at least as wide as the frame it covers; it is the page's one high-priority image, never lazy;
    - an access draws no picture.

    `naturalWidth` of an image chosen by a `w` descriptor is the width `sizes` resolved to (the file's width over its
    density, floored).
    """
    cells = [
        (1440, 900, 1),
        (1920, 1200, 1),
        (1100, 800, 1),
        (1024, 768, 1),
        (768, 1024, 2),
        (390, 844, 3),
        (360, 640, 2),
    ]
    for width, height, density in cells:
        context = browser.new_context(
            viewport={"width": width, "height": height}, device_scale_factor=density, reduced_motion="reduce"
        )
        page = context.new_page()
        try:
            page.goto(live_server.url + "/fr/", wait_until="networkidle")
            page.wait_for_function(_HERO_PICTURES_LOADED)
            pictures = page.evaluate(_HERO_PICTURES)
        finally:
            context.close()
        cell = (width, height, density, pictures)
        logo, photo = pictures["logo"], pictures["photo"]
        assert logo["natural"] == 454 and logo["drawn"] <= 454.5 and logo["file"] == "ile-logo.webp", cell
        assert pictures["doors"] == 0, ("an access draws no picture", cell)
        assert photo["priority"] == "high" and photo["loading"] != "lazy", ("the page's one high-priority image", cell)
        assert photo["told"] + 1.5 >= photo["drawn"], ("the photograph is drawn wider than its sizes say", cell)
        assert photo["told"] <= photo["drawn"] * 1.05 + 1.5, ("its sizes say far more than it is drawn", cell)
        if density == 1:
            assert photo["file"] + 1 >= photo["drawn"], ("a file stretched at density 1", cell)


@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_phone_390_phase3_open_including_antifraud(browser, live_server, phase3_live, lang):
    context, page = _page(browser, 390, 844)
    try:
        for path in (*PATHS, "/{lang}/attention-aux-fraudes/"):
            response = page.goto(live_server.url + path.format(lang=lang), wait_until="networkidle")
            assert response.status == 200, (lang, path)
            _assert_fits(page, (lang, path))
        page.goto(live_server.url + f"/{lang}/", wait_until="networkidle")
        assert page.locator(".passaggio__porta").count() == 4  # V5.22 (V5.20 strict rule): the doors' plates
        assert page.locator("[data-section='antifraud']").is_visible()
        # The Morocco → Italy model is said once (W2-D step 3): the hero's path carries six stations — the origin's
        # shore, five steps of the prescribed sequence, the door — and the pilot chapter, which drew the eight
        # steps again as a route between two shores, is a statement with one link (the whole sequence stands on
        # the pilot's own page).
        assert page.locator("[data-section='hero'] .he-station").count() == 6
        assert page.locator("[data-section='pilot']").is_visible()
        assert page.locator("[data-section='pilot'] :is(ol, ul, svg.voyage__svg, .voyage)").count() == 0
        assert page.locator("[data-section='pilot'] a").count() == 1
    finally:
        context.close()


_SECTIONS = """() => {
  const main = document.querySelector('main');
  const px = (el, p) => parseFloat(getComputedStyle(el)[p]);
  const R = (el) => {
    const b = el.getBoundingClientRect();
    return {x: b.left, r: b.right, y: b.top + scrollY, w: b.width, h: b.height};
  };
  const shown = (el) => {
    const b = el.getBoundingClientRect();
    return b.width > 2 && b.height > 2 && getComputedStyle(el).visibility !== 'hidden';
  };
  const size = (selector) => {
    const el = main.querySelector(selector);
    return el && shown(el) ? px(el, 'fontSize') : null;
  };
  const rtl = getComputedStyle(document.documentElement).direction === 'rtl';
  const start = (el) => (rtl ? R(el).r : R(el).x);
  const sections = Array.from(main.querySelectorAll(':scope > .sez')).filter(shown);
  // RESTATED under V5.20 (FINAL HOMEPAGE REBUILD, lane B): the FAQ preview is the trust partial's sub-band, keyed by
  // its data-sub; the moments' and the explorer's own pictures, read apart: library frames only
  // RESTATED under V5.20 for the owner's FINAL HOMEPAGE ART-DIRECTION + TYPOGRAPHY PASS of 11 Nov 2026 (B4): a
  // pathway with no rights-safe frame (family reunification) draws a material field in the frame's box, no image —
  // the own frames are the <picture>s, and the fields are held apart (no image, hidden from assistive tech)
  const own = 'picture.viaggio__foto, picture.esplora__foto';
  // labels, links and buttons are not what a person reads: they are set at the interface sizes
  // RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (lane B): the rebuilt
  // sections' labels, tabs and ways — the moments' and pathways' tabs, the FAQ topics and ways, the actions — are
  // interface, not reading; every sentence a person reads (the clarity's statements, the answers, the fraud body and
  // its red flags) is still held to the phone's 16 px
  const notReading = '.testa__label, .orienta__didascalia, .home-pathways__more, .integrita__azione, ' +
    '.protezione__azione, .campata__azione, .pilota__azione, .home-news__more, .card__eyebrow, .linea__arrivo, ' +
    '.viaggio__tappa, .esplora__riga, .esplora__link, .domanda__tema, .domanda__via, .chiaro__azione, .allerta__azione';
  // V5.29 §4 (stream SYS, the owner's compact trust band — an approved decision; V5.20): «la protezione»'s body is
  // secondary copy at the small step in the legal ink; held apart at the system's floor (14 px), never under it.
  // FINAL MICRO-PASS §5 A1 E (V5.20 strict rule): the orientation's legal note joins it, at the small step.
  // RESTATED under V5.20 for the FINAL HOMEPAGE REBUILD (lane B «l'allerta»): the fraud body is reading copy now (the
  // band's lead, held to 16 px on a phone — stronger); the orientation's legal note stays the one compact copy
  const compact = '.orienta__avvertenza';
  return {
    rtl, vw: document.documentElement.clientWidth, vh: innerHeight, pageH: document.documentElement.scrollHeight,
    sections: sections.map((s) => {
      // RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (lane A): the pilot's
      // head is its eyebrow and title on the
      // grid (no .testa); the ecosystem's head stands BESIDE its bleeding frame, in the split's second column, so it
      // is not a head on the reading edge and is not read here
      const head = s.querySelector('.testa, .pilota__titolo');
      return {
        key: s.dataset.section || s.dataset.sub, pattern: s.dataset.sec || '', ground: s.dataset.ground || '',
        headStart: head ? start(head) : null,
      };
    }),
    // a title is never smaller than what it titles
    pairs: [
      ['.home-pathways .esplora__titolo', '.home-pathways .parcours__descrizione'],
      ['.home-entrances .passaggio__titolo', '.home-entrances .passaggio__testo'],
      ['.home-entrances .passaggio__titolo', '.home-entrances .passaggio__cta'],
      // RESTATED under V5.20 (FINAL HOMEPAGE REBUILD §20, lane B «le domande»): the V5.29 plate made the question the
      // quiet line; the preview makes the featured QUESTION its title — so it is held to the rule every title keeps
      ['.home-faq .domanda--prima .domanda__testo', '.home-faq .domanda--prima .domanda__risposta'],
      ['.home-faq .domande__titolo', '.home-faq .domanda--prima .domanda__testo'],
    ].map(([a, b]) => [a, size(a), size(b)]),
    quiet: [],
    // RESTATED under V5.20 (lane B): the moments' and the explorer's frames — every one a library photograph
    ownFrames: Array.from(main.querySelectorAll(own)).map((p) => p.querySelector('img').getAttribute('src')),
    fields: Array.from(main.querySelectorAll('.esplora__campo')).map((f) => [f.tagName, f.getAttribute('aria-hidden'),
      f.querySelectorAll('img, picture').length]),
    // what a person reads under the hero: the paragraphs and the doors' sentences
    // (RESTATED for ILE-6.1, the owner's directive of 28 Nov 2026: «under the hero» is told by the hero's own
    // section, [data-section=hero] — the brand hero in both states of gate G3 — not by the door hero's class)
    reading: Array.from(main.querySelectorAll('.sez p, .sez .passaggio__testo, .sez li'))
      .filter((e) => shown(e) && !e.closest('[data-section=hero]') && !e.closest('.visually-hidden')
        && !e.matches(notReading)
        && !e.closest(notReading) && !e.matches(compact))
      .map((e) => px(e, 'fontSize')),
    compact: Array.from(main.querySelectorAll(compact)).filter(shown).map((e) => px(e, 'fontSize')),
    // black and white rests in the hero only (DL54-12)
    grey: Array.from(main.querySelectorAll('*'))
      .filter((e) => !e.closest('[data-section=hero]') && /grayscale/.test(getComputedStyle(e).filter)).length,
    // the imagery registry's frames are the home's photographs under the hero; nothing else is
    // RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (§25, lane A): and the
    // promoter's own two marks
    // (pages.imagery.MARKS, drawn whole) in its band — nothing else
    picturesUnderTheHero: Array.from(main.querySelectorAll('img, picture, video'))
      .filter((e) => !e.closest('[data-section=hero]') && !e.closest('.foto[data-slot]') && !e.closest(own)
        && !e.closest('.agami-banda picture[data-mark^="agami."]')).length,
    frenchRuns: Array.from(main.querySelectorAll('.sez [lang="fr"]'))
      .filter((e) => shown(e) && e.matches('p, h2, h3'))
      .map((e) => getComputedStyle(e).direction),
  };
}"""


@pytest.mark.parametrize("lang", ["fr", "ar"])
def test_the_home_under_the_hero_is_one_system(browser, live_server, phase3_live, article_factory, lang):
    """
    The sections under the hero, on the real page, Phase 3, every section published — V5.22 (SECTION_SYSTEM_V2 §1, §3.1;
    V5.20 strict rule: the old expectation, «one object repeated: a band, a head at the reading edge, a body on the
    fifth column, titles one size», is the chapter device the owner's V5.22 rejected — §4 «stop the chapter visual
    language» —, an approved decision). The system now: each section composed from ONE pattern of the library, a
    signature its neighbour does not share (the integrity band's two halves are one band: §3.1 S5 + S6), two grounds of
    one kind never touching, every head on the reading edge. What W2-D held stays held: a title is never smaller than
    what it titles — except the trust plates' question, which V5.29's shared system made the quiet line (its own
    assertion: the question at exactly the ui step, never larger than its answer, at the act's weight at most; V5.20,
    an approved
    decision, cited to V5.29 §6 and the SYS review) —,
    nothing a person reads on a phone is under 16 px, black and white rests in the hero only and no
    photograph under it but the registry's frames, a French run on the Arabic page reads left to right, and the home is
    short — at most eight screens at 1440 × 900.
    """

    # the news section is on the home once an article is live (the review fix, m4): one is published for this page
    article_factory("Programme du Forum publié")

    def sections(width, height):
        context = browser.new_context(
            viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion="reduce"
        )
        page = context.new_page()
        try:
            page.goto(live_server.url + f"/{lang}/", wait_until="networkidle")
            fits = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            return page.evaluate(_SECTIONS), fits
        finally:
            context.close()

    g, fits = sections(1440, 900)
    assert fits[0] <= fits[1], fits
    keys = [s["key"] for s in g["sections"]]
    # RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (lane B): the orientation
    # is «il viaggio», the pathways «l'esploratore», the trust «la chiarezza» followed by its FAQ preview («le
    # domande», a sub-band), the warning «l'allerta» — each its own signature, so no two neighbours share one and no
    # pair is exempt any more (stronger: the trust and the warning were one band)
    # RESTATED under V5.20 for the owner's FINAL HOMEPAGE VISUAL QA of 11 Nov 2026 (points 1, 2 and 4): the narrative —
    # the ecosystem after the clarity, the FAQ preview a chapter of its own, the news, and the warning LAST; the
    # reserved row is not drawn (stronger: the whole order, its last section named)
    keys_all = ["orientation", "pathways", "pilot", "trust", "ecosystem", "faq", "news", "antifraud"]
    assert keys == keys_all and keys[-1] == "antifraud", keys
    assert g["rtl"] is (lang == "ar")
    patterns = [s["pattern"] for s in g["sections"]]
    # RESTATED under V5.20 for the owner's FINAL HOMEPAGE REBUILD directive of 10 Nov 2026 (lanes A and B merged): the
    # pilot is its own night band («pilota»: fields, head, stage) and the ecosystem a media split with the promoter's
    # band («cooperazione»); the orientation is «il viaggio», the pathways «l'esploratore», the clarity split, the
    # questions' band and the alert — no two neighbours alike
    expected = ["viaggio", "esploratore", "pilota", "chiarezza", "cooperazione", "domande", "", "allerta"]
    assert patterns == expected, patterns
    # the moments' frames are the photo library's (static/img/photos/manifest.json), the explorer's the imagery
    # registry's (static/img/v5/, apps/pages/imagery.py): every one with its provenance, none twice
    libraries = ("/static/img/photos/", "/static/img/v5/")
    assert g["ownFrames"] and all(src.startswith(libraries) for src in g["ownFrames"]), g["ownFrames"]
    assert len(set(g["ownFrames"])) == len(g["ownFrames"]), "never the same image twice"
    assert all(field == ["DIV", "true", 0] for field in g["fields"]), g["fields"]
    for before, after in zip(g["sections"], g["sections"][1:]):
        assert before["ground"] != after["ground"], ("two grounds of one kind touch", before, after)
        if before["pattern"] and after["pattern"]:
            assert before["pattern"] != after["pattern"], ("two neighbours share a signature", before, after)
    heads = {round(s["headStart"]) for s in g["sections"] if s["headStart"] is not None}
    assert len(heads) == 1, ("every head stands on the reading edge", heads)
    for selector, title, text in g["pairs"]:
        if title is not None and text is not None:
            assert title >= text, (selector, title, text)
    for selector, question, answer, ui, q_weight, a_weight in g["quiet"]:
        quiet = question == ui and question <= answer and q_weight <= 500
        assert quiet, (selector, question, answer, ui, q_weight, a_weight)
    assert g["grey"] == 0 and g["picturesUnderTheHero"] == 0
    assert g["pageH"] <= 8 * g["vh"], (g["pageH"], "a short home: at most eight screens at 1440 × 900")
    if lang == "ar":
        runs = g["frenchRuns"]
        # V5.27 / R7′ (V5.20, an approved decision): the compositional texts read Arabic and the substantive ones are
        # hidden off their page, so the home may hold no French run at all — any that remains reads left to right
        assert set(runs) <= {"ltr"}, "a French run on the Arabic page reads left to right"

    g, fits = sections(390, 844)
    assert fits[0] <= fits[1], fits
    # RESTATED under V5.20 for the owner's FINAL HOMEPAGE VISUAL QA of 11 Nov 2026 (agent B, point 5): the phone's
    # register of doors is no longer drawn (the hero's four doors are the page's: test_the_four_entrances_…) — the
    # sections open on the orientation, at every width
    assert [s["key"] for s in g["sections"]][0] == "orientation", "the sections open on the orientation"
    sizes = sorted(set(g["reading"]))
    assert sizes and sizes[0] >= 16, ("nothing a person reads on a phone is under 16 px", sizes)
    # FINAL MICRO-PASS §5 A1 E: the trust band's body and the orientation's legal note, both shown, at the floor —
    # RESTATED under V5.20 (FINAL HOMEPAGE REBUILD, lane B): the fraud body is reading copy (≥ 16 px, above), the
    # orientation's legal note the one compact copy, at the floor
    assert len(g["compact"]) == 1 and min(g["compact"]) >= 14, ("the compact copy at the floor", g["compact"])
    for selector, title, text in g["pairs"]:
        if title is not None and text is not None:
            assert title >= text, (selector, title, text)
    for selector, question, answer, ui, q_weight, a_weight in g["quiet"]:
        quiet = question == ui and question <= answer and q_weight <= 500
        assert quiet, (selector, question, answer, ui, q_weight, a_weight)
    assert g["grey"] == 0 and g["picturesUnderTheHero"] == 0


#: The opening's state on a home: the root's flag, the first word's clock and box, the tab's key.
OPENING_JS = """() => {
  const word = document.querySelector('.hb__w > span'), box = word.getBoundingClientRect();
  return {seen: document.documentElement.classList.contains('is-seen-hero'),
          clock: getComputedStyle(word).animationDuration,
          drawn: box.width > 0 && box.height > 0 && getComputedStyle(word).opacity === '1',
          key: window.sessionStorage.getItem('ile.hero.discovered')};
}"""


def test_the_opening_plays_once_per_tab(browser, live_server, seeded):
    """ILE-7.1. The published technical-storage information names «ile.hero.discovered» (sessionStorage, «1»): «so that
    the opening animation of the home page is shown once per tab». The first home of a tab plays the entrance and the
    key is written; the same tab's next home is drawn at rest — html.is-seen-hero is there before the first paint and
    the entrance's clock is zero, the words drawn; another tab plays it again (its own session storage). Under reduced
    motion nothing plays, so nothing is stored."""
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        page = context.new_page()
        page.goto(f"{live_server.url}/fr/", wait_until="load")
        # a FUNCTION, never an expression: an expression string is evaluated in the page, which the site's policy
        # (script-src 'self') refuses whenever the condition is not already true at the first look
        page.wait_for_function("() => window.sessionStorage.getItem('ile.hero.discovered') === '1'", timeout=10000)
        first = page.evaluate(OPENING_JS)
        assert not first["seen"] and first["clock"] != "0s", first
        # the flag is the head script's: it is set while the document is still being parsed (before any paint)
        page.add_init_script(
            "document.addEventListener('readystatechange', () => { if (document.readyState === 'interactive') "
            "window.__seenAtParse = document.documentElement.classList.contains('is-seen-hero'); });"
        )
        page.goto(f"{live_server.url}/fr/", wait_until="load")
        again = page.evaluate(OPENING_JS)
        assert again["seen"] and again["clock"] == "0s" and again["drawn"], again
        assert page.evaluate("window.__seenAtParse") is True
        other = context.new_page()
        other.goto(f"{live_server.url}/fr/", wait_until="load")
        fresh = other.evaluate(OPENING_JS)
        assert not fresh["seen"] and fresh["clock"] != "0s", fresh
    finally:
        context.close()
    quiet = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    try:
        page = quiet.new_page()
        page.goto(f"{live_server.url}/fr/", wait_until="networkidle")
        still = page.evaluate(OPENING_JS)
        assert still["key"] is None and not still["seen"] and still["drawn"], still
    finally:
        quiet.close()

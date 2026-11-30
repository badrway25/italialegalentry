"""
The REAL contrast of an interactive element in each of its states — a helper for browser tests (ILE-7.7; the owner's
directive of 30 Nov 2026, §2: «Non deve mai accadere che il colore del testo o dell'icona diventi simile a quello dello
sfondo. Verifica anche la leggibilità durante le transizioni … Verifica il contrasto effettivo con Playwright,
includendo hover, tastiera, touch e reduced motion»).

How it measures — nothing is saved, no picture is written:

  * the INK is the computed colour of the element that carries the label (its longest visible text, else its icon),
    multiplied by the opacity of its ancestors;
  * the GROUND is what is actually painted behind the label: the label is made transparent (CSSOM, which the page's CSP
    allows), its own rectangle is captured in memory and averaged — so gradients, overlays, pseudo-elements and
    inherited fills are all counted, whatever rule draws them;
  * a transition is not waited for: its animations are paused and set to a fraction of their duration, so «in the
    middle of the move» is exact and does not depend on the machine's speed;
  * every telephone link is hidden before anything is captured, and never measured;
  * ONE element at a time, on a page that stands still: a press is released away from the element (no click, no
    navigation), that gesture selects no text, what a hover or a tap opened has closed before the next element is
    measured (``calm``), and every scroll of the helper is instant — without these three, the first runs measured
    the browser's selection highlight, a door's open panel and a clip taken beside its place, not the page.

Kinds are de-duplicated by tag, classes, ground and state: at most one of a kind per page (``seen`` carries the kinds
already measured from one page to the next).
"""

from __future__ import annotations

import io

HIDE_NUMBERS = """() => { for (const el of document.querySelectorAll('a[href^="tel:"], a[href*="wa.me"], a[href*="whatsapp"], bdi.phone, .phone'))
  el.style.setProperty('visibility', 'hidden'); }"""

COLLECT = """(known) => {
  const sel = 'a[href], button, [role="button"], summary, input[type="submit"], label[class*="choice"], label[class*="casella"], [role="tab"]';
  const seen = new Set(known); const out = []; let i = document.querySelectorAll('[data-probe]').length;
  for (const el of document.querySelectorAll(sel)) {
    if (el.dataset.probe) continue;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (r.width < 6 || r.height < 6 || cs.visibility === 'hidden' || cs.display === 'none' || !el.getClientRects().length) continue;
    if (el.closest('[hidden], [inert], .visually-hidden, .skip-link, [popover]:not(:popover-open)')) continue;
    // what a closed disclosure holds has a box and is not painted (content-visibility): it is not on the page yet
    if ((el.checkVisibility && !el.checkVisibility()) || (el.closest('details:not([open])') && !el.closest('summary'))) continue;
    if (el.matches('a[href^="tel:"], a[href*="wa.me"], a[href*="whatsapp"]') || el.querySelector('bdi.phone, .phone')) continue;
    const text = (el.innerText || el.getAttribute('aria-label') || el.value || '').trim().replace(/\\s+/g, ' ');
    const sec = el.closest('[data-ground]');
    const ground = sec ? sec.dataset.ground : (el.closest('.site-header') ? 'header' : el.closest('.site-footer') ? 'footer' : '');
    const state = ['aria-pressed', 'aria-current', 'aria-selected', 'aria-expanded', 'disabled', 'aria-disabled']
      .map((a) => el.hasAttribute(a) ? a + '=' + (el.getAttribute(a) || 'true') : '').filter(Boolean).join(',');
    const host = el.closest('section, nav, header, footer, form, aside');
    const sig = el.tagName.toLowerCase() + '.' + [...el.classList].sort().join('.') + ' @' + ground + (state ? ' [' + state + ']' : '')
      + ' <' + (host ? host.tagName.toLowerCase() + '.' + (host.classList[0] || host.id || '') : '') + '>';
    if (seen.has(sig)) continue;
    seen.add(sig);
    el.dataset.probe = String(i);
    out.push({i, sig, text: text.slice(0, 40), disabled: el.matches(':disabled, [aria-disabled="true"], .is-disabled')});
    i += 1;
  }
  return out;
}"""

PREP = """(i) => {
  const el = document.querySelector('[data-probe="' + i + '"]'); if (!el) return null;
  el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  let best = null, len = 0;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n.textContent.trim(); const p = n.parentElement;
    if (!t || !p.getClientRects().length || p.closest('.visually-hidden')) continue;
    const cs = getComputedStyle(p); if (cs.visibility === 'hidden' || parseFloat(cs.fontSize) < 1) continue;
    if (t.length > len) { best = n; len = t.length; }
  }
  window.__ink = null; window.__hidden = [];
  const hide = (node, prop, value) => { node.style.setProperty(prop, value); window.__hidden.push([node, prop]); };
  if (best) {
    window.__ink = best.parentElement; window.__range = document.createRange(); window.__range.selectNodeContents(best);
    window.__kind = 'text';
    for (const node of [el, ...el.querySelectorAll('*')]) {
      if (node instanceof SVGElement) { if (node.tagName.toLowerCase() === 'svg') hide(node, 'visibility', 'hidden'); continue; }
      hide(node, '-webkit-text-fill-color', 'transparent'); hide(node, 'text-decoration-color', 'transparent'); hide(node, 'text-shadow', 'none');
    }
  } else {
    const svg = el.querySelector('svg'); if (!svg) return null;
    window.__ink = svg; window.__range = null; window.__kind = 'icon';
    hide(svg, 'visibility', 'hidden');
  }
  for (const a of el.getAnimations({subtree: true})) { try { a.finish(); } catch (e) {} }
  const r = el.getBoundingClientRect();
  return {x: r.x + r.width / 2, y: r.y + r.height / 2, kind: window.__kind};
}"""

READ = """() => {
  const ink = window.__ink; if (!ink) return null;
  const cs = getComputedStyle(ink);
  let opacity = 1; for (let p = ink; p && p.nodeType === 1; p = p.parentElement) opacity *= parseFloat(getComputedStyle(p).opacity);
  const r = window.__range ? window.__range.getBoundingClientRect() : ink.getBoundingClientRect();
  let color = cs.color;
  if (window.__kind === 'icon') { const s = cs.stroke; const f = cs.fill; color = (s && s !== 'none') ? s : ((f && f !== 'none') ? f : cs.color); }
  return {color, opacity, size: parseFloat(cs.fontSize), weight: parseInt(cs.fontWeight, 10) || 400,
          rect: {x: Math.max(0, r.x), y: Math.max(0, r.y), width: r.width, height: r.height}};
}"""

SEEK = """([i, f]) => {
  const el = document.querySelector('[data-probe="' + i + '"]'); if (!el) return 0;
  const anims = el.getAnimations({subtree: true});
  for (const a of anims) { try { a.pause(); const t = a.effect.getComputedTiming(); a.currentTime = (t.delay || 0) + f * (Number(t.duration) || 0); } catch (e) {} }
  return anims.length;
}"""

FINISH = """(i) => { const el = document.querySelector('[data-probe="' + i + '"]'); if (!el) return;
  for (const a of el.getAnimations({subtree: true})) { try { a.finish(); } catch (e) {} } }"""

RESTORE = """() => { for (const [node, prop] of (window.__hidden || [])) { node.style.removeProperty(prop); if (node.getAttribute('style') === '') node.removeAttribute('style'); }
  window.__hidden = []; const sel = getSelection(); if (sel && sel.rangeCount) sel.removeAllRanges(); }"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"

SETTLE = """() => { for (const a of document.getAnimations()) { try { if (a.effect && a.effect.getComputedTiming().iterations !== Infinity) a.finish(); } catch (e) {} } scrollTo({top: 0, behavior: 'instant'}); }"""

#: a link must not navigate while it is measured: a click is stopped; a press is released away from the element — and
#: that gesture, a drag for the browser, must neither SELECT the text it crosses (the selection's highlight is painted
#: behind every label on the way and would be measured as their ground) nor carry a link away
NO_NAVIGATION = (
    "addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a[href], [type=submit]'))"
    " e.preventDefault(); }, true);"
    "addEventListener('selectstart', (e) => e.preventDefault(), true);"
    "addEventListener('dragstart', (e) => e.preventDefault(), true);"
)

#: how many things stand open (a door's panel, a menu, a disclosure)
OPEN = """() => document.querySelectorAll('[aria-expanded="true"], :popover-open, dialog[open]').length"""

QUIET = """() => { for (const a of document.getAnimations()) { try { if (a.effect && a.effect.getComputedTiming().iterations !== Infinity) a.finish(); } catch (e) {} } }"""


def _luminance(rgb) -> float:
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b) -> float:
    """The WCAG contrast ratio of two sRGB colours."""
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _parse(color: str):
    inner = color[color.index("(") + 1 : color.rindex(")")].replace("/", ",")
    parts = [p.strip() for p in inner.replace(" ", ",").split(",") if p.strip()]
    if color.startswith("color("):
        parts = parts[1:]
        rgb = [float(p) * 255 for p in parts[:3]]
    else:
        rgb = [float(p) for p in parts[:3]]
    return rgb, (float(parts[3]) if len(parts) > 3 else 1.0)


def measure(page, size) -> dict | None:
    """The label's ink against what is painted behind it, now. None when the label is not painted at all."""
    from PIL import Image, ImageStat

    width, height = size
    info = page.evaluate(READ)
    if not info or info["opacity"] < 0.2:
        return None
    clip = info["rect"]
    clip["width"] = min(clip["width"], width - clip["x"])
    clip["height"] = min(clip["height"], height - clip["y"])
    if clip["width"] < 2 or clip["height"] < 2:
        return None
    try:
        png = page.screenshot(clip=clip)
    except Exception:  # the element left the screen between two frames
        return None
    ground = ImageStat.Stat(Image.open(io.BytesIO(png)).convert("RGB")).mean
    rgb, alpha = _parse(info["color"])
    alpha *= info["opacity"]
    ink = [alpha * c + (1 - alpha) * g for c, g in zip(rgb, ground, strict=True)]
    return {
        "ratio": round(ratio(ink, ground), 2),
        "large": info["size"] >= 24 or (info["size"] >= 18.66 and info["weight"] >= 700),
    }


def arrive(page, height: int) -> None:
    """What arrives as the page scrolls has arrived before anything is measured: a reveal is not a state."""
    total = page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, total, max(300, height // 2)):
        # at once: the pages scroll smoothly, and a capture taken while the page is still on its way is taken beside
        # its clip (the language menu's second row read 1.29:1 for that reason alone)
        page.evaluate("(y) => scrollTo({top: y, behavior: 'instant'})", y)
        page.wait_for_timeout(100)
    page.wait_for_timeout(700)
    page.evaluate(SETTLE)
    page.wait_for_function("() => scrollY === 0", timeout=5000)
    page.wait_for_timeout(150)


def states(page, item, size, *, touch: bool = False) -> dict:
    """Every state of one element: rest, hover at 25/50/75 % of its transitions and at their end, pressed — or, under a
    finger, the state a tap leaves behind."""
    width, _height = size
    out: dict = {}
    spot = page.evaluate(PREP, item["i"])
    if not spot:
        return out
    try:
        if not touch:
            page.mouse.move(width - 2, 2)
            page.evaluate(FRAME)
            spot = page.evaluate(PREP, item["i"])
        rest = measure(page, size)
        if rest:
            out["rest"] = rest
        if item["disabled"]:
            return out
        if touch:
            page.touchscreen.tap(spot["x"], spot["y"])
            # the state a tap LEAVES: what it set off has ENDED first (``settle``). A filter's chip that takes the
            # choice keeps its plain drawing while a COPY of its row, drawn as chosen, flies over it (filtro.js) and
            # takes its pressed drawing under the copy when it lands — read before the end of all that, the helper
            # compared the chip's ink of one moment with the copy painted over it (2.63 and 2.88:1 on the businesses'
            # chips, where each word was in fact legible on its own ground)
            settle(page)
            got = measure(page, size)
            if got:
                out["tapped"] = got
            return out
        page.mouse.move(spot["x"], spot["y"])
        page.evaluate(FRAME)
        for fraction in (0.25, 0.5, 0.75):
            if page.evaluate(SEEK, [item["i"], fraction]):
                got = measure(page, size)
                if got:
                    out[f"hover@{int(fraction * 100)}"] = got
        page.evaluate(FINISH, item["i"])
        page.evaluate(FRAME)
        got = measure(page, size)
        if got:
            out["hover"] = got
        page.mouse.down()
        page.evaluate(FRAME)
        page.evaluate(FINISH, item["i"])
        got = measure(page, size)
        if got:
            out["pressed"] = got
        page.mouse.move(width - 2, 2)
        page.mouse.up()
        page.evaluate(FRAME)
    finally:
        page.evaluate(RESTORE)
    return out


FOCUS = """(i) => { const el = document.querySelector('[data-probe="' + i + '"]'); if (!el) return null;
  el.focus({preventScroll: true});
  const drawn = (s) => (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 1.5) || (s.boxShadow && s.boxShadow !== 'none');
  let ring = drawn(getComputedStyle(el)) || drawn(getComputedStyle(el, '::after')) || drawn(getComputedStyle(el, '::before'));
  for (let p = el.parentElement, n = 0; p && n < 4 && !ring; p = p.parentElement, n += 1) ring = drawn(getComputedStyle(p));
  return {focused: document.activeElement === el, visible: el.matches(':focus-visible'), ring}; }"""


def focus_state(page, item, size) -> dict | None:
    """The element under the keyboard's focus: its label's contrast, and whether a ring is drawn (its own, a
    pseudo-element's, or its card's). A key is pressed first, so that the focus is the keyboard's."""
    if item["disabled"] or not page.evaluate(PREP, item["i"]):
        return None
    try:
        page.keyboard.press("Shift")
        seen = page.evaluate(FOCUS, item["i"])
        if not seen or not seen["focused"]:
            return None
        page.evaluate(FRAME)
        page.evaluate(FINISH, item["i"])
        got = measure(page, size)
        if got:
            got["ring"] = bool(seen["visible"] and seen["ring"])
        return got
    finally:
        page.evaluate(RESTORE)
        page.evaluate("() => document.activeElement && document.activeElement.blur()")


#: the document has stopped changing: no node added or removed and no attribute written for `quiet` ms — a move a
#: script drives writes its element's style on every frame, a copy that flies is removed when it lands — or 3 s passed
STILL = """(quiet) => new Promise((done) => { let timer = 0;
  const end = () => { observer.disconnect(); clearTimeout(cap); done(true); };
  const observer = new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(end, quiet); });
  const cap = setTimeout(() => { observer.disconnect(); clearTimeout(timer); done(false); }, 3000);
  observer.observe(document.documentElement, {subtree: true, childList: true, attributes: true});
  timer = setTimeout(end, quiet); })"""


#: every finite animation or transition still on its way is brought to its end; returns how many there were. Asking
#: the document for its animations makes the browser apply pending style changes first, so a transition that a script
#: has JUST caused (an attribute removed in the handler of another animation's end) is in the list
ENDS = """() => { let n = 0; for (const a of document.getAnimations()) { try {
  const t = a.effect && a.effect.getComputedTiming();
  if (t && t.iterations !== Infinity && a.playState !== 'finished' && a.playState !== 'idle') { a.finish(); n += 1; } } catch (e) {} }
  return n; }"""


def settle(page) -> None:
    """What a gesture set off has ended — in passes, because one ending starts the next thing: the document still for
    a moment (a move a script drives writes its element's style on every frame), then every finite animation or
    transition still on its way brought to its end (one the browser runs itself writes nothing in the document);
    again, until a pass finds nothing on its way. The filter's flight is three such steps: the copy flies (an
    animation), its landing gives the chip its pressed drawing (a 120 ms transition), the end of that removes the
    copy — a single pass read the chip in the middle of the second step whenever the machine was busy."""
    for _ in range(8):
        page.evaluate(STILL, 180)
        if not page.evaluate(ENDS):
            return


def calm(page, standing: int) -> int:
    """ONE element at a time: what the last element's hover or tap opened has closed before the next is measured — a
    door of the letterhead opens on the pointer's intent and closes a moment after the pointer left, and its panel
    would be painted over the next label. ``standing`` is how many things stood open before (a menu the test opened on
    purpose stays). What does not close by itself is closed with Escape; what stays open after that (a disclosure a
    tap opened) is the page's new state. Returns the number standing open now."""
    for attempt in range(2):
        try:
            page.wait_for_function("(n) => (" + OPEN + ")() <= n", arg=standing, timeout=1500)
            break
        except Exception:
            if attempt == 0:
                page.keyboard.press("Escape")
    page.evaluate(QUIET)
    return page.evaluate(OPEN)


def failures(page, where: str, size, seen: set, *, touch: bool = False) -> list[str]:
    """Measure every new kind of interactive element of the page now open; return the states that are not legible.

    The rule: in NO state — a transition's middle included — is a label closer than 3:1 to its ground (it would read
    as part of it); and a state the person causes (hover, pressed, tapped) never reads worse than WCAG AA (4.5:1 for
    text, 3:1 for large text and icons) unless the element's rest state already does — a disabled control excepted."""
    page.evaluate(HIDE_NUMBERS)
    arrive(page, size[1])
    bad = []
    items = page.evaluate(COLLECT, sorted(seen))
    standing = page.evaluate(OPEN)
    for item in items:
        seen.add(item["sig"])
        got = states(page, item, size, touch=touch)
        standing = calm(page, standing)
        rest = got.get("rest")
        for state, value in got.items():
            floor = 2.0 if item["disabled"] else 3.0
            aa = 3.0 if value["large"] else 4.5
            need = floor if state == "rest" or item["disabled"] else max(floor, min(aa, rest["ratio"] if rest else aa))
            if value["ratio"] < need:
                bad.append(f"{where} [{state}] {value['ratio']}:1 < {need} «{item['text']}» {item['sig']}")
    if not touch:
        # the keyboard, after every pointer gesture of the page (a press of the mouse would make the focus the mouse's)
        page.mouse.move(size[0] - 2, 2)
        for item in items:
            got = focus_state(page, item, size)
            if not got:
                continue
            if got["ratio"] < 3.0:
                bad.append(f"{where} [focus] {got['ratio']}:1 < 3.0 «{item['text']}» {item['sig']}")
            if not got["ring"]:
                bad.append(f"{where} [focus] no visible ring «{item['text']}» {item['sig']}")
    return bad

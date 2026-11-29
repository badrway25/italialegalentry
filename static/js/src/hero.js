/**
 * The home's hero — ILE-7.0 «LegalTech 2027» (the owner's corrective mandate of 29 Nov 2026, §7 and §8). It replaces the
 * V5.4 hero's score (the door, the key, the path of light), which left with its drawing: the hero is now a composition of
 * words and three levels (templates/pages/home/_hero_brand.html), and its ENTRANCE is CSS alone — at the first paint,
 * never held by this module (apps/pages/static/pages/css/hero-brand.css).
 *
 * What this module adds, once it has loaded, is the hand's answer — three small things, each through the motion gate
 * (static/js/src/motion.js: `reducedMotion()` is asked before anything moves; the engine is Motion, through
 * static/js/src/moto/engine.js):
 *
 *   DEPTH       the scene's three levels shift by a few pixels against the pointer, each by its own depth: the position
 *               is written as two custom properties on the scene, once a frame, and the sheet turns them into a
 *               `translate` on a spring token — no frame loop, nothing while the pointer rests, fine pointers only.
 *   THE PLATE   the explorer's highlight glides from row to row under the pointer and the keyboard's focus (a spring:
 *               Motion's `animate`), instead of blinking from one row to the next.
 *   THE WORDS   the project's statement, under the hero, lights up word by word as the page scrolls past it
 *               (Motion's `scroll`, the browser's own scroll timeline where it has one). The words are written as spans
 *               here, never in the markup: without this module the sentence is one plain paragraph at full ink.
 *
 * It also remembers, for the tab, that the opening has played (`rememberOpening`): the entrance is shown once per tab.
 *
 * Nothing here is needed to read or to use the page. Under reduced motion, or with the preview's html.rm, nothing is
 * split, dimmed or moved. No inline style is written in the markup; `style.setProperty` on an element is CSSOM (the
 * policy's `style-src 'self'` allows it).
 */
import { animate, scroll, spring } from "./moto/engine.js";
import { nextFrame, reducedMotion } from "./motion.js";

const FINE = typeof matchMedia === "function" ? matchMedia("(hover: hover) and (pointer: fine)") : null;
/** sessionStorage: the opening is shown once per tab (the published technical-storage information names the key and its
 * value, «1»; static/js/src/head/head.js reads it before the first paint). A per-visitor convenience: nothing is sent. */
const SEEN_KEY = "ile.hero.discovered";

/** THE OPENING, ONCE PER TAB: it has played on this page; the next home of this tab is drawn at rest. */
function rememberOpening() {
  if (reducedMotion()) return; // nothing played: nothing to remember
  try {
    window.sessionStorage.setItem(SEEN_KEY, "1");
  } catch (error) {
    /* storage refused: the opening may play again on the next load */
  }
}

/** DEPTH: the pointer's place over the hero, from −0.5 to 0.5 on each axis, written once a frame. */
function initDepth(hero) {
  const scene = hero.querySelector("[data-hero-scene]");
  if (!scene || !FINE || !FINE.matches) return;
  let x = 0;
  let y = 0;
  let queued = false;
  const write = () => {
    queued = false;
    hero.style.setProperty("--hb-x", x.toFixed(3)); // on the hero: the scene's levels and the logo's tile inherit it
    hero.style.setProperty("--hb-y", y.toFixed(3));
  };
  const queue = () => {
    if (queued) return;
    queued = true;
    nextFrame().then(write);
  };
  hero.addEventListener(
    "pointermove",
    (event) => {
      if (event.pointerType !== "mouse" || reducedMotion()) return;
      x = event.clientX / window.innerWidth - 0.5;
      y = event.clientY / window.innerHeight - 0.5;
      queue();
    },
    { passive: true },
  );
  hero.addEventListener("pointerleave", () => {
    x = 0;
    y = 0;
    queue();
  });
}

/** THE PLATE: one highlight for the explorer's rows; it appears under the first row touched and glides to the next. */
function initFinder(hero) {
  const finder = hero.querySelector("[data-finder]");
  const plate = finder && finder.querySelector("[data-finder-plate]");
  if (!finder || !plate) return;
  const rows = [...finder.querySelectorAll("[data-finder-row]")];
  let shown = false;
  const place = (row) => {
    if (reducedMotion()) return;
    const top = row.offsetTop + row.offsetParent.offsetTop;
    const to = { transform: `translateY(${top}px)`, opacity: 1 };
    if (!shown) {
      shown = true;
      plate.style.setProperty("transform", to.transform);
      plate.style.setProperty("block-size", `${row.offsetHeight}px`);
      animate(plate, { opacity: [0, 1] }, { duration: 0.16 });
      plate.style.setProperty("opacity", "1");
      return;
    }
    // from where the plate IS (a glide interrupted mid-way continues from there), to the row under the hand
    const from = getComputedStyle(plate).transform;
    plate.style.setProperty("block-size", `${row.offsetHeight}px`);
    plate.style.setProperty("transform", to.transform);
    animate(plate, { transform: [from, to.transform] }, { type: spring, bounce: 0.18, duration: 0.42 });
  };
  const hide = () => {
    if (!shown) return;
    shown = false;
    animate(plate, { opacity: [1, 0] }, { duration: 0.14 });
    plate.style.setProperty("opacity", "0");
  };
  if (reducedMotion()) return; // the rows keep their own highlight (the sheet's :hover and :focus-visible)
  finder.setAttribute("data-finder-live", "");
  rows.forEach((row) => {
    row.addEventListener("pointerenter", () => place(row));
    row.addEventListener("focus", () => place(row));
  });
  finder.addEventListener("pointerleave", hide);
  finder.addEventListener("focusout", (event) => {
    if (!finder.contains(event.relatedTarget)) hide();
  });
}

/** THE WORDS: the statement split into words that light up, in reading order, as the paragraph crosses the screen. */
function initStatement(hero) {
  const statement = hero.querySelector("[data-statement]");
  if (!statement || reducedMotion() || statement.children.length) return;
  const box = statement.getBoundingClientRect();
  if (box.top < window.innerHeight * 0.82) return; // already being read at load: it is never dimmed under the eye
  const words = statement.textContent.trim().split(/\s+/);
  const spans = words.map((word) => {
    const span = document.createElement("span");
    span.setAttribute("data-word", "");
    span.textContent = word;
    return span;
  });
  statement.textContent = "";
  spans.forEach((span, index) => {
    if (index) statement.append(" ");
    statement.append(span);
  });
  const REST = 0.22;
  const paint = (progress) => {
    const lit = progress * (spans.length + 3);
    spans.forEach((span, index) => {
      const amount = Math.min(1, Math.max(0, lit - index));
      span.style.setProperty("--hb-word", (REST + (1 - REST) * amount).toFixed(3));
    });
  };
  paint(0);
  scroll(paint, { target: statement, offset: ["start 0.9", "end 0.55"] });
}

const hero = document.querySelector("[data-hero-brand]");
if (hero) {
  rememberOpening();
  initDepth(hero);
  initFinder(hero);
  initStatement(hero);
}

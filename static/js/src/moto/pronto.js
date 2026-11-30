/**
 * «Pronto» — the door to the Motion engine for the interior pages' tools (ILE-7.3; the owner's directive of 29 Nov 2026,
 * 21:28: «I do not want Motion to stay limited to the home only to avoid one more HTTP request. Evaluate selective
 * loading, dynamic imports, caching, code splitting and the reuse of bundles. Use Motion when it gives noticeably better
 * interactions. Use native animations when they are enough.»)
 *
 * WHERE IT LIVES, AND WHY (measured with esbuild). The engine (static/js/src/moto/engine.js and the library) is ONE
 * chunk of about 10 KB gzip: the home's bundle imports it statically, every other page fetches THE SAME FILE through this
 * door, with `import()`, only when a tool on it asks — cached from the first page that used it. A page without a tool
 * never fetches it; nobody does under reduced motion. The door is a module of its own, not part of the gate
 * (static/js/src/motion.js): inside the gate it rode in the chunk every page loads (+0.77 KB gzip on every page, the
 * console included); here only the pages with a tool carry it.
 *
 *   warm() / warmWhenIdle()   a tool asks for the engine when it is set up, on an idle moment: by the first gesture it
 *                             is there. A promise of the engine, or of null.
 *   springTo(element, keyframes, {bounce, duration, delay})
 *                             a move towards the FINAL state, which the caller has already written. With the engine:
 *                             Motion's spring — real physics (`bounce`, `duration` in seconds, the library's units),
 *                             sampled for the compositor. Until it has arrived, or if it never does: the same two
 *                             frames through the gate's `play()` on the spring token's curve. Keyframes are Motion's:
 *                             `{ transform: ["translateY(8px)", "none"], opacity: [0, 1] }` — from, to.
 *   glide(elements, before)   FLIP: every element that moved since `before` (a Map of its earlier rects) springs from
 *                             where it stood; one that was not there arrives, a few milliseconds after the last.
 *   cascade(elements, keyframes, options)   one spring each, `gap` seconds apart.
 *   halt(element)             stops what this door started on it (a new move starts from where the last one was).
 * Nothing is left behind: the library writes the final frame as an inline style when a move ends — the door removes
 * it, so the sheet's own state rules again. And nothing here hides anything before it moves: without this module, or
 * under reduced motion, every state is simply there.
 */
import { durationToken, easingToken, play, reducedMotion } from "../motion.js";

let engine = null;
let asked = null;
const moving = new WeakMap();
const FALLBACK_CURVE = "cubic-bezier(0.16, 1, 0.3, 1)";

/** Removes what a move wrote on a node — the properties, and the attribute itself once it is empty. */
function clear(element, names) {
  // a keyframe's name is the script's (clipPath); the style's is the sheet's (clip-path)
  for (const name of names) element.style.removeProperty(name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`));
  if (element.getAttribute("style") === "") element.removeAttribute("style");
}

/** Fetch the engine (once). Resolves to it, or to null: under reduced motion it is never fetched. */
export function warm() {
  if (engine) return Promise.resolve(engine);
  if (reducedMotion()) return Promise.resolve(null);
  if (!asked) asked = import("./engine.js").then((module) => (engine = module), () => null);
  return asked;
}

/** Ask for the engine once the page is idle — never before its first paint. */
export function warmWhenIdle() {
  if (reducedMotion() || engine || asked) return;
  if (typeof requestIdleCallback === "function") requestIdleCallback(() => warm(), { timeout: 2500 });
  else setTimeout(() => warm(), 800);
}

/** Stops the move this door started on `element`, leaving no style of it. */
export function halt(element) {
  const earlier = element && moving.get(element);
  if (!earlier) return;
  moving.delete(element);
  earlier.controls.cancel();
  clear(element, earlier.names);
}

/** A spring towards the final state (see the door's note). Returns what is running, or null. */
export function springTo(element, keyframes, { bounce = 0, duration = 0.4, delay = 0 } = {}) {
  if (reducedMotion() || !element) return null;
  halt(element);
  const names = Object.keys(keyframes);
  let controls = null;
  if (engine) {
    const { animate: move, spring } = engine; // the engine's own functions: each asks the gate again
    controls = move(element, keyframes, { type: spring, bounce, duration, delay });
  } else {
    const frames = [{}, {}];
    for (const name of names) {
      frames[0][name] = keyframes[name][0];
      frames[1][name] = keyframes[name][keyframes[name].length - 1];
    }
    const options = { duration: durationToken("--spring-snappy-duration", duration * 1000), delay: delay * 1000, fill: "backwards" };
    try {
      controls = play(element, frames, { ...options, easing: easingToken("--spring-snappy", FALLBACK_CURVE) });
    } catch (error) {
      controls = play(element, frames, { ...options, easing: FALLBACK_CURVE }); // a browser without linear()
    }
  }
  if (!controls) return null;
  const entry = { controls, names };
  moving.set(element, entry);
  Promise.resolve(controls.finished).then(
    () => {
      if (moving.get(element) !== entry) return;
      moving.delete(element);
      clear(element, names);
    },
    () => {},
  );
  return controls;
}

/** One spring each, `gap` seconds apart from `delay` on (the first `limit` are spaced, the rest arrive with the last). */
export function cascade(elements, keyframes, { bounce = 0, duration = 0.36, gap = 0.035, limit = 8, delay = 0 } = {}) {
  if (reducedMotion()) return;
  [...elements].forEach((element, index) => {
    springTo(element, keyframes, { bounce, duration, delay: delay + Math.min(index, limit) * gap });
  });
}

/** FLIP (see the door's note): `before` maps each element to the rect it had before the change. */
export function glide(elements, before, { bounce = 0.12, duration = 0.46, gap = 0.03 } = {}) {
  if (reducedMotion()) return;
  const shown = [...elements].filter((element) => !element.hidden);
  for (const element of shown) halt(element); // measure where each one rests, not where a last move had left it
  let arriving = 0;
  for (const element of shown) {
    const from = before.get(element);
    const to = element.getBoundingClientRect();
    if (!from) {
      const delay = Math.min(arriving++, 8) * gap;
      springTo(element, { opacity: [0, 1], transform: ["translateY(10px) scale(0.985)", "none"] }, { duration: 0.34, delay });
    } else if (Math.abs(from.left - to.left) > 1 || Math.abs(from.top - to.top) > 1) {
      const shift = `translate(${from.left - to.left}px, ${from.top - to.top}px)`;
      springTo(element, { transform: [shift, "none"] }, { bounce, duration });
    }
  }
}

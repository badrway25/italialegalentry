/**
 * THE ENGINE — Motion (motion.dev, MIT) through the motion gate (ILE-7.0 «LegalTech 2027», the owner's corrective mandate
 * of 29 Nov 2026 §5, §6, §8: «choose one main animation engine», «verify why Motion was removed», «measure the real
 * result»).
 *
 * The ONE module that imports the library. It lives beside the gate, not in it: esbuild cannot split the library's
 * modules from the module that imports them, so inside static/js/src/motion.js they rode in the chunk every entry
 * loads (+10.7 KB gzip on every page, the console included). Here they form ONE chunk: the home's bundle imports it
 * statically, and the interior pages' tools fetch the same file on request through the door
 * (static/js/src/moto/pronto.js, ILE-7.3) — cached from the first page that used it.
 *
 * What is handed on, each asking `reducedMotion()` first:
 *   animate   the mini build — the Web Animations API, on the compositor; null under reduced motion (the caller has
 *             written the final state first, as with the gate's `play()`); durations in seconds, Motion's unit;
 *   spring    a real spring as a WAAPI easing: pass it as `type: spring` with `bounce` and `duration`;
 *   scroll    `onScroll(progress)` as a target crosses the view: the browser's scroll timeline where it has one, no
 *             listener of ours; nothing is linked under reduced motion.
 *
 * WHY MOTION, AND WHY IT HAD LEFT. W4-B (16 Oct 2026) removed it for three reasons, each answered here: its last callers
 * had gone (the hero calls it now); a reveal held text at opacity 0 when the script failed (nothing is ever hidden in a
 * sheet waiting for a script: a caller writes a waiting state itself, and only on what is still below the fold); its
 * default curve replaced the token's (a caller passes a spring or a token's curve). Measured with esbuild: these three
 * weigh 9.1 KB gzip as a chunk of their own (ILE-7.3: `inView` and `stagger` left — nothing called them, and an
 * exported function of a shared chunk is never shaken out; the observer of rise.js and a computed delay do their
 * work). Evaluated and left out: GSAP (its core alone 27 KB gzip, a non-open licence, and nothing these three and the
 * platform's own APIs — CSS transitions on the spring tokens, view timelines, the observer — do not give this site),
 * Motion's full `animate` (26 KB), Anime.js (one engine, not two), Lenis (it takes the scroll from the reader).
 */
import { animate as motionAnimate } from "motion/mini";
import { scroll as motionScroll, spring } from "motion";

import { reducedMotion } from "../motion.js";

export { spring };

export function animate(target, keyframes, options) {
  if (reducedMotion() || !target) return null;
  return motionAnimate(target, keyframes, options);
}

export function scroll(onScroll, options) {
  if (reducedMotion()) return () => {};
  return motionScroll(onScroll, options);
}

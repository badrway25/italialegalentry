/**
 * THE ENGINE — Motion (motion.dev, MIT) through the motion gate (ILE-7.0 «LegalTech 2027», the owner's corrective mandate
 * of 29 Nov 2026 §5, §6, §8: «choose one main animation engine», «verify why Motion was removed», «measure the real
 * result»).
 *
 * The ONE module that imports the library. It lives beside the gate, not in it: esbuild cannot split the library's
 * modules from the module that imports them, so inside static/js/src/motion.js they rode in the chunk every entry
 * loads (+10.7 KB gzip on every page, the console included). Here they form one chunk that only the entries that
 * animate with them fetch (the home today), once, cached.
 *
 * What is handed on, each asking `reducedMotion()` first:
 *   animate   the mini build — the Web Animations API, on the compositor; null under reduced motion (the caller has
 *             written the final state first, as with the gate's `play()`); durations in seconds, Motion's unit;
 *   spring    a real spring as a WAAPI easing: pass it as `type: spring` with `bounce` and `duration`;
 *   stagger   a delay function for a group;
 *   inView    `onStart(element)` when a target enters the view; never observes under reduced motion — the caller
 *             hides nothing before asking, so what it would have revealed is already there;
 *   scroll    `onScroll(progress)` as a target crosses the view: the browser's scroll timeline where it has one, no
 *             listener of ours; nothing is linked under reduced motion.
 *
 * WHY MOTION, AND WHY IT HAD LEFT. W4-B (16 Oct 2026) removed it for three reasons, each answered here: its last callers
 * had gone (the hero calls it now); a reveal held text at opacity 0 when the script failed (nothing is ever hidden in a
 * sheet waiting for a script: a caller writes a waiting state itself, and only on what is still below the fold); its
 * default curve replaced the token's (a caller passes a spring or a token's curve). Measured with esbuild: these five
 * weigh 9.2 KB gzip. Evaluated and left out: GSAP (its core alone 27 KB gzip, a non-open licence, and nothing these five
 * and the platform's own APIs — CSS transitions on the spring tokens, view timelines, the observer — do not give this
 * site), Motion's full `animate` (26 KB), Anime.js (one engine, not two), Lenis (it takes the scroll from the reader).
 */
import { animate as motionAnimate } from "motion/mini";
import { inView as motionInView, scroll as motionScroll, spring, stagger } from "motion";

import { reducedMotion } from "../motion.js";

export { spring, stagger };

export function animate(target, keyframes, options) {
  if (reducedMotion() || !target) return null;
  return motionAnimate(target, keyframes, options);
}

export function inView(target, onStart, options) {
  if (reducedMotion() || !target) return () => {};
  return motionInView(target, onStart, options);
}

export function scroll(onScroll, options) {
  if (reducedMotion()) return () => {};
  return motionScroll(onScroll, options);
}

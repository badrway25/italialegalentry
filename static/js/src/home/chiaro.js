/**
 * «La chiarezza» — what the platform does, and what it does not (ILE-7.7; the owner's directive of 30 Nov 2026, §4 and
 * §6: «micro-interactions on each line … light variations of depth … an elegant answer to the pointer … do not hide
 * essential contents while an animation is awaited»). The two surfaces are complete and still without this module;
 * with it, under a fine pointer and never under reduced motion:
 *
 *   THE LIGHT   a soft light follows the pointer over the surface it is on — two custom properties on that surface,
 *               written once a frame (the sheet draws the gradient; Magic UI «Magic Card», React Bits «SpotlightCard»);
 *   THE PLATE   one highlight per surface: it appears under the statement the hand reaches and glides to the next on
 *               a spring, as the hero's explorer does (the engine is the home's own: static/js/src/moto/engine.js).
 *
 * Nothing is fetched, stored or hidden: a statement is drawn whole at rest, and its plate is decoration.
 */
import { animate, spring } from "../moto/engine.js";
import { nextFrame, reducedMotion } from "../motion.js";

const FINE = typeof matchMedia === "function" ? matchMedia("(hover: hover) and (pointer: fine)") : null;

/** THE LIGHT: where the pointer is over this surface, in pixels from its own corner. */
function initLight(surface) {
  let x = 0;
  let y = 0;
  let queued = false;
  const write = () => {
    queued = false;
    surface.style.setProperty("--chiaro-x", `${x}px`);
    surface.style.setProperty("--chiaro-y", `${y}px`);
  };
  surface.addEventListener(
    "pointermove",
    (event) => {
      if (event.pointerType !== "mouse") return;
      const box = surface.getBoundingClientRect();
      x = Math.round(event.clientX - box.left);
      y = Math.round(event.clientY - box.top);
      if (queued) return;
      queued = true;
      nextFrame().then(write);
    },
    { passive: true },
  );
  surface.addEventListener("pointerleave", () => {
    surface.style.removeProperty("--chiaro-x");
    surface.style.removeProperty("--chiaro-y");
    if (surface.getAttribute("style") === "") surface.removeAttribute("style");
  });
}

/** THE PLATE: under the first statement touched, then gliding to the one the hand moves to. */
function initPlate(surface) {
  const plate = surface.querySelector("[data-chiaro-lastra]");
  const rows = [...surface.querySelectorAll("[data-chiaro-voce]")];
  if (!plate || !rows.length) return;
  let shown = false;
  const place = (row) => {
    const to = `translateY(${row.offsetTop}px)`;
    plate.style.setProperty("block-size", `${row.offsetHeight}px`);
    if (!shown) {
      shown = true;
      plate.style.setProperty("transform", to);
      plate.style.setProperty("opacity", "1");
      animate(plate, { opacity: [0, 1] }, { duration: 0.16 });
      return;
    }
    // from where the plate IS (a glide interrupted on its way continues from there) to the statement under the hand
    const from = getComputedStyle(plate).transform;
    plate.style.setProperty("transform", to);
    animate(plate, { transform: [from, to] }, { type: spring, bounce: 0.16, duration: 0.4 });
  };
  const hide = () => {
    if (!shown) return;
    shown = false;
    plate.style.setProperty("opacity", "0");
    animate(plate, { opacity: [1, 0] }, { duration: 0.14 });
  };
  rows.forEach((row) => row.addEventListener("pointerenter", (event) => event.pointerType === "mouse" && place(row)));
  surface.addEventListener("pointerleave", hide);
}

const root = document.querySelector("[data-chiaro]");
if (root && FINE && FINE.matches && !reducedMotion()) {
  root.setAttribute("data-chiaro-live", "");
  root.querySelectorAll("[data-chiaro-faccia]").forEach((surface) => {
    initLight(surface);
    initPlate(surface);
  });
}

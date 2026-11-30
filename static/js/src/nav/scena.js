/**
 * «La scena» — what moves in the letterhead's panels with Motion (ILE-7.9; the owner's directive of 30 Nov 2026, §2 and
 * §10: «transizioni coordinate dei mega menu … passaggio fluido tra contenuti … evidenziazione dinamica … non limitarti
 * a semplici dissolvenze … mantieni reduced motion, progressive enhancement, accessibilità, CSP e performance»).
 *
 * Fetched by nav.js the first time a fine pointer enters the bar — never from the keyboard, never under reduced motion,
 * never on a phone — and it asks the Motion engine through the one door (static/js/src/moto/pronto.js): by the first
 * door change the engine is there; until it is, the door answers with the gate's own spring curve. Without this module
 * every panel is complete and still, and _portico.css draws the opening, the morph and the arrival on its own.
 *
 *   THE PLATE   one per link group: it appears under the row the hand (or the focus) reaches and glides to the next on
 *               a spring, as the home's «chiarezza» does (home/chiaro.js); its resting place is two custom properties
 *               the sheet reads, so nothing is left behind when a move ends; from the keyboard it simply is there.
 *   THE SWITCH  on a door change (nav.js's `portico:switch`) the old panel's content stays a moment over the standing
 *               stage — an inert copy, hidden from assistive technology, with none of the page's ids — and leaves
 *               towards the side away from the door moved to (mirrored in RTL) while the new one arrives (_portico.css);
 *               it is removed once gone. Nothing waits on it: a click or a key acts on the new panel at once.
 */
import { reducedMotion } from "../motion.js";
import { springTo, warm } from "../moto/pronto.js";

const rtl = () => document.documentElement.dir === "rtl";
const byKey = () => document.documentElement.dataset.input === "key";
const COPY_ATTRIBUTES = ["id", "data-portico-panel", "data-portico-photo", "data-portico-group", "aria-labelledby", "aria-describedby", "style"];

function initPlates(nav) {
  const hide = (group) => group && group.querySelector(".portico__plate")?.classList.remove("is-on");
  const place = (link) => {
    const group = link.closest("[data-portico-group]");
    const plate = group && group.querySelector(".portico__plate");
    if (!plate) return;
    const box = group.getBoundingClientRect();
    const row = link.getBoundingClientRect();
    const x = Math.round(rtl() ? row.right - box.right : row.left - box.left);
    const y = Math.round(row.top - box.top);
    const from = plate.classList.contains("is-on") ? getComputedStyle(plate).transform : "";
    plate.style.setProperty("inline-size", `${Math.round(row.width)}px`);
    plate.style.setProperty("block-size", `${Math.round(row.height)}px`);
    plate.style.setProperty("--portico-plate-x", `${x}px`);
    plate.style.setProperty("--portico-plate-y", `${y}px`);
    group.setAttribute("data-live", "");
    plate.classList.add("is-on");
    // from where the plate IS (a glide interrupted on its way continues from there) to the row under the hand
    if (from && from !== "none" && !byKey()) springTo(plate, { transform: [from, `translate(${x}px, ${y}px)`] }, { bounce: 0.16, duration: 0.4 });
  };
  const leave = (event) => {
    const group = event.target.closest("[data-portico-group]");
    if (group && !group.contains(event.relatedTarget)) hide(group);
  };
  nav.addEventListener("pointerover", (event) => {
    const link = event.pointerType === "mouse" && event.target.closest(".portico__link");
    if (link) place(link);
  });
  nav.addEventListener("pointerout", leave);
  nav.addEventListener("focusin", (event) => {
    const link = event.target.closest(".portico__link");
    if (link) place(link);
  });
  nav.addEventListener("focusout", leave);
  nav.addEventListener("portico:switch", () => nav.querySelectorAll(".portico__plate.is-on").forEach((plate) => plate.classList.remove("is-on")));
}

function initSwitch(nav) {
  nav.addEventListener("portico:switch", ({ detail }) => {
    nav.querySelectorAll(".portico__ghost").forEach((old) => old.remove());
    const { panel, was, forward } = detail || {};
    if (reducedMotion() || byKey() || !panel || !was) return;
    const copy = was.cloneNode(true);
    for (const node of [copy, ...copy.querySelectorAll("*")]) for (const name of COPY_ATTRIBUTES) node.removeAttribute(name);
    copy.classList.add("portico__ghost");
    copy.setAttribute("aria-hidden", "true");
    copy.setAttribute("inert", "");
    panel.append(copy);
    const away = (forward ? -24 : 24) * (rtl() ? -1 : 1);
    copy.style.setProperty("opacity", "0");
    const going = springTo(copy, { opacity: [1, 0], transform: ["none", `translateX(${away}px)`] }, { duration: 0.3 });
    const done = () => copy.remove();
    if (!going) done();
    else Promise.resolve(going.finished).then(done, done);
  });
}

export function scena(nav) {
  if (reducedMotion()) return;
  warm();
  nav.setAttribute("data-scena", "");
  initPlates(nav);
  initSwitch(nav);
}

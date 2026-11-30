/**
 * «Il filtro» — a list found by a word or by a group (ILE-7.2; the owner's mandate of 29 Nov 2026, §14: «a digital
 * services portal: a search, useful filters», and his directive of the same evening: «pages become useful, interactive
 * digital tools»). ONE module for every page that lists things a reader looks for: the individuals' categories
 * (/parcours/), the businesses' areas (/entreprises/), the news.
 *
 * Progressive enhancement: the tools are `hidden` in the markup and shown here; without this module the page is the
 * plain list, whole. Nothing is fetched, nothing is stored; `hidden` and two attributes are all that is written.
 *
 * THE CONTRACT (data attributes; the classes are the page's own or v5/_filtro.css):
 *   [data-filtro]                      the root: one filter, its tools and its list
 *   [data-filtro-tools] hidden         the tools, shown once the module runs
 *   input[data-filtro-search]          the word (optional)
 *   button[data-filtro-chip="<key>"]   the groups, "" for all (aria-pressed); data-filtro-anchor="<id>" names the group
 *                                      in the address (#<id>), so a link can open the page on it
 *   [data-filtro-list]                 the list; carries data-filtered while a word or a group is on
 *   [data-filtro-group="<key>"]        a group's box: put away when none of its items is left
 *   [data-filtro-item]                 an item: its text is searched (case, accents and Arabic marks folded), plus
 *                                      data-filtro-text; its groups are its box's key or data-filtro-keys="a b";
 *                                      when it holds a [data-filtro-label], that part alone is searched (an item's
 *                                      own actions are not its name)
 *   [data-filtro-status]               the count, a live region: data-many="… {n}", data-none="…"
 *   [data-filtro-empty] hidden         nothing found; [data-filtro-reset] clears everything and returns the focus
 *
 * MOTION (the gate: static/js/src/motion.js; the engine's door: static/js/src/moto/pronto.js — ILE-7.3, the owner's
 * directive of 29 Nov 2026, 21:28: Motion in the interior pages, «filters and search, the selection of categories, the
 * opening of the cards»). A group chosen with a chip rearranges the list: the items that stay glide from where they
 * stood on a spring (FLIP), the ones that arrive come in a few milliseconds apart; the chosen group's plate travels
 * from the chip that held it to the chip that takes it (a window over a copy of the row: every word stays readable on
 * its way); an item that is a disclosure lets what it opens on arrive.
 * Typing is answered at once, without movement. Under reduced motion nothing moves and the engine is never fetched.
 */
import { reducedMotion, settled } from "./motion.js";
import { cascade, glide, springTo, warmWhenIdle } from "./moto/pronto.js";

const MARKS = /[̀-ًͯ-ٟـ]/g;

/** Case, accents and Arabic marks folded: «etudes» finds «Études». */
export function fold(text) {
  return String(text || "")
    .normalize("NFD")
    .replace(MARKS, "")
    .toLowerCase()
    .trim();
}

function setup(root) {
  const tools = root.querySelector("[data-filtro-tools]");
  const search = root.querySelector("[data-filtro-search]");
  const chips = [...root.querySelectorAll("[data-filtro-chip]")];
  const status = root.querySelector("[data-filtro-status]");
  const empty = root.querySelector("[data-filtro-empty]");
  const reset = root.querySelector("[data-filtro-reset]");
  const list = root.querySelector("[data-filtro-list]") || root;
  const boxes = [...root.querySelectorAll("[data-filtro-group]")];
  const items = [...root.querySelectorAll("[data-filtro-item]")].map((element) => {
    const box = element.closest("[data-filtro-group]");
    const keys = (element.dataset.filtroKeys || (box ? box.dataset.filtroGroup : "")).split(/\s+/).filter(Boolean);
    const label = element.querySelector("[data-filtro-label]") || element;
    return { element, box, keys, text: fold(label.textContent + " " + (element.dataset.filtroText || "")) };
  });
  if (!tools || !items.length) return;
  let group = "";

  /**
   * The chosen group's plate in flight. A copy of the row, drawn as chosen, is laid over it and seen through a WINDOW
   * (a clip) that travels from the chip that held the choice to the chip that takes it: inside the window every word
   * reads on the plate, outside it nothing changes — at no instant is a word unreadable. On arrival the copy is
   * removed; at rest the pressed chip is drawn by the sheet alone. The copy is inert and hidden from assistive
   * technology, and carries none of the chips' data: it can be neither focused, pressed nor counted.
   */
  let flight = 0;
  const slide = (from, to) => {
    const seat = to && to.parentElement;
    if (reducedMotion() || !from || !seat || from === to) return;
    const frame = seat.getBoundingClientRect();
    const windowOn = (chip) => {
      const r = chip.getBoundingClientRect();
      if (!r.width) return "";
      const edges = [r.top - frame.top, frame.right - r.right, frame.bottom - r.bottom, r.left - frame.left];
      return `inset(${edges.map((edge) => `${edge.toFixed(1)}px`).join(" ")} round ${(r.height / 2).toFixed(1)}px)`;
    };
    const start = windowOn(from);
    const end = windowOn(to);
    if (!start || !end) return;
    seat.querySelectorAll(".filtro__lastra").forEach((old) => old.remove());
    for (const chip of chips) chip.removeAttribute("data-filtro-arriving");
    const veil = seat.cloneNode(true);
    veil.className = `${seat.className} filtro__lastra`;
    for (const name of ["role", "aria-label", "id"]) veil.removeAttribute(name);
    veil.setAttribute("aria-hidden", "true");
    veil.setAttribute("inert", "");
    for (const copy of veil.querySelectorAll("*")) {
      for (const name of ["id", "data-filtro-chip", "data-filtro-anchor", "aria-pressed"]) copy.removeAttribute(name);
    }
    veil.style.setProperty("clip-path", end);
    seat.append(veil);
    to.setAttribute("data-filtro-arriving", "");
    const run = ++flight;
    const land = async () => {
      if (run === flight) to.removeAttribute("data-filtro-arriving");
      await settled(to, { timeout: 400 }); // the chip takes its own pressed drawing under the copy, then the copy goes
      veil.remove();
    };
    const running = springTo(veil, { clipPath: [start, end] }, { bounce: 0.14, duration: 0.42 });
    if (!running) land();
    else Promise.resolve(running.finished).then(land, land);
  };

  const apply = (moving) => {
    const words = search ? fold(search.value).split(/\s+/).filter(Boolean) : [];
    const before =
      moving && !reducedMotion()
        ? new Map(items.filter((item) => !item.element.hidden).map((item) => [item.element, item.element.getBoundingClientRect()]))
        : null;
    const kept = new Map(boxes.map((box) => [box, 0]));
    let shown = 0;
    for (const item of items) {
      const on = (!group || item.keys.includes(group)) && words.every((word) => item.text.includes(word));
      item.element.hidden = !on;
      if (!on) continue;
      shown += 1;
      if (item.box) kept.set(item.box, kept.get(item.box) + 1);
    }
    for (const box of boxes) box.hidden = kept.get(box) === 0;
    const filtered = Boolean(group) || words.length > 0;
    list.toggleAttribute("data-filtered", filtered);
    if (status) {
      status.hidden = !filtered;
      status.textContent = shown ? status.dataset.many.replace("{n}", String(shown)) : status.dataset.none;
    }
    if (empty) empty.hidden = shown > 0;
    if (before) glide(items.map((item) => item.element), before);
  };

  const choose = (key, { moving = true, address = true } = {}) => {
    group = key;
    let anchor = "";
    const held = chips.find((chip) => chip.getAttribute("aria-pressed") === "true");
    let taken = null;
    for (const chip of chips) {
      const on = chip.dataset.filtroChip === key;
      chip.setAttribute("aria-pressed", String(on));
      if (on) {
        anchor = chip.dataset.filtroAnchor || "";
        taken = chip;
      }
    }
    if (moving) slide(held, taken);
    apply(moving);
    // the address says the group (a link can open the page on it); never a new history entry, never a jump
    if (address && chips.some((chip) => chip.dataset.filtroAnchor)) {
      const url = anchor ? `#${anchor}` : location.pathname + location.search;
      try {
        history.replaceState(history.state, "", url);
      } catch (error) {
        /* a sandboxed document: the filter works, the address stays */
      }
    }
  };

  /** The group the address names (#<anchor>), or "" — the home's explorer leads here. */
  const named = () => {
    const id = decodeURIComponent(location.hash.slice(1));
    const chip = id && chips.find((candidate) => candidate.dataset.filtroAnchor === id);
    return chip ? chip.dataset.filtroChip : "";
  };

  if (search) search.addEventListener("input", () => apply(false));
  for (const chip of chips) chip.addEventListener("click", () => choose(chip.dataset.filtroChip));
  if (reset) {
    reset.addEventListener("click", () => {
      if (search) search.value = "";
      choose("");
      if (search) search.focus();
    });
  }
  window.addEventListener("hashchange", () => {
    const key = named();
    if (key && key !== group) choose(key, { address: false });
  });
  // an item that is a disclosure: what it opens on arrives (`toggle` does not bubble: heard on its way down)
  root.addEventListener(
    "toggle",
    (event) => {
      const details = event.target;
      if (!(details instanceof HTMLDetailsElement) || !details.open || !details.closest("[data-filtro-item]")) return;
      const inside = [...details.children].filter((child) => child.tagName !== "SUMMARY");
      cascade(inside, { opacity: [0, 1], transform: ["translateY(-6px)", "none"] }, { duration: 0.3 });
    },
    true,
  );
  tools.hidden = false;
  warmWhenIdle();
  const first = named();
  if (first) choose(first, { moving: false, address: false });
}

document.querySelectorAll("[data-filtro]").forEach(setup);

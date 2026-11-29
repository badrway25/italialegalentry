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
 * MOTION (the gate: static/js/src/motion.js). A group chosen with a chip rearranges the list: the items that stay glide
 * from where they stood (FLIP, the Web Animations API through `play()`), the ones that arrive fade in a few
 * milliseconds apart. Typing is answered at once, without movement. Under reduced motion nothing moves.
 */
import { durationToken, easingToken, play, reducedMotion } from "./motion.js";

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

  const glide = (before) => {
    const duration = durationToken("--motion-emphasized", 320);
    const easing = easingToken("--ease-out-expo", "cubic-bezier(0.16, 1, 0.3, 1)");
    let arriving = 0;
    for (const { element } of items) {
      if (element.hidden) continue;
      const from = before.get(element);
      const to = element.getBoundingClientRect();
      if (!from) {
        const delay = Math.min(arriving++, 8) * 24;
        play(
          element,
          [
            { opacity: 0, transform: "translateY(8px)" },
            { opacity: 1, transform: "none" },
          ],
          { duration, easing, delay, fill: "backwards" },
        );
      } else if (Math.abs(from.left - to.left) > 1 || Math.abs(from.top - to.top) > 1) {
        const shift = `translate(${from.left - to.left}px, ${from.top - to.top}px)`;
        play(element, [{ transform: shift }, { transform: "none" }], { duration, easing });
      }
    }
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
    if (before) glide(before);
  };

  const choose = (key, { moving = true, address = true } = {}) => {
    group = key;
    let anchor = "";
    for (const chip of chips) {
      const on = chip.dataset.filtroChip === key;
      chip.setAttribute("aria-pressed", String(on));
      if (on) anchor = chip.dataset.filtroAnchor || "";
    }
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
  tools.hidden = false;
  const first = named();
  if (first) choose(first, { moving: false, address: false });
}

document.querySelectorAll("[data-filtro]").forEach(setup);

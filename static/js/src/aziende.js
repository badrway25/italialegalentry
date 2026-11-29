/**
 * «Compose your request» — the businesses' areas (/entreprises/, band #aree; ILE-7.2, the owner's directive of 29 Nov
 * 2026: «pages become useful, interactive digital tools»). A business person ticks the areas that concern them; the
 * panel «Votre sélection» counts them, lists them as removable chips, opens a mail to the site's one address with the
 * list, or copies the list.
 *
 * NOT a form: no <form>, no name, nothing posted, nothing stored, nothing fetched. The mail is a plain mailto: link the
 * visitor's own mail program sends; the clipboard is written only on a click and only where the browser offers it.
 * Progressive enhancement: the checkboxes and the panel are drawn under html.js (v5 head script); without script the band
 * is the plain list of the eleven areas, with the owner's call and the mandatory note.
 *
 * THE CONTRACT (data attributes on the band's grid):
 *   [data-aziende]  data-email, data-subject, data-intro, data-outro, data-copied: the mail's address, subject, first and
 *                   closing lines, and the panel's word after a copy (all in the page's language, from the template)
 *   [data-aziende-area]  the checkboxes (id + label for the name; data-short: the chip's short name)
 *   [data-aziende-panel] the panel: [data-aziende-count] (role=status; data-none|one|many with {n}), [data-aziende-empty],
 *                   [data-aziende-full], [data-aziende-chosen] (the list of chips), [data-aziende-mail] (the link),
 *                   [data-aziende-copy], [data-aziende-clear], <template data-aziende-model data-remove="… {area}">
 *   [data-aziende-dock] hidden   the phone's bar (the panel stands after the list under 64 rem): shown while something
 *                   is chosen, [data-aziende-dock-count] repeats the count for the eye, a link leads to the panel
 * The chips and the count are written with createElement / textContent: no markup is injected.
 *
 * MOTION (the gate: static/js/src/motion.js): a chip arrives with 8 px and opacity, the count answers a change with the
 * same small step; the tick is the sheet's own transition. Under reduced motion nothing moves.
 */
import { durationToken, easingToken, play } from "./motion.js";

function setup(root) {
  const boxes = [...root.querySelectorAll("[data-aziende-area]")];
  const panel = root.querySelector("[data-aziende-panel]");
  if (!boxes.length || !panel) return;
  const count = panel.querySelector("[data-aziende-count]");
  const empty = panel.querySelector("[data-aziende-empty]");
  const full = panel.querySelector("[data-aziende-full]");
  const chosen = panel.querySelector("[data-aziende-chosen]");
  const mail = panel.querySelector("[data-aziende-mail]");
  const copy = panel.querySelector("[data-aziende-copy]");
  const clear = panel.querySelector("[data-aziende-clear]");
  const model = panel.querySelector("template[data-aziende-model]");
  const title = panel.querySelector("h3");
  const dock = root.querySelector("[data-aziende-dock]");
  const dockCount = dock && dock.querySelector("[data-aziende-dock-count]");
  const labelOf = (box) => {
    const label = root.querySelector(`label[for="${box.id}"]`);
    return label ? label.textContent.replace(/\s+/g, " ").trim() : box.id;
  };
  const entries = new Map(boxes.map((box) => [box, { box, label: labelOf(box), short: box.dataset.short || labelOf(box) }]));
  const chips = new Map();
  let announce = 0;

  const picked = () => boxes.filter((box) => box.checked).map((box) => entries.get(box));

  const body = (list) => [root.dataset.intro, "", ...list.map((entry) => `- ${entry.label}`), "", root.dataset.outro].join("\n");

  const wording = (n) =>
    n === 0 ? count.dataset.none : n === 1 ? count.dataset.one : count.dataset.many.replace("{n}", String(n));

  const step = (element) => {
    const duration = durationToken("--motion-standard", 200);
    const easing = easingToken("--ease-out-expo", "cubic-bezier(0.16, 1, 0.3, 1)");
    play(element, [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], { duration, easing });
  };

  // the phone's bar comes up from the foot of the view with the first tick
  const rise = (element) => {
    const duration = durationToken("--motion-emphasized", 320);
    const easing = easingToken("--ease-out-expo", "cubic-bezier(0.16, 1, 0.3, 1)");
    play(element, [{ opacity: 0, transform: "translateY(100%)" }, { opacity: 1, transform: "none" }], { duration, easing });
  };

  const makeChip = (entry) => {
    const item = model.content.firstElementChild.cloneNode(true);
    const button = item.querySelector("button");
    item.querySelector(".imprese-aree__togli-testo").textContent = entry.short;
    button.setAttribute("aria-label", model.dataset.remove.replace("{area}", entry.label));
    button.addEventListener("click", () => remove(entry));
    return item;
  };

  const remove = (entry) => {
    const item = chips.get(entry.box);
    const next = item && (item.nextElementSibling || item.previousElementSibling);
    entry.box.checked = false;
    render(false);
    const target = next && next.querySelector("button");
    (target || title).focus();
  };

  /** One pass: the chips follow the ticks (the order is the owner's, whatever the order of the ticks), then the count and the mail. */
  const render = (animate = true) => {
    const list = picked();
    for (const [box, item] of chips) {
      if (!box.checked) {
        item.remove();
        chips.delete(box);
      }
    }
    for (const entry of list) {
      if (!chips.has(entry.box)) {
        const item = makeChip(entry);
        chips.set(entry.box, item);
        chosen.append(item);
        if (animate) step(item);
      }
    }
    for (const entry of list) chosen.append(chips.get(entry.box)); // the owner's order
    const n = list.length;
    clearTimeout(announce);
    const before = count.textContent;
    count.textContent = wording(n);
    if (animate && before !== count.textContent) step(count);
    empty.hidden = n > 0;
    full.hidden = n === 0;
    if (dock && dockCount) {
      const arriving = dock.hidden && n > 0;
      dock.hidden = n === 0;
      dockCount.textContent = wording(n);
      if (animate && arriving) rise(dock);
    }
    const query = `subject=${encodeURIComponent(root.dataset.subject)}&body=${encodeURIComponent(body(list))}`;
    mail.setAttribute("href", `mailto:${root.dataset.email}?${query}`);
  };

  for (const box of boxes) box.addEventListener("change", () => render());
  clear.addEventListener("click", () => {
    for (const box of boxes) box.checked = false;
    render(false);
    title.focus();
  });
  if (copy && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    copy.hidden = false;
    copy.addEventListener("click", () => {
      navigator.clipboard.writeText(body(picked())).then(
        () => {
          count.textContent = root.dataset.copied;
          clearTimeout(announce);
          announce = setTimeout(() => {
            count.textContent = wording(picked().length);
          }, 2400);
        },
        () => {
          /* the clipboard refused: the mail link and the chips are still there */
        },
      );
    });
  }
  render(false);
}

document.querySelectorAll("[data-aziende]").forEach(setup);

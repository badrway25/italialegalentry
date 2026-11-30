/**
 * The questionnaire's result as a checklist (ILE-7.8 — the owner's mandate of 29 Nov 2026, 18:15: «le pagine diventino
 * progressivamente strumenti digitali utili e interattivi»). The next steps are drawn by the server with a checkbox in
 * front of each (the cautions of «Points d'attention» have none); without this script the boxes stay `hidden` and the
 * list reads as a plain list. With it:
 *  * the boxes are shown and a progress line counts the ticked steps («Étapes cochées : 2 sur 7», aria-live);
 *  * the ticks are kept for THIS TAB only: sessionStorage, ONE key — KEY_PREFIX + the questionnaire session's id — that
 *    holds the indexes of the ticked steps (numbers: no text, nothing personal). Never localStorage, never a cookie,
 *    nothing is sent anywhere. «Recommencer le questionnaire» forgets them; a new session has a new id, so an old key
 *    is ignored;
 *  * «Copier la liste» writes plain text to the clipboard — only on a click, only where the browser offers it: the
 *    title, each group's heading, each step as «[x]» or «[ ]», the cautions as lines, then the disclaimer exactly as the
 *    page renders it (read from the page, never written here);
 *  * printing is the PAGE's action, not the list's: the result's one «Imprimer cette page» is the foot's button
 *    (orienta.js); wizard.css's print style gives the printed page its checklist, boxes as ticked. ILE-7.9: this
 *    script had a second, identical button beside «Copier la liste» — two buttons with one name on one page.
 * The contract (the section's data attributes): [data-checklist] data-session, data-progress («… {done} … {total}»),
 * data-copied, data-failed; [data-checklist-item] the boxes; [data-checklist-tools] hidden until here, with
 * [data-checklist-progress], [data-checklist-fill], [data-checklist-copy], [data-checklist-feedback]. Text is written with textContent; no markup is injected; no request is made.
 */
const KEY_PREFIX = "ile:orientation:checklist:";

const root = document.querySelector("[data-checklist]");

const storage = () => {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
};

const setup = (section) => {
  const boxes = [...section.querySelectorAll("[data-checklist-item]")];
  const tools = section.querySelector("[data-checklist-tools]");
  if (!boxes.length || !tools) return;
  const key = KEY_PREFIX + (section.dataset.session || "");
  const progress = tools.querySelector("[data-checklist-progress]");
  const fill = tools.querySelector("[data-checklist-fill]");
  const copy = tools.querySelector("[data-checklist-copy]");
  const feedback = tools.querySelector("[data-checklist-feedback]");
  let announce = 0;

  const save = () => {
    const store = storage();
    if (!store) return;
    const ticked = [];
    boxes.forEach((box, index) => {
      if (box.checked) ticked.push(index);
    });
    try {
      if (ticked.length) store.setItem(key, JSON.stringify(ticked));
      else store.removeItem(key);
    } catch {
      /* storage full or refused: the ticks stand for this page only */
    }
  };

  const render = () => {
    const done = boxes.filter((box) => box.checked).length;
    progress.textContent = (section.dataset.progress || "")
      .replace("{done}", String(done))
      .replace("{total}", String(boxes.length));
    if (fill) fill.style.setProperty("inline-size", `${Math.round((done / boxes.length) * 100)}%`);
  };

  // what this tab remembered for this very session
  const store = storage();
  if (store) {
    try {
      const remembered = JSON.parse(store.getItem(key) || "[]");
      if (Array.isArray(remembered)) {
        remembered.forEach((index) => {
          if (Number.isInteger(index) && boxes[index]) boxes[index].checked = true;
        });
      }
    } catch {
      /* an unreadable value is ignored */
    }
  }

  boxes.forEach((box) => {
    box.hidden = false;
    box.addEventListener("change", () => {
      render();
      save();
    });
  });
  section.dataset.ticking = "";
  tools.hidden = false;
  render();

  // restarting the questionnaire forgets the ticks
  document.querySelectorAll(".wizard-result__restart").forEach((form) => {
    form.addEventListener("submit", () => {
      const s = storage();
      if (!s) return;
      try {
        s.removeItem(key);
      } catch {
        /* nothing to forget */
      }
    });
  });

  const text = (node) => (node ? node.textContent.replace(/\s+/g, " ").trim() : "");
  const plain = () => {
    const lines = [text(document.querySelector(".wizard-result h1"))];
    section.querySelectorAll(".wizard-result__group").forEach((group) => {
      lines.push("", text(group.querySelector(".wizard-result__group-title")));
      group.querySelectorAll(".wizard-result__list > li").forEach((item) => {
        const box = item.querySelector("[data-checklist-item]");
        lines.push(box ? `${box.checked ? "[x]" : "[ ]"} ${text(item.querySelector("label"))}` : text(item));
      });
    });
    const disclaimer = text(document.querySelector(".wizard-result__disclaimer"));
    if (disclaimer) lines.push("", disclaimer);
    return lines.join("\n");
  };

  if (copy && feedback && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    copy.hidden = false;
    copy.parentElement.hidden = false; // the row of actions exists only where there is one
    const say = (words) => {
      feedback.textContent = words;
      clearTimeout(announce);
      announce = setTimeout(() => {
        feedback.textContent = "";
      }, 3200);
    };
    copy.addEventListener("click", () => {
      navigator.clipboard.writeText(plain()).then(
        () => say(section.dataset.copied || ""),
        () => say(section.dataset.failed || ""),
      );
    });
  }
};

if (root) setup(root);

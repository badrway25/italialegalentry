/**
 * «Lo sportello» — the contact page's copy action (V5.32, lane D; after 21st.dev «Contact Page», efferd id 7139: the
 * address with a copy-to-clipboard action — adapted, not copied). Progressive enhancement: the button is `hidden` in
 * the markup and shown only where the Clipboard API exists; without it the address stays a mailto link to select.
 *
 * Markup (templates/pages/contact.html):
 *   [data-copia="<id>"]        the button; <id> is the element whose text is copied;
 *   [data-copia-fatto]         its «copied» sentence (the page's own words, in the page's language);
 *   [data-copia-testo]         the button's visible words, swapped for 2 s;
 *   [data-copia-stato]         a role=status sibling that says the result to assistive technology.
 * No word is written by this module.
 */
import { durationToken, easingToken, play } from "./motion.js";

// The answer to an action arrives (ILE-7.3, «feedback delle azioni»): a short lift through the gate, on a token's curve —
// the platform is enough here, no engine; nothing moves under reduced motion.
const answer = (element) =>
  play(element, [{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], {
    duration: durationToken("--motion-standard", 200),
    easing: easingToken("--ease-out-expo", "cubic-bezier(0.16, 1, 0.3, 1)"),
  });

for (const button of document.querySelectorAll("[data-copia]")) {
  const source = document.getElementById(button.dataset.copia);
  if (!source || !navigator.clipboard || !window.isSecureContext) continue;
  const words = button.querySelector("[data-copia-testo]");
  const status = button.parentElement.querySelector("[data-copia-stato]");
  const rest = words ? words.textContent : "";
  let timer = 0;
  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
    } catch {
      return;
    }
    const done = button.dataset.copiaFatto || "";
    button.dataset.copiato = "";
    if (words) {
      words.textContent = done;
      answer(words);
    }
    if (status) status.textContent = done;
    clearTimeout(timer);
    timer = setTimeout(() => {
      delete button.dataset.copiato;
      if (words) words.textContent = rest;
      if (status) status.textContent = "";
    }, 2000);
  });
}

/* ---- ILE-7.1 · «à qui s'adresse votre demande ?» — the audiences as tabs (templates/pages/partials/_pubblici.html) ----
   Progressive enhancement: without this the four panels are listed in order and the names are links to them. With it,
   the ARIA tabs pattern — roving tabindex, the arrows (mirrored on a right-to-left page), Home and End, activation on
   focus — one panel at a time, and a cursor under the chosen name: its place and width are written as two custom
   properties and the sheet moves it on the snappy spring (zero under reduced motion: the token is). The address
   chooses the first tab when it names a panel (#pubblici-entreprises). No motion is started here: nothing to gate. */
function initAudiences(root) {
  const list = root.querySelector("[data-pubblici-tabs]");
  const tabs = [...root.querySelectorAll("[data-pubblici-tab]")];
  const panels = tabs.map((tab) => root.querySelector(tab.hash));
  const cursor = root.querySelector("[data-pubblici-cursor]");
  if (!list || tabs.length < 2 || panels.includes(null)) return;
  const rtl = getComputedStyle(root).direction === "rtl";
  list.setAttribute("role", "tablist");
  list.setAttribute("aria-labelledby", "contact-audiences-title");
  tabs.forEach((tab, i) => {
    tab.parentElement.setAttribute("role", "none");
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panels[i].id);
    panels[i].setAttribute("role", "tabpanel");
    panels[i].setAttribute("tabindex", "0");
  });
  list.closest(".pubblici__barra").parentElement.querySelector(".pubblici__pannelli").setAttribute("data-pubblici-live", "");

  const place = (tab) => {
    if (!cursor) return;
    const bar = cursor.parentElement.getBoundingClientRect();
    const box = tab.getBoundingClientRect();
    const start = rtl ? bar.right - box.right : box.left - bar.left;
    cursor.style.setProperty("--pubblici-x", `${(rtl ? -1 : 1) * (start + cursor.parentElement.scrollLeft * (rtl ? -1 : 1))}px`);
    cursor.style.setProperty("--pubblici-w", `${box.width}px`);
  };
  const show = (i, focus) => {
    tabs.forEach((tab, k) => {
      tab.setAttribute("aria-selected", String(k === i));
      tab.tabIndex = k === i ? 0 : -1;
      panels[k].hidden = k !== i;
    });
    place(tabs[i]);
    if (focus) tabs[i].focus();
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      show(i, true);
    });
    tab.addEventListener("keydown", (event) => {
      const step = { ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1 }[event.key];
      let next = null;
      if (step) next = (i + step + tabs.length) % tabs.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      if (next === null) return;
      event.preventDefault();
      show(next, true);
    });
  });
  const named = tabs.findIndex((tab) => tab.hash && tab.hash === window.location.hash);
  show(named >= 0 ? named : 0, false);
  window.addEventListener("resize", () => place(tabs.find((tab) => tab.getAttribute("aria-selected") === "true") || tabs[0]));
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => place(tabs.find((tab) => tab.getAttribute("aria-selected") === "true") || tabs[0]));
}

/**
 * ILE-7.2 — «de quoi s'agit-il ?» (the owner's mandate of 28 Nov 2026 §19): in the individuals' panel his three
 * situations become three buttons (one pressed at a time; pressing it again releases it). The chosen one is written in
 * the SUBJECT of the panel's message — «Italy Legal Entry — Privati — Rigetto di un visto» — and said in a live line.
 * Nothing else: no field, nothing stored, nothing sent; the address is the template's. Without this module the three
 * situations are three lines of text and the message keeps its plain subject.
 */
function initSituations(box) {
  const panel = box.closest("[data-pubblici-panel]");
  const mail = panel && panel.querySelector("[data-pubblici-posta]");
  const said = box.querySelector("[data-pubblici-oggetto]");
  const base = box.dataset.subject || "";
  if (!mail || !base) return;
  const address = mail.getAttribute("href").split("?")[0];
  const buttons = [...box.querySelectorAll("[data-pubblici-caso]")].map((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "pubblici__scelta";
    button.textContent = item.textContent.trim();
    button.setAttribute("aria-pressed", "false");
    button.dataset.subject = item.dataset.pubbliciCaso;
    item.textContent = "";
    item.append(button);
    return button;
  });
  const choose = (chosen) => {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button === chosen));
    const subject = chosen ? `${base} — ${chosen.dataset.subject}` : base;
    mail.setAttribute("href", `${address}?subject=${encodeURIComponent(subject)}`);
    if (said) {
      said.textContent = chosen ? said.dataset.said.replace("{s}", subject) : "";
      if (chosen) answer(said);
    }
  };
  for (const button of buttons) {
    button.addEventListener("click", () => choose(button.getAttribute("aria-pressed") === "true" ? null : button));
  }
  box.setAttribute("data-pubblici-scelte", "");
}

document.querySelectorAll("[data-pubblici]").forEach(initAudiences);
document.querySelectorAll("[data-pubblici-situazioni]").forEach(initSituations);

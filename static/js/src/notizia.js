/**
 * «Notizia» — an article read well (ILE-7.2; the owner's mandate of 29 Nov 2026, §14 «Notizie»: intuitive navigation).
 * Two small helps, both progressive: the page without this module is the article, whole.
 *   - «Dans cet article»: a table of contents built from the body's intertitles (h2), two at least; the one being read is
 *     marked (aria-current="location"). Sticky beside the column from 80 rem, a closed disclosure on a phone.
 *   - «Copier le lien»: the address to the clipboard, the answer in a live region; the button stays hidden where the
 *     clipboard is not available.
 * Nothing is fetched, nothing is stored; no markup is injected (elements are created and given their text).
 * The reading progress is CSS only (animation-timeline: scroll()), inside @supports: nothing here.
 */
import { durationToken, easingToken, play } from "./motion.js";

// The answer to an action arrives (ILE-7.3, «feedback delle azioni»): a short lift through the gate, on a token's curve —
// the platform is enough here, no engine; nothing moves under reduced motion.
const answer = (element) =>
  play(element, [{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], {
    duration: durationToken("--motion-standard", 200),
    easing: easingToken("--ease-out-expo", "cubic-bezier(0.16, 1, 0.3, 1)"),
  });
const WIDE = "(min-width: 80rem)";

function indexOf(root) {
  const body = document.querySelector("[data-notizia-corpo]");
  if (!body) return;
  const titles = [...body.querySelectorAll("h2")];
  if (titles.length < 2) return;
  const list = root.querySelector("ol");
  const details = root.querySelector("details");
  const links = new Map();
  titles.forEach((title, n) => {
    if (!title.id) title.id = `intertitolo-${n + 1}`;
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `#${title.id}`;
    link.textContent = title.textContent;
    item.append(link);
    list.append(item);
    links.set(title, link);
    link.addEventListener("click", () => {
      if (!window.matchMedia(WIDE).matches) details.open = false;
    });
  });

  const wide = window.matchMedia(WIDE);
  details.open = wide.matches;
  wide.addEventListener("change", () => {
    details.open = wide.matches;
  });

  let current = null;
  const mark = (title) => {
    if (title === current) return;
    current = title;
    for (const [candidate, link] of links) {
      if (candidate === title) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  };
  if ("IntersectionObserver" in window) {
    const seen = new Set();
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) seen.add(entry.target);
          else seen.delete(entry.target);
        }
        const first = titles.find((title) => seen.has(title));
        if (first) mark(first);
      },
      { rootMargin: "0px 0px -65% 0px" },
    );
    titles.forEach((title) => observer.observe(title));
  }
  root.hidden = false;
}

function copy(button) {
  const status = document.querySelector("[data-notizia-esito]");
  if (!navigator.clipboard || !navigator.clipboard.writeText) return;
  button.hidden = false;
  let timer = 0;
  button.addEventListener("click", async () => {
    const address = location.origin + location.pathname;
    let said = button.dataset.copied;
    try {
      await navigator.clipboard.writeText(address);
    } catch (error) {
      said = button.dataset.failed;
    }
    if (status) {
      status.textContent = said;
      status.setAttribute("data-said", "");
      answer(status);
    }
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (status) {
        status.textContent = "";
        status.removeAttribute("data-said");
      }
    }, 4000);
  });
}

document.querySelectorAll("[data-notizia-indice]").forEach(indexOf);
document.querySelectorAll("[data-notizia-copia]").forEach(copy);

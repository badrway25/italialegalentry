// Orientation questionnaire — progressive enhancement only (ILE-7.2, lane «orienta»). Everything works without it:
// the step is a plain HTML form (post, redirect, a new page); the summary «Vos réponses» is server-drawn.
//
// What it adds, in order:
//  * the print button on the result (needs JS);
//  * the questionnaire's keyboard model: a step reached FROM the questionnaire puts the focus on the question (the
//    fieldset's legend), not back at the top of the document;
//  * ONE QUESTION AFTER THE OTHER WITHOUT LEAVING THE PAGE: the step's own form is posted with `fetch` to the form's
//    own action (same origin, its own fields and CSRF token, the header `HX-Request: true` — the answer the view
//    already gives for it: the fragment alone, or `HX-Redirect` when the questionnaire ends). The fragment is parsed
//    with DOMParser and its node replaces the old one — never innerHTML. The leaving question fades; the arriving one
//    is composed (ILE-7.3, the engine's door static/js/src/moto/pronto.js): its words come from the reading direction
//    on a spring (mirrored in Arabic; «Précédent» from the other side), its choices one after the other, then its
//    actions, and the answer just given takes its place in «Vos réponses».
//    On ANY failure — network, a status that is not 200, a response without the fragment — the form's normal
//    submission is made instead. The address never changes (one history entry per page load: Back leaves the
//    questionnaire as it does today); the page's title follows the question's number.
//  * `novalidate` on the step's form once the script runs, so that an answer refused (nothing chosen) is said by the
//    server in place, announced by its own role="alert"; without the script the browser's own check stays.
//  * «Vos réponses» stands open beside the question from 64 rem (a closed disclosure below).
// This is the one request the module makes: the form's own post. Nothing is stored. Nothing else is sent.

import { durationToken, easingToken, play, reducedMotion } from "./motion.js";
import { cascade, springTo, warmWhenIdle } from "./moto/pronto.js";

const STEP = "#orientation-step";
const FORM = "[data-wizard-form]";

const focusQuestion = (root) => {
  const target = (root || document).querySelector("#wizard-question");
  if (target) {
    target.focus({ preventScroll: false });
  }
};

// The questionnaire's own pages: its first page (/<lang>/orientation/) and its steps (…/session/<id>/).
const cameFromTheQuestionnaire = () => {
  if (!document.referrer) {
    return false;
  }
  try {
    const previous = new URL(document.referrer);
    const base = window.location.pathname.replace(/session\/.*$/, "");
    return previous.origin === window.location.origin
      && (previous.pathname === base || previous.pathname.startsWith(`${base}session/`));
  } catch {
    return false;
  }
};

document.querySelectorAll(".js-print").forEach((button) => {
  button.hidden = false;
  button.addEventListener("click", () => window.print());
});

if (document.querySelector(STEP) && cameFromTheQuestionnaire()) {
  focusQuestion(document);
}

// ---- «Vos réponses» open beside the question from 64 rem --------------------------------------------------------
const wide = typeof matchMedia === "function" ? matchMedia("(min-width: 64rem)") : null;
const seatAnswers = (root) => {
  if (!wide) return;
  (root || document).querySelectorAll(".wizard__answers--step").forEach((details) => {
    details.open = wide.matches;
  });
};
if (wide) {
  wide.addEventListener("change", () => seatAnswers(document));
}

// ---- the form: no native check, the server says what is wrong ---------------------------------------------------
const prepare = (root) => {
  (root || document).querySelectorAll(FORM).forEach((form) => {
    form.noValidate = true;
  });
  seatAnswers(root);
};
prepare(document);
if (document.querySelector(STEP)) warmWhenIdle();

// ---- in place ---------------------------------------------------------------------------------------------------
const sameOrigin = (url) => {
  try {
    return new URL(url, window.location.href).origin === window.location.origin;
  } catch {
    return false;
  }
};

const setBusy = (form, busy) => {
  const bar = form.querySelector(".wizard__actions");
  if (busy) {
    form.setAttribute("aria-busy", "true");
    if (bar) bar.setAttribute("aria-busy", "true");
  } else {
    form.removeAttribute("aria-busy");
    if (bar) bar.removeAttribute("aria-busy");
  }
  form.querySelectorAll("button").forEach((button) => {
    button.disabled = busy;
  });
};

const fade = (element, keyframes, token) => {
  const animation = play(element, keyframes, {
    duration: durationToken(token),
    easing: easingToken("--ease-enter"),
    fill: "both",
  });
  return animation ? animation.finished.catch(() => {}) : Promise.resolve();
};

// The question's number in the page's title: the first whole number equal to the old one becomes the new one —
// never a digit inside another number («Question 1» of a session whose reference holds a 1 stays intact).
const numberOfTitle = (title, from, to) => {
  let done = false;
  return title.replace(/[0-9]+/g, (digits) => {
    if (done || digits !== String(from)) return digits;
    done = true;
    return String(to);
  });
};

// The arriving question, composed: the words from the reading direction, the choices one after the other, the
// actions last; going forwards, the answer just given takes its place in «Vos réponses». Every piece is in its final
// state already: under reduced motion, or if a move cannot start, the question is simply there.
const arrive = (step, from, forwards) => {
  springTo(step.querySelector(".wizard__legend"), { opacity: [0, 1], transform: [`translateX(${from * 28}px)`, "none"] }, {
    bounce: 0.1,
    duration: 0.5,
  });
  const lift = { opacity: [0, 1], transform: ["translateY(12px)", "none"] };
  cascade(step.querySelectorAll(".wizard__help, .wizard__hint, .wizard__error"), lift, { duration: 0.34, delay: 0.05 });
  cascade(step.querySelectorAll(".wizard__choice"), lift, { duration: 0.38, gap: 0.045, delay: 0.08 });
  cascade(step.querySelectorAll(".wizard__actions"), lift, { duration: 0.34, delay: 0.2 });
  // the stepper: going forwards, the segment of the question just answered fills from the reading edge
  const done = [...step.querySelectorAll('.wizard__segment[data-state="done"]')].pop();
  if (forwards && done) {
    const rtl = document.documentElement.dir === "rtl";
    springTo(done, { clipPath: [rtl ? "inset(0 0 0 100%)" : "inset(0 100% 0 0)", "inset(0 0 0 0)"] }, { duration: 0.5 });
  }
  const given = [...step.querySelectorAll(".wizard__answers--step[open] .wizard__answers-item")].pop();
  if (forwards && given) {
    springTo(given, { opacity: [0, 1], transform: ["translateY(-10px)", "none"] }, { bounce: 0.12, duration: 0.44, delay: 0.1 });
  }
};

let sending = false;

// The form's normal submission, as without the script: `submit()` sends no submitter, so the pressed button's value
// (answer or back) travels as a hidden `action` field — the only thing this adds to the form's own fields.
const submitPlain = (form, submitter) => {
  if (submitter && submitter.name) {
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = submitter.name;
    field.value = submitter.value;
    form.appendChild(field);
  }
  form.noValidate = true;
  HTMLFormElement.prototype.submit.call(form);
};

document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || !form.matches(FORM)) return;
  event.preventDefault();
  if (sending) return;
  const submitter = event.submitter || null;
  const current = form.closest(STEP);
  if (!current || typeof fetch !== "function" || typeof DOMParser === "undefined") {
    submitPlain(form, submitter);
    return;
  }
  // «Précédent», and «Modifier» in «Vos réponses» (back to an earlier question): the question comes from the other side
  const back = Boolean(submitter && (submitter.value === "back" || submitter.name === "edit"));
  const body = new FormData(form, submitter);
  const action = form.getAttribute("action") || window.location.href;
  const fallback = () => {
    sending = false;
    setBusy(form, false);
    submitPlain(form, submitter);
  };
  if (!sameOrigin(action)) {
    fallback();
    return;
  }
  sending = true;
  setBusy(form, true);
  try {
    const response = await fetch(action, {
      method: "POST",
      body,
      credentials: "same-origin",
      headers: { "HX-Request": "true" },
    });
    if (response.status !== 200) throw new Error("status");
    const redirect = response.headers.get("HX-Redirect");
    if (redirect) {
      if (!sameOrigin(redirect)) throw new Error("origin");
      await response.text().catch(() => ""); // the answer is read to its end: the navigation aborts nothing
      window.location.assign(redirect);
      return; // the questionnaire ended: a real navigation, `sending` stays set
    }
    const parsed = new DOMParser().parseFromString(await response.text(), "text/html");
    const next = parsed.querySelector(STEP);
    if (!next) throw new Error("fragment");
    const fresh = document.importNode(next, true);
    const rtl = document.documentElement.dir === "rtl";
    const from = (rtl ? -1 : 1) * (back ? -1 : 1);
    const previousNumber = current.dataset.step;
    await fade(current, [{ opacity: 1 }, { opacity: 0 }], "--motion-fast");
    current.replaceWith(fresh);
    prepare(fresh);
    if (previousNumber && fresh.dataset.step) {
      document.title = numberOfTitle(document.title, previousNumber, fresh.dataset.step);
    }
    focusQuestion(fresh);
    sending = false;
    // the same question again is a refusal: nothing travels — only what the server says arrives
    const refused = Boolean(previousNumber) && fresh.dataset.step === previousNumber && !back;
    if (!reducedMotion()) {
      if (refused) springTo(fresh.querySelector(".wizard__error"), { opacity: [0, 1], transform: ["translateY(-6px)", "none"] }, { duration: 0.3 });
      else arrive(fresh, from, !back);
    }
  } catch {
    fallback();
  }
});

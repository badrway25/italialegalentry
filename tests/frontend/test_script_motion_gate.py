"""
The one motion gate of script (V5.4 plan §1.5 «Reduced motion, built as a state»; RTE-M2 fixes 2 and 3; W1-D).

`static/js/src/motion.js`'s `reducedMotion()` is the only place a script asks whether it may move: the person's
setting (`prefers-reduced-motion: reduce`) or the preview's flag `html.rm`. The CSS rule zeroes the duration
tokens, but the Web Animations API and a frame loop ignore every stylesheet — so script motion is held here, on
the sources (fast, offline):

* the gate reads the setting and the flag, and no other module under static/js/src/ reads the media query;
* no module calls `element.animate(` or `requestAnimationFrame` outside motion.js, and inside it each call sits
  in an exported helper that asks `reducedMotion()` before it — `play`, `nextFrame`, `afterPaint`, `tween`;
* Motion (motion.dev) is imported through motion.js only, and a module that animates with it consults the gate;
* no product script waits on `transitionend` / `animationend`: a 0 s transition never fires its event, so the
  wait would hang exactly under reduced motion. motion.js's `settled()` waits on the animations really running,
  raced with a timeout.

The browser half — the computed state under the emulated setting, the helpers run in a page — is
tests/frontend/test_reduced_motion_w1_d.py.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "static" / "js" / "src"
MOTION = SRC / "motion.js"
#: The helpers through which the rest of the code moves; each asks the gate first.
GATED_HELPERS = ("play", "nextFrame", "afterPaint", "tween")
EVENT_WAITS = re.compile(r"\b(?:on)?(?:transitionend|animationend|transitioncancel|animationcancel)\b", re.I)


def _strip_comments(source: str) -> str:
    """The code without its comments: block and line comments go, strings and template literals stay."""
    out, i, n = [], 0, len(source)
    while i < n:
        c = source[i]
        if c in "\"'`":
            j = i + 1
            while j < n and source[j] != c:
                j += 2 if source[j] == "\\" else 1
            out.append(source[i : j + 1])
            i = j + 1
        elif source.startswith("/*", i):
            end = source.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif source.startswith("//", i):
            end = source.find("\n", i)
            i = n if end < 0 else end
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _code(path: Path) -> str:
    return _strip_comments(path.read_text(encoding="utf-8"))


def _modules() -> list[Path]:
    found = sorted(SRC.rglob("*.js"))
    assert MOTION in found and len(found) > 1, "the layout of static/js/src moved and this test did not"
    return found


def _product_scripts() -> list[Path]:
    """Every script the product serves from source: static/js (not the bundles) and the apps' static trees."""
    found = [p for p in (ROOT / "static" / "js").rglob("*.js") if "dist" not in p.relative_to(ROOT).parts]
    found += list((ROOT / "apps").glob("*/static/**/*.js"))
    return sorted(found)


def _exported_functions(code: str) -> dict[str, str]:
    """`export function name(…) { body }` → {name: body}, the body matched brace by brace."""
    bodies: dict[str, str] = {}
    for match in re.finditer(r"export function (\w+)\s*\([^)]*\)\s*\{", code):
        depth, i = 1, match.end()
        while depth and i < len(code):
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        bodies[match.group(1)] = code[match.end() : i - 1]
    return bodies


def test_the_gate_reads_the_setting_and_the_preview_flag():
    code = _code(MOTION)
    assert 'const QUERY = "(prefers-reduced-motion: reduce)";' in code
    gate = _exported_functions(code)["reducedMotion"]
    assert "media.matches" in gate, "the gate reads the setting, live"
    assert 'classList.contains("rm")' in gate, "the gate reads the preview's flag html.rm"


def test_no_other_module_asks_the_media_query():
    for path in _modules():
        if path == MOTION:
            continue
        code = _code(path)
        assert "prefers-reduced-motion" not in code, f"{path.name}: ask reducedMotion() from motion.js — one gate"


def test_no_animate_or_frame_loop_outside_the_gate():
    for path in _modules():
        if path == MOTION:
            continue
        code = _code(path)
        for token in (".animate(", "requestAnimationFrame"):
            assert token not in code, f"{path.name}: {token} — use play() / nextFrame() / afterPaint() / tween()"


def test_inside_motion_js_every_animate_and_frame_call_asks_the_gate_first():
    code = _code(MOTION)
    bodies = _exported_functions(code)
    for name in GATED_HELPERS:
        assert name in bodies, f"motion.js no longer exports {name}()"
    covered = 0
    for name, body in bodies.items():
        hits = [i for i in (body.find(".animate("), body.find("requestAnimationFrame")) if i >= 0]
        if not hits:
            continue
        gate = body.find("reducedMotion()")
        assert 0 <= gate < min(hits), f"{name}(): ask reducedMotion() before it animates or waits on a frame"
        covered += body.count(".animate(") + body.count("requestAnimationFrame")
    total = code.count(".animate(") + code.count("requestAnimationFrame")
    assert covered == total, "an .animate( or a requestAnimationFrame sits outside an exported, gated helper"


ENGINE = SRC / "moto" / "engine.js"
LIBRARY_IMPORT = r"""from\s+["']motion(?:/[^"']*)?["']"""


def test_motion_is_imported_through_the_engine_only_and_its_animations_consult_the_gate():
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: «choose one main animation engine»; new free
    # frontend dependencies are authorised): the Motion library (motion 14.14.0, MIT) is back, imported by ONE module,
    # static/js/src/moto/engine.js, which asks the gate (`reducedMotion()` of motion.js) before `animate`, `inView` and
    # `scroll`; motion.js itself imports no library; a module that animates with the engine consults the gate too.
    importers = [p for p in _modules() if re.search(LIBRARY_IMPORT, _code(p))]
    assert importers == [ENGINE], [p.relative_to(SRC).as_posix() for p in importers]
    gate_lines = [line for line in _code(MOTION).splitlines() if line.lstrip().startswith("import")]
    assert not gate_lines, "motion.js imports nothing: the gate is library-free"
    engine = _code(ENGINE)
    assert re.search(r"""import\s*\{[^}]*reducedMotion[^}]*\}\s*from\s*["']\.\./motion\.js["']""", engine), (
        "the engine takes its gate from motion.js"
    )
    bodies = _exported_functions(engine)
    # RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: the engine reaches the interior pages as ONE
    # shared chunk). Was: animate, inView and scroll. Now: animate and scroll — `inView` and `stagger` left the engine,
    # because nothing called them and an exported function of a shared chunk is never shaken out (1.0 KB gzip on every
    # page that fetches it); each hand that remains still asks the gate first.
    assert {"animate", "scroll"} == set(bodies), sorted(bodies)
    for name in ("animate", "scroll"):
        body = bodies[name]
        library = re.search(r"motion(?:Animate|InView|Scroll)\(", body)
        assert library, f"engine {name}(): it calls the library"
        gate = body.find("reducedMotion()")
        assert 0 <= gate < library.start(), f"engine {name}(): ask reducedMotion() before the library moves anything"
    for path in _modules():
        code = _code(path)
        imported = re.search(r"""import\s*\{([^}]*)\}\s*from\s*["']\./(?:moto/engine|motion)\.js["']""", code)
        if path in (MOTION, ENGINE) or not imported:
            continue
        names = {name.split(" as ")[0].strip() for name in imported.group(1).split(",")}
        if names & {"animate", "scroll", "inView"}:
            assert "withMotion(" in code or "reducedMotion()" in code, (
                f"{path.name} animates with Motion and never asks the gate"
            )


def test_no_script_waits_on_a_transition_or_animation_event():
    scripts = _product_scripts()
    assert any(p.name == "main.js" for p in scripts) and any(p.name == "head.js" for p in scripts)
    for path in scripts:
        found = EVENT_WAITS.search(_code(path))
        assert not found, (
            f"{path.relative_to(ROOT).as_posix()}: {found.group(0)} — wait with motion.js's settled(), which has a timeout"
        )
    settled = _exported_functions(_code(MOTION))["settled"]
    assert "getAnimations(" in settled and "setTimeout(" in settled and "allSettled(" in settled


DOOR = SRC / "moto" / "pronto.js"


def test_the_engine_s_door_is_the_only_dynamic_way_to_it_and_never_opens_under_reduced_motion():
    """ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: «selective loading, dynamic imports … the reuse of
    bundles»). The interior tools reach the Motion engine through ONE module, static/js/src/moto/pronto.js: it alone
    writes `import("./engine.js")`; the home's hero is the only static importer; and the door asks the gate before it
    fetches, before it moves anything, and falls back to the gate's own `play()` while the engine has not arrived."""
    static_importers, dynamic_importers = [], []
    for path in _modules():
        code = _code(path)
        if re.search(r"""from\s*["'](?:\.{1,2}/moto|\.)/engine\.js["']""", code):  # a module of a subfolder too
            static_importers.append(path.relative_to(SRC).as_posix())
        if re.search(r"""import\(\s*["'][^"']*engine\.js["']\s*\)""", code):
            dynamic_importers.append(path.relative_to(SRC).as_posix())
    # RESTATED for ILE-7.7 (the owner's directive of 30 Nov 2026, §4 «animazioni Motion coordinate», §5 «sfrutta la
    # potenza della libreria Motion già integrata»). Was: the home's hero the only static importer. Now: the home's two
    # modules — the hero and «la chiarezza» (home/chiaro.js: the plate that glides between the statements) — both
    # bundled into the home's ONE entry, which already carries the engine: no page fetches it for this, and the
    # interior tools still reach it through the door alone (below)
    assert sorted(static_importers) == ["hero.js", "home/chiaro.js"], static_importers
    assert dynamic_importers == ["moto/pronto.js"], dynamic_importers
    door = _code(DOOR)
    assert re.search(r"""import\s*\{[^}]*reducedMotion[^}]*\}\s*from\s*["']\.\./motion\.js["']""", door)
    bodies = _exported_functions(door)
    assert {"warm", "warmWhenIdle", "halt", "springTo", "cascade", "glide"} == set(bodies), sorted(bodies)
    fetch = bodies["warm"]
    assert 0 <= fetch.find("reducedMotion()") < fetch.find("import("), (
        "the engine is never fetched under reduced motion"
    )
    assert bodies["warmWhenIdle"].lstrip().startswith("if (reducedMotion()"), "nor asked for"
    for name in ("springTo", "cascade", "glide"):
        assert bodies[name].lstrip().startswith("if (reducedMotion()"), f"{name}(): the gate first"
    spring = bodies["springTo"]
    assert "play(" in spring and "easingToken(" in spring, "without the engine the gate's own curve answers"
    assert "clear(element, names)" in spring and "clear(element, earlier.names)" in bodies["halt"], "a move is cleared"
    assert "removeProperty(" in door and 'removeAttribute("style")' in door, (
        "no style is left on a node, nor an empty attribute"
    )
    for banned in ("innerHTML", "localStorage", "sessionStorage", "fetch(", "document.cookie", "setInterval"):
        assert banned not in door, banned


def test_the_tools_move_through_the_door_and_ask_for_the_engine_when_idle():
    """The shared filter, the businesses' selection and the questionnaire take their springs from the door and ask for
    the engine once, on an idle moment; none of them imports the engine or the library itself."""
    for name in ("filtro.js", "aziende.js", "orienta.js"):
        code = _code(SRC / name)
        imported = re.search(r"""import\s*\{([^}]*)\}\s*from\s*["']\./moto/pronto\.js["']""", code)
        assert imported, name
        names = {part.strip() for part in imported.group(1).split(",")}
        assert "warmWhenIdle" in names and names & {"springTo", "glide", "cascade"}, (name, names)
        assert code.count("warmWhenIdle()") == 1, name
        assert "engine.js" not in code and not re.search(LIBRARY_IMPORT, code), name

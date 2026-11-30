"""
The committed bundle is not older than the sources it was built from.

`static/js/dist/` is versioned because the production host runs `collectstatic`, not Node: what
the browser receives has to be in the repository already. That makes a forgotten `npm run
build:js` invisible — the sources say one thing, the served file says another, and nothing in a
Django test suite notices, because nothing in it executes JavaScript.

This test compares modification times, which is crude and sufficient: a source saved after the
bundle was written is a bundle that needs rebuilding. Git does not preserve mtimes on checkout, so
on a fresh clone every file is "new" and the comparison is vacuous — which is why the second test
exists: it reads the bundle and checks that it contains what the shared module exports. A stale
bundle from before an export was added fails that one whatever the clock says.

The Motion library (motion.dev) left with W4-B (V5.4 plan §1.5 «Engine», §2.3, §3.6 item 2; DL54-101 item 4): its
last callers moved onto the platform — the Web Animations API through motion.js's gate — so the shared module exports
the gate and its helpers only, and neither the package files nor any bundle carry the library.
ILE-7.0 (the owner's corrective mandate of 29 Nov 2026) brought it back as ONE engine, static/js/src/moto/engine.js, carried
by home.js alone; the shared module still exports the gate only.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "static" / "js" / "src"
DIST = ROOT / "static" / "js" / "dist"


def _sources() -> list[Path]:
    found = list(SRC.rglob("*.js"))
    assert found, "no sources under static/js/src — the layout moved and this test did not"
    return found


def _inlined() -> set[str]:
    """The top-level modules scripts/build_frontend.mjs inlines into their one importer instead of bundling them."""
    script = (ROOT / "scripts" / "build_frontend.mjs").read_text(encoding="utf-8")
    listed = re.search(r"const INLINED = new Set\(\[([^\]]*)\]\)", script)
    assert listed, "scripts/build_frontend.mjs no longer declares INLINED"
    return set(re.findall(r'"([^"]+\.js)"', listed.group(1)))


def test_every_entry_point_has_a_bundle():
    inlined = _inlined()
    for entry in SRC.glob("*.js"):
        if entry.name in inlined:
            continue
        assert (DIST / entry.name).exists(), f"{entry.name} has no bundle: run `npm run build:js`"


def test_a_module_one_entry_imports_is_inlined_into_it_not_split():
    """W4-B (plan §2.6's request ratchet; W2-C1's A11Y_PERF item 5): nav.js lives inside shell.js and hero.js inside
    home.js — no stub of their own, no chunk of theirs fetched before `load` — and each has exactly one importer, the
    entry that carries it."""

    def imports(path: Path, name: str) -> bool:
        pattern = rf"""(?:from|import)\s*["']\./{re.escape(name)}["']"""
        return bool(re.search(pattern, path.read_text(encoding="utf-8")))

    importers = {name: [p.name for p in _sources() if imports(p, name)] for name in _inlined()}
    assert importers == {"nav.js": ["shell.js"], "hero.js": ["home.js"]}, importers
    assert not (DIST / "nav.js").exists() and not (DIST / "hero.js").exists(), "an inlined module has a stub of its own"
    assert "data-portico-architrave" in (DIST / "shell.js").read_text(encoding="utf-8"), "nav.js is not in shell.js"
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: the V5.4 hero score is gone, hero.js is entirely
    # new): the marker is an attribute name the new hero really reads, `data-finder-live`, not the old `[data-replay]`
    assert "data-finder-live" in (DIST / "home.js").read_text(encoding="utf-8"), "hero.js is not in home.js"
    assert "[data-replay]" not in (DIST / "home.js").read_text(encoding="utf-8"), "the old hero score is gone"


def test_no_source_is_newer_than_its_bundle():
    newest_source = max(p.stat().st_mtime for p in _sources())
    for bundle in DIST.glob("*.js"):
        assert bundle.stat().st_mtime >= newest_source - 1, (
            f"{bundle.name} is older than a source file: run `npm run build:js` and commit the result"
        )


def test_the_motion_bundle_carries_what_the_shared_module_exports():
    """
    Reads the OUTPUT, not the clock. The shared module exports the gate and its helpers; a bundle built before one of
    them was added or renamed does not export it.
    """
    source = (SRC / "motion.js").read_text(encoding="utf-8")
    # With code splitting the entry is a re-export and the helpers live in a shared chunk; what the browser receives is
    # both, so both are read.
    entry = (DIST / "motion.js").read_text(encoding="utf-8")
    bundle = entry + "".join(chunk.read_text(encoding="utf-8") for chunk in sorted((DIST / "chunks").glob("*.js")))

    helpers = set(re.findall(r"^export function (\w+)", source, re.M))
    assert {
        "reducedMotion",
        "withMotion",
        "play",
        "nextFrame",
        "afterPaint",
        "tween",
        "settled",
        "durationToken",
    } <= helpers
    # Minified names survive for exports: esbuild keeps the export surface intact.
    exports = re.search(r"export\{([^}]*)\}", entry)
    assert exports, "no export statement in the bundle — is it still an ES module?"
    exported = {name.split(" as ")[-1].strip() for name in exports.group(1).split(",")}
    for name in helpers:
        assert name in exported, f"{name} missing from the built bundle"

    # The one media query every animation must ask about.
    assert "prefers-reduced-motion" in bundle


def test_the_motion_library_lives_in_one_engine_one_package_pin_and_one_bundle():
    """
    RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: «choose one main animation engine», new free
    frontend dependencies authorised; W4-B had removed the library on 16 Oct 2026): the library is back, held at least as
    strongly as it was held out — only static/js/src/moto/engine.js imports it, the shared module re-exports none of its
    functions, the package files pin `motion` 14.14.0 (and its parts), and of the output files ONLY static/js/dist/home.js
    carries its code (recognised by an identifier only the library writes): no shared chunk, no other bundle.

    RESTATED for ILE-7.3 (the owner's directive of 29 Nov 2026, 21:28: «I do not want Motion to stay limited to the home
    only to avoid one more HTTP request. Evaluate selective loading, dynamic imports, caching, code splitting and the
    reuse of bundles.»). Was: home.js alone carries the library. Now: ONE chunk carries it — never an entry, never two
    files — and exactly two files lead to it: the home's bundle, statically, and the stub of the door's dynamic import
    (static/js/src/moto/pronto.js). Held as strongly as before: one importer of the package, one carrier, two named ways in.
    """
    importers = [
        p.relative_to(ROOT).as_posix()
        for p in _sources()
        if re.search(r"""from\s*["']motion(?:/[^"']*)?["']|import\(\s*["']motion""", p.read_text(encoding="utf-8"))
    ]
    assert importers == ["static/js/src/moto/engine.js"], importers
    entry = (DIST / "motion.js").read_text(encoding="utf-8")
    exported = {name.split(" as ")[-1].strip() for name in re.search(r"export\{([^}]*)\}", entry).group(1).split(",")}
    assert not exported & {
        "animate",
        "scroll",
        "inView",
        "stagger",
        "spring",
        "hover",
        "press",
        "SPRING_SOFT",
        "SPRING_SNAPPY",
    }, exported

    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert package.get("devDependencies", {}).get("motion") == "14.14.0", "package.json pins motion 14.14.0"
    assert "motion" not in package.get("dependencies", {}), "the library is bundled by esbuild, never a runtime install"
    lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))
    pinned = {name.split("node_modules/")[-1] for name in lock.get("packages", {})}
    assert {"motion", "motion-dom", "motion-utils"} <= pinned, "package-lock.json pins the library and its parts"
    assert lock["packages"]["node_modules/motion"]["version"] == "14.14.0"

    outputs = [*DIST.glob("*.js"), *(DIST / "chunks").glob("*.js")]
    assert outputs, "no bundle under static/js/dist"
    carriers = set()
    for bundle in outputs:
        code = bundle.read_text(encoding="utf-8")
        if "resolveKeyframes" in code:
            carriers.add(bundle.relative_to(DIST).as_posix())
    assert len(carriers) == 1, f"ONE file carries the library's code, found in {sorted(carriers)}"
    (carrier,) = carriers
    assert re.fullmatch(r"chunks/chunk-[A-Z0-9]{8}\.js", carrier), (
        f"the library is a shared chunk, never an entry: {carrier}"
    )
    for bundle in outputs:
        code = bundle.read_text(encoding="utf-8")
        for signature in ("staggerChildren", "spring-duration-limit", "value-not-animatable", "transformPerspective"):
            assert signature not in code or bundle.relative_to(DIST).as_posix() == carrier, (
                f"{bundle.name} carries the Motion library ({signature})"
            )
    name = carrier.rsplit("/", 1)[-1]
    ways = sorted(
        b.relative_to(DIST).as_posix() for b in outputs if name in b.read_text(encoding="utf-8") and b.name != name
    )
    assert len(ways) == 2 and ways[1] == "home.js" and re.fullmatch(r"chunks/engine-[A-Z0-9]{8}\.js", ways[0]), ways
    # the stub is reached by the door alone: one chunk names it, and that chunk is the one that asks on an idle moment
    stub = ways[0].rsplit("/", 1)[-1]
    doors = [b for b in outputs if stub in b.read_text(encoding="utf-8")]
    assert len(doors) == 1 and "requestIdleCallback" in doors[0].read_text(encoding="utf-8"), [b.name for b in doors]
    # and no file is left behind by an earlier build: every chunk is reached from an entry
    reached, todo = set(), list(DIST.glob("*.js"))
    while todo:
        current = todo.pop()
        if current in reached:
            continue
        reached.add(current)
        todo += [
            DIST / "chunks" / n
            for n in re.findall(r"[A-Za-z0-9_-]+-[A-Z0-9]{8}\.js", current.read_text(encoding="utf-8"))
        ]
    orphans = sorted(b.name for b in (DIST / "chunks").glob("*.js") if b not in reached)
    assert not orphans, f"chunks no entry reaches (an earlier build's): {orphans}"

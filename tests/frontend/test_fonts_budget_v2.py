"""
Typography V2 — the font budget (v524-t; TYPOGRAPHY_V2 §4.6–§4.7; FINAL_DELIVERY_V2 R4 g, §3.1).

The shipped set and each file under its ceiling; Readex Pro in Vazirmatn's place, with its licence; the record
(docs/design-v5/FONTS_V5.md) in step with the files — the bytes and hashes are held by
tests/frontend/test_v5_tokens.py::test_fonts_v5_md_records_every_shipped_face_with_its_bytes_and_hash; the per-page
fetched bytes by the two browser tests (tests/frontend/test_browser.py::test_fonts_are_self_hosted_and_loaded,
tests/i18n/test_rtl_browser.py::test_arabic_typefaces_are_applied_and_loaded). Every ceiling is UNDER the figure of
the previous system (set 77 240 B; a Latin public page 20 956–30 916 B; an Arabic one 53 184–63 144 B): a ceiling is
never raised (V5.20; FINAL_DELIVERY_V2 R4 — CLOSING ratchets each to its measure).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "static" / "fonts"
FONTS_CSS = ROOT / "static" / "css" / "v5" / "fonts.css"
FONTS_DOC = ROOT / "docs" / "design-v5" / "FONTS_V5.md"

pytestmark = pytest.mark.compliance

#: Per-file ceilings (TYPOGRAPHY_V2 §4.7): variable sans ≤ 22 KB, italic ≤ 15 KB, Arabic ≤ 18 KB, the two mono files
#: ≤ 10 KB together, the wordmark ≤ 2 KB; the set ≤ 62 000 B (61 140 measured).
#: CLOSING (FINAL_DELIVERY_V2 §3.9 c; V5.20, a ratchet): the values below recorded at their measure on v524-closing — only down.
FILE_CEILINGS = {
    "v5-host-grotesk-var-400-700.woff2": 19_208,
    "v5-host-grotesk-400-italic.woff2": 14_096,
    "v5-readex-pro-var-400-700-arabic.woff2": 16_128,
    "v5-ile-wordmark-600.woff2": 1_748,
}
MONO_FILES = ("v5-ile-mono-400.woff2", "v5-ile-mono-400-ext.woff2")
#: CLOSING (FINAL_DELIVERY_V2 §3.9 c; V5.20, a ratchet): the values below recorded at their measure on v524-closing — only down.
SET_CEILING = 61_140
#: RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: «Abbandona il linguaggio dominante introdotto con
#: "la targa sul palazzo"» — the systematic serif goes): «ILE Serif» (v5-ile-serif-400.woff2, 18 732 B, home only) is
#: deleted and the display role is «Plus Jakarta Sans», ONE static weight 600, the publisher's own Latin subset copied
#: unmodified from @fontsource/plus-jakarta-sans 5.3.0 (12 188 B; docs/design-v5/FONTS_V5.md §1). The six files above,
#: every per-file ceiling and the six-file SET_CEILING stay as they were; the seventh file is held apart, at its measure,
#: only down; it is licensed (OFL-PlusJakartaSans.txt, no Reserved Font Name), read by every PUBLIC Latin page's h1 and h2,
#: preloaded there, and never fetched on an Arabic page or in the console
#: (test_the_display_face_is_the_seventh_file_licensed_public_latin_never_arabic below).
DISPLAY = "v5-jakarta-600.woff2"
DISPLAY_CEILING = 12_188
DISPLAY_SHA256 = "8872bb5c9111df9bd3162c2394aee6354d782b13408a4dd5bbf65c48207206e6"
#: Per-page encoded bytes the browser fetches: Latin public, Latin console, Arabic public, Arabic console — the
#: TYPOGRAPHY_V2 §4.7 letters 22 000 · 24 000 · 38 000 · 40 000. CLOSING (FINAL_DELIVERY_V2 §3.9 c; V5.20, a ratchet —
#: the review's minor): measured in Chromium on v524-closing (headless; the woff2 resources' encoded bytes, as the two
#: browser tests read them) and recorded at the measure, only down: a public page fetches Host Grotesk and the wordmark,
#: an Arabic one Readex Pro too, a console page the mono as well. These are the SHARED figures: ILE-7.0 adds the display
#: file on top of the Latin public figure only (LATIN_PUBLIC_CEILING below).
PAGE_CEILINGS = {"latin_public": 20_956, "latin_console": 23_644, "arabic_public": 37_084, "arabic_console": 39_772}
#: RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026): EVERY Latin public page (the home included —
#: it has no file of its own any more, 6 544 B lighter than with the serif) fetches the display file, so its ceiling is
#: the shared Latin figure plus the display file: 20 956 + 12 188 = 33 144 (test_browser.py holds it)
LATIN_PUBLIC_CEILING = PAGE_CEILINGS["latin_public"] + DISPLAY_CEILING


#: RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: the serif leaves, the display role is a
#: contemporary sans): the font budget stays ROUTE-AWARE (docs/design-v5/FONTS_V5.md §1 bis, «Route-aware font budget
#: (ILE-7.0, 29 Nov 2026)») — two separate invariants and never one sum: the SHARED set (the six files every route may
#: fetch) under SET_CEILING with each per-file ceiling unchanged, and the display file under its own ceiling for Latin
#: public pages only. Per route: a Latin public page at the shared figure plus the display file, a Latin console page and
#: every Arabic page at the shared figures, never the display file.
SHARED_FILES = (*FILE_CEILINGS, *MONO_FILES)
DISPLAY_ONLY_FILES = {DISPLAY: DISPLAY_CEILING}
ROUTE_CEILINGS = {
    "latin_public": LATIN_PUBLIC_CEILING,  # /fr/ /it/ /en/ and every other Latin public page: shared + the display file
    "latin_console": PAGE_CEILINGS["latin_console"],  # the console keeps Host Grotesk: never the display file
    "arabic_public": PAGE_CEILINGS["arabic_public"],  # every Arabic page, the home included: never the display file
}


def test_the_font_budget_is_route_aware_never_one_sum():
    """RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: «Abbandona il linguaggio dominante …» — the
    serif is replaced by one contemporary display weight; stronger, the budget is still two invariants and never one sum):
    the shared set's ceiling and every per-file ceiling are the CLOSING figures, unchanged; the display file is the one
    extra file, under its own ceiling; no ceiling of the shared set, of a page or of the record covers the shared set and
    the display file together; a Latin public page's route ceiling is exactly the shared Latin figure plus the display
    file (33 144), and no other route's ceiling moved."""
    assert SET_CEILING == 61_140 and FILE_CEILINGS == {
        "v5-host-grotesk-var-400-700.woff2": 19_208,
        "v5-host-grotesk-400-italic.woff2": 14_096,
        "v5-readex-pro-var-400-700-arabic.woff2": 16_128,
        "v5-ile-wordmark-600.woff2": 1_748,
    }
    assert DISPLAY_ONLY_FILES == {"v5-jakarta-600.woff2": 12_188} and DISPLAY not in SHARED_FILES
    assert PAGE_CEILINGS == {
        "latin_public": 20_956,
        "latin_console": 23_644,
        "arabic_public": 37_084,
        "arabic_console": 39_772,
    }
    assert ROUTE_CEILINGS["latin_public"] == 33_144 == PAGE_CEILINGS["latin_public"] + DISPLAY_CEILING
    assert max(ROUTE_CEILINGS.values()) < SET_CEILING, "a route fetches a part of the set, never the whole"
    combined = SET_CEILING + DISPLAY_CEILING
    doc = FONTS_DOC.read_text(encoding="utf-8")
    assert f"{combined:,}".replace(",", " ") not in doc and str(combined) not in doc, (
        "no sum of the shared set and the display file"
    )
    section = doc[doc.index("## 1 bis. Route-aware font budget (ILE-7.0, 29 Nov 2026)") : doc.index("## 2. ")]
    assert "ILE Serif" not in section, "the serif is gone from the budget"
    for figure in ("61 140", "12 188", "33 144", "20 956", "37 084", "39 772", "23 644"):
        assert figure in section, figure
    for words in ("never normalised", "never one sum", "Latin public pages ONLY"):
        assert words in section, words


def test_the_page_ceilings_stand_under_the_letters_of_typography_v2():
    assert PAGE_CEILINGS["latin_public"] <= 22_000 and PAGE_CEILINGS["latin_console"] <= 24_000
    assert PAGE_CEILINGS["arabic_public"] <= 38_000 and PAGE_CEILINGS["arabic_console"] <= 40_000
    # RESTATED for ILE-7.0 (above): a Latin public page's own ceiling is the shared Latin figure plus the display file
    assert LATIN_PUBLIC_CEILING == PAGE_CEILINGS["latin_public"] + DISPLAY_CEILING == 33_144


def test_the_shipped_set_is_six_files_under_62_kb_and_each_file_under_its_ceiling():
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026): the disk holds the six files AND the display
    # face — exactly those seven (the serif's file is gone); the six keep every ceiling and SET_CEILING; the display
    # file has its own ceiling at its measure (DISPLAY above)
    files = {p.name: p.stat().st_size for p in FONTS.glob("*.woff2")}
    six = set(FILE_CEILINGS) | set(MONO_FILES)
    assert set(files) == six | {DISPLAY}, sorted(files)
    assert not list(FONTS.glob("*serif*")), "no serif file is left"
    for name, ceiling in FILE_CEILINGS.items():
        assert files[name] <= ceiling, (name, files[name], ceiling)
    assert sum(files[name] for name in MONO_FILES) <= 9_960
    assert sum(files[name] for name in six) <= SET_CEILING, sum(files[name] for name in six)
    assert files[DISPLAY] <= DISPLAY_CEILING, (DISPLAY, files[DISPLAY], DISPLAY_CEILING)


def _uncommented(path: Path) -> str:
    return re.sub(
        r"/\*.*?\*/|\{% comment %\}.*?\{% endcomment %\}|\{#.*?#\}", "", path.read_text(encoding="utf-8"), flags=re.S
    )


def test_the_display_face_is_the_seventh_file_licensed_public_latin_never_arabic():
    """RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: a contemporary display typeface instead of the
    systematic serif; the seventh file's conditions, held at least as strongly): its OFL text travels with it and declares
    no Reserved Font Name, so the family keeps its name; one @font-face (600, swap, the Latin range, the publisher's file
    unmodified); the role token is --f-display, Readex Pro on an Arabic run and Host Grotesk for a Latin run inside it, so an
    Arabic page never fetches the file; its consumers are named (base.css for every public h1 and h2, never the console);
    base.html preloads it in the public block and never on a right-to-left page; FONTS_V5.md records its bytes and hash."""
    text = (FONTS / "licenses" / "OFL-PlusJakartaSans.txt").read_bytes()
    assert b"\r" not in text, "LF line ends"
    assert not (FONTS / "licenses" / "OFL-SourceSerif4.txt").exists()
    text = text.decode("utf-8")
    assert "Copyright 2020 The Plus Jakarta Sans Project Authors (https://github.com/tokotype/PlusJakartaSans)" in text
    assert "SIL OPEN FONT LICENSE Version 1.1" in text
    assert not re.search(r"with Reserved Font Names?\s+[\"'“]", text), "the licence file declares no Reserved Font Name"
    data = (FONTS / DISPLAY).read_bytes()
    assert hashlib.sha256(data).hexdigest() == DISPLAY_SHA256, "the publisher's own subset, copied unmodified"
    css = re.sub(r"/\*.*?\*/", "", FONTS_CSS.read_text(encoding="utf-8"), flags=re.S)
    faces = re.findall(r'@font-face\s*\{[^}]*font-family:\s*"Plus Jakarta Sans";[^}]*\}', css)
    assert len(faces) == 1, faces
    face = faces[0]
    assert f'url("../../fonts/{DISPLAY}")' in face and "font-weight: 600;" in face and "font-display: swap" in face
    assert "unicode-range: U+0000-00FF" in face and "U+0600" not in face, "Latin only"
    assert "ILE Serif" not in css, "no serif face is left"
    for name in ("ILE Display Fallback", "ILE Display Fallback Arial"):
        fallback = re.search(r'@font-face\s*\{[^}]*font-family:\s*"' + name + r'";[^}]*\}', css)
        assert fallback and "local(" in fallback.group(0) and "url(" not in fallback.group(0), name
    tokens = _uncommented(ROOT / "static" / "css" / "v5" / "tokens.css")
    assert re.search(r'--f-display-lat:\s*"Plus Jakarta Sans",', tokens) and re.search(
        r"--f-display:\s*var\(--f-display-lat\);", tokens
    )
    assert not re.search(r"--f-inst-lat|--f-display-inst", tokens), "the serif's tokens are gone"
    assert re.search(r":root:lang\(ar\), :lang\(ar\) \{[^}]*--f-display: var\(--f-sans-ar\);", tokens), (
        "Readex Pro in Arabic"
    )
    assert re.search(r'\[lang="en"\]\) \{[^}]*--f-display: var\(--f-sans-lat\);', tokens), (
        "a Latin run takes Host Grotesk back"
    )
    consumers = set()
    sheets = [p for p in (ROOT / "static" / "css").rglob("*.css") if "dist" not in p.parts]
    sheets += list((ROOT / "apps").glob("*/static/**/*.css"))
    for sheet in sheets:
        source = _uncommented(sheet)
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", source):
            if re.search(r"var\(--f-display\)|Plus Jakarta", body) and not selector.strip().startswith(
                ("@font-face", ":root", ":where(:root", "body")
            ):
                consumers.add(sheet.relative_to(ROOT).as_posix())
    # ILE-7.1 (the cooperation page): a PUBLIC page's own sheet may read the role too — never a console sheet
    assert consumers == {
        "static/css/v5/base.css",
        "static/css/v5/_home-a.css",
        "apps/pages/static/pages/css/hero-brand.css",
        "apps/pages/static/pages/css/cooperazione.css",
    }, consumers
    assert not [sheet for sheet in consumers if "/portal/" in sheet or "/console" in sheet], (
        "the console never reads it"
    )
    base = _uncommented(ROOT / "static" / "css" / "v5" / "base.css")
    assert re.search(r":where\(body:not\(\.console\)\) :is\(h1, h2\) \{ font-family: var\(--f-display\); \}", base), (
        "the console keeps Host Grotesk"
    )
    layout = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
    start = layout.index("{% block reveal_sheet %}")
    block = layout[start : layout.index("{% endblock %}", start)]
    assert "{% if not site.is_rtl %}" in block and "fonts/v5-jakarta-600.woff2" in block, (
        "public pages only, never right-to-left"
    )
    assert layout.count("v5-jakarta-600") == 1
    for template in (ROOT / "templates").rglob("*.html"):
        assert "ile-serif" not in template.read_text(encoding="utf-8"), f"{template}: no serif is left"
    # held in what the browser loads too: of the built bundles main.css declares the face and the role; the pages and
    # hero-brand bundles only read the role
    dist = ROOT / "static" / "css" / "dist"
    carriers = {
        p.relative_to(dist).as_posix()
        for p in dist.rglob("*.css")
        if re.search(r"Plus Jakarta Sans|--f-display\b", p.read_text(encoding="utf-8"))
    }
    assert carriers == {
        "main.css",
        "pages/css/pages.css",
        "pages/css/hero-brand.css",
        "pages/css/cooperazione.css",  # ILE-7.1: the cooperation page's own sheet (a public page)
    }, carriers
    assert not [
        p
        for p in dist.rglob("*.css")
        if re.search(r"ILE Serif|--f-display-inst|--f-inst-lat", p.read_text(encoding="utf-8"))
    ]
    doc = FONTS_DOC.read_text(encoding="utf-8")
    assert DISPLAY_SHA256 in doc and f"{len(data):,}".replace(",", " ") in doc
    assert (
        "OFL-PlusJakartaSans.txt" in doc
        and "OFL-SourceSerif4.txt" not in doc.split("## 3. Licences")[1].split("## 4.")[0]
    )


def test_readex_pro_replaced_vazirmatn_with_its_licence():
    """TYPOGRAPHY_V2 §3 (the companion measured against Host Grotesk: content area 1.25 em, tooth 88 %, alef 106 %,
    half the bytes); the OFL text travels with the file; its Reserved Font Name is never used; no Vazirmatn file,
    licence, face or stack is left in the product's sources."""
    assert not list(FONTS.glob("*vazirmatn*")) and not (FONTS / "licenses" / "OFL-Vazirmatn.txt").exists()
    licences = {p.name for p in (FONTS / "licenses").glob("*.txt")}
    # RESTATED for ILE-7.0 (the owner's corrective mandate of 29 Nov 2026: the serif leaves, a contemporary display face
    # comes): the display face's OFL text replaces the serif's — the set of licences is exact, one per family, no Vazirmatn
    assert licences == {
        "OFL-HostGrotesk.txt",
        "OFL-Newsreader.txt",
        "OFL-IBMPlexMono.txt",
        "OFL-ReadexPro.txt",
        "OFL-PlusJakartaSans.txt",
    }
    text = (FONTS / "licenses" / "OFL-ReadexPro.txt").read_bytes()
    assert b"\r" not in text, "LF line ends"
    text = text.decode("utf-8")
    assert "The Readex Pro Project Authors" in text and "SIL OPEN FONT LICENSE Version 1.1" in text
    assert "RevReading Lexend" in text, "the Reserved Font Name is declared in the licence and never used by the file"
    css = re.sub(r"/\*.*?\*/", "", FONTS_CSS.read_text(encoding="utf-8"), flags=re.S)
    face = re.search(r'@font-face\s*\{[^}]*font-family:\s*"Readex Pro";[^}]*\}', css)
    assert face, "no Readex Pro face"
    assert "font-weight: 400 700" in face.group(0) and "font-display: swap" in face.group(0)
    assert 'url("../../fonts/v5-readex-pro-var-400-700-arabic.woff2")' in face.group(0)
    assert "U+0020, U+00A0, U+0600-06FF" in face.group(0), "the file's own spaces, then the Arabic blocks"
    assert "Vazirmatn" not in css
    for source in (
        ROOT / "static" / "css" / "v5" / "tokens.css",
        ROOT / "templates" / "base.html",
        ROOT / "templates" / "errors" / "standalone.html",
    ):
        assert "azirmatn" not in re.sub(
            r"/\*.*?\*/|\{% comment %\}.*?\{% endcomment %\}", "", source.read_text(encoding="utf-8"), flags=re.S
        ), source


#: WOFF2's known-table index (the specification's table of 63 tags; 63 = an arbitrary tag follows).
_WOFF2_TAGS = (
    "cmap head hhea hmtx maxp name OS/2 post cvt  fpgm glyf loca prep CFF  VORG EBDT EBLC gasp hdmx kern LTSH PCLT VDMX "
    "vhea vmtx BASE GDEF GPOS GSUB EBSC JSTF MATH CBDT CBLC COLR CPAL SVG  sbix acnt avar bdat bloc bsln cvar fdsc feat "
    "fmtx fvar gvar hsty just lcar mort morx opbd prop trak Zapf Silf Glat Gloc Feat Sill"
)
_WOFF2_KNOWN = [
    _WOFF2_TAGS[i : i + 5].rstrip() if i + 5 <= len(_WOFF2_TAGS) else _WOFF2_TAGS[i:] for i in range(0, 63 * 5, 5)
]


def _woff2_tables(data: bytes) -> tuple[str, int, list[str]]:
    """(flavor, numTables, table tags) of a WOFF2 file, read from its header and table directory — no decompression:
    the directory's tags, flags and Base128 lengths precede the brotli stream."""
    assert data[:4] == b"wOF2", "not a WOFF2 file"
    flavor = {"00010000": "TrueType", "4f54544f": "CFF"}.get(data[4:8].hex(), data[4:8].hex())
    num_tables = int.from_bytes(data[12:14], "big")
    offset = 48

    def base128() -> int:
        nonlocal offset
        value = 0
        for _ in range(5):
            byte = data[offset]
            offset += 1
            value = (value << 7) | (byte & 0x7F)
            if not byte & 0x80:
                return value
        raise AssertionError("UIntBase128 longer than five bytes")

    tags = []
    for _ in range(num_tables):
        flags = data[offset]
        offset += 1
        index = flags & 0x3F
        if index == 63:
            tag = data[offset : offset + 4].decode("latin-1")
            offset += 4
        else:
            tag = _WOFF2_KNOWN[index]
        transform = (flags >> 6) & 3
        base128()  # origLength
        if (tag in ("glyf", "loca") and transform == 0) or (tag not in ("glyf", "loca") and transform != 0):
            base128()  # transformLength
        tags.append(tag.rstrip())
    return flavor, num_tables, tags


def test_the_woff2_is_a_variable_shaped_unhinted_subset():
    """What the file's own directory says (the project's test venv carries neither fontTools nor brotli, so the cmap,
    name and axis facts — the Arabic blocks and the two spaces only, never the digits or the Latin; «Readex Pro»,
    1.205; wght 400–700 — are the build tool's guards, `build_v5_fonts.py` READEX, pinned here by the file's SHA-256 that
    FONTS_V5 §1 records and test_v5_tokens.py checks): a TrueType-flavoured WOFF2 with the variation table (fvar: one
    file for 400–700), the shaping tables (GSUB for init/medi/fina/rlig, GPOS for mark/mkmk), the cmap, the name — and
    no hinting program (fpgm, prep, cvt: `hinting = False`)."""
    data = (FONTS / "v5-readex-pro-var-400-700-arabic.woff2").read_bytes()
    flavor, num_tables, tags = _woff2_tables(data)
    assert flavor == "TrueType" and num_tables == len(tags), (flavor, num_tables, len(tags))
    for required in ("fvar", "gvar", "GSUB", "GPOS", "GDEF", "cmap", "name", "glyf", "loca", "OS/2", "hhea", "hmtx"):
        assert required in tags, (required, tags)
    for hinting in ("fpgm", "prep", "cvt"):
        assert hinting not in tags, (hinting, tags)
    assert "STAT" in tags or "fvar" in tags
    digest = hashlib.sha256(data).hexdigest()
    assert digest in FONTS_DOC.read_text(encoding="utf-8"), "the file is not the one FONTS_V5 §1 records"
    # the same directory facts for the Latin variable face: one build discipline for both scripts
    _flavor, _n, host = _woff2_tables((FONTS / "v5-host-grotesk-var-400-700.woff2").read_bytes())
    assert "fvar" in host and "fpgm" not in host


def test_fonts_v5_md_states_the_ceilings_and_the_metric_fallback_of_readex_pro():
    """The record names the new face, the ceilings of §4.7 and the recomputed ILE Arabic Fallback; the SHA-256 of the
    Readex Pro file in §1 is the file's (the full table is test_v5_tokens.py's)."""
    doc = FONTS_DOC.read_text(encoding="utf-8")
    assert "Readex Pro" in doc and "OFL-ReadexPro.txt" in doc
    digest = hashlib.sha256((FONTS / "v5-readex-pro-var-400-700-arabic.woff2").read_bytes()).hexdigest()
    assert digest in doc
    for figure in ("62 000", "22 000", "24 000", "38 000", "40 000"):
        assert figure in doc, figure
    css = FONTS_CSS.read_text(encoding="utf-8")
    fallback = re.search(
        r'font-family: "ILE Arabic Fallback";[^}]*size-adjust: ([0-9.]+)%;[^}]*ascent-override: ([0-9.]+)%;[^}]*descent-override: ([0-9.]+)%',
        css,
    )
    assert fallback
    for value in fallback.groups():
        assert f"{value} %" in doc or f"{value}%" in doc, value

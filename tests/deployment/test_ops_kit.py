"""
deploy/ops holds the operations kit the owner runs himself on the production server (ILE-OPS-01). Nobody who writes
it can reach that server, so what can be proved is proved here, from the scripts' text and from their behaviour
under a local bash, without a database:

* every script parses (`bash -n`), is strict (`set -euo pipefail`), has a usage header and LF endings, and answers
  `--help` without root;
* nothing changes without `--apply`: every command that changes something is behind the guard (`ile_do`,
  `ile_write_file`, or a function named `apply_*` that is itself only called through `ile_do`), ILE_APPLY is set by
  the `--apply` option alone, and the guard really prints instead of running;
* scope: every absolute path a script names is Italy Legal Entry's, the shared files it names are only read, and
  the only units it names are ILE's (plus the ordering targets of the runbook's units);
* never: a restart or reload of nginx or PostgreSQL, `rm -rf /`, a wildcard start of timers, `set -x`, the TLS keys
  of the server in an archive, a secret printed;
* the timers are the runbook's (step 10), job by job, and the units keep the runbook's sandbox;
* DATABASE_URL is read without its password, and the verify-full rewrite changes one line only;
* the README names every script.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OPS = ROOT / "deploy" / "ops"
README = (OPS / "README.md").read_text(encoding="utf-8")
RUNBOOK = (ROOT / "docs" / "deployment" / "PRODUCTION_DEPLOYMENT_RUNBOOK.md").read_text(encoding="utf-8")

LIB = "ile-ops-lib.sh"
READ_ONLY = {"ile-ops-inventory.sh", "ile-ops-logs.sh", "ile-ops-monitor.sh"}
MUTATING_SCRIPTS = {
    "ile-ops-timers.sh",
    "ile-ops-backup.sh",
    "ile-ops-restore-drill.sh",
    "ile-ops-mail.sh",
    "ile-ops-retention.sh",
    "ile-ops-pgtls.sh",
}
SCRIPTS = sorted(READ_ONLY | MUTATING_SCRIPTS)
ALL_FILES = [*SCRIPTS, LIB]

#: The lib's guard functions: their bodies are the guard, or remove only what ile_mktemp_dir made.
GUARD_FUNCTIONS = {"ile_do", "ile_write_file", "ile_tmp_rm"}

#: Commands that change the server. A line holding one must run it through the guard. Matched on the line with
#: its quoted strings replaced by Q (a message's «install JOB» or «<path>» is not a command), a command word only
#: where a command starts.
MUTATING_SHELL = re.compile(
    r"""
      \bsystemctl\s+(?:enable|disable|start|stop|restart|reload|daemon-reload|reset-failed|mask|unmask|kill|edit|set-property)\b
    | (?:^|[;&|({]|\$\(|\b(?:then|do|else|exec|ile_do|-exec)\b)\s*(?:\w+=\S*\s+)*
      (?:rm|mv|cp|install|chmod|chown|mkdir|rmdir|touch|ln|tee|truncate|dd|createdb|dropdb|pg_restore)\s
    | \bsed\s+-i
    | \s-delete\b
    | (?<![0-9&>])>>?\s*(?!/dev/|&)[Q$\w]
    """,
    re.VERBOSE,
)
#: Matched on the whole line, strings included: the Python a script hands to `ile-manage shell -c`, and gpg.
MUTATING_FULL = re.compile(
    r"""
      \bgpg\b.*--(?:encrypt|decrypt)\b
    | \bile_manage\s+(?:send_queued_emails|sendtestemail|clearsessions)\b
    | \bile_manage\s+(?:documents_purge_expired|purge_expired_submissions)\b.*--apply
    | \bile_manage\s+purge_orientation_sessions\b(?!.*--dry-run)
    | \.update\( | \.delete\( | \.save\( | \.create\(
    """,
    re.VERBOSE,
)


def _dequoted(line: str) -> str:
    line = re.sub(r"'[^']*'", "Q", line)
    return re.sub(r'"(?:[^"\\]|\\.)*"', "Q", line)


def _mutations(line: str) -> list[tuple[str, int]]:
    """(text, position) of every mutating command of a line, the position in the line it was found in."""
    bare = _dequoted(line)
    found = [(bare, m.start()) for m in MUTATING_SHELL.finditer(bare)]
    return found + [(line, m.start()) for m in MUTATING_FULL.finditer(line)]


#: Lines that only print a message: exempt when they hold no pipe, redirection or command substitution.
MESSAGE = re.compile(r"^\s*(?:echo|printf|ile_info|ile_ok|ile_warn|ile_fail|ile_die|bad)\b")

#: Absolute paths: ILE's own, by prefix.
ILE_PREFIXES = (
    "/srv/italylegalentry",
    "/etc/italylegalentry",  # the directory, and /etc/italylegalentry.env (the name the owner reports)
    "/var/backups/italylegalentry",
    "/var/lib/italylegalentry",  # the runbook's media paths
    "/etc/systemd/system/italylegalentry",
    "/run/italylegalentry",
    "/usr/local/sbin/ile-manage",  # the project's wrapper (runbook step 5)
    "/usr/local/sbin/ile-backup",  # the runbook's backup script: archived and reported, never written
    "/etc/nginx/sites-available/italylegalentry",
    "/etc/nginx/sites-enabled/italylegalentry",
    "/etc/nginx/snippets/italylegalentry",
    "/var/log/nginx/italylegalentry",
)
#: Shared files a script may READ, never write: nginx's rotation rule (report only), the system CA bundle (the
#: wrong-CA probe), and /tmp as the fallback of $TMPDIR. /etc/systemd/system is the units' directory, joined only to
#: italylegalentry-* names (ile_in_scope). /healthz/ is a URL path, not a file.
SHARED_READ_ONLY = {"/etc/logrotate.d/nginx", "/etc/ssl/certs/ca-certificates.crt"}
OTHER_ALLOWED = {"/dev/null", "/tmp", "/etc/systemd/system", "/healthz/"}
PATH_LITERAL = re.compile(r"(?<![\w$}.~/:)*])/[A-Za-z0-9_.-][A-Za-z0-9_.*-]*(?:/[A-Za-z0-9_.*-]+)*/?")

#: Units named that are not ILE's: the ordering targets and dependency of the runbook's own unit text.
FOREIGN_UNITS_ALLOWED = {"network.target", "timers.target", "postgresql.service"}


def _text(name: str) -> str:
    return (OPS / name).read_text(encoding="utf-8")


def _code_lines(name: str) -> list[tuple[int, str]]:
    """(number, line) of every line that is not a full-line comment, a trailing « # comment» removed."""
    kept = []
    for number, line in enumerate(_text(name).splitlines(), start=1):
        if line.lstrip().startswith("#") or not line.strip():
            continue
        kept.append((number, re.sub(r"\s+#\s[^'\"]*$", "", line)))
    return kept


def _function_spans(name: str) -> dict[str, tuple[int, int]]:
    """name -> (first line, last line) of every shell function: one-liners, or up to the next «}» in column 0."""
    lines = _text(name).splitlines()
    spans = {}
    for i, line in enumerate(lines):
        match = re.match(r"^\s*([A-Za-z_][\w]*)\(\)\s*\{", line)
        if not match:
            continue
        code = re.sub(r"\s+#\s.*$", "", line).rstrip()
        if code.endswith("}") and code.count("{") <= code.count("}"):
            spans[match.group(1)] = (i + 1, i + 1)
            continue
        end = next(j for j in range(i + 1, len(lines)) if lines[j] == "}")
        spans[match.group(1)] = (i + 1, end + 1)
    return spans


def _exempt_lines(name: str) -> set[int]:
    exempt = set()
    for function, (first, last) in _function_spans(name).items():
        if function.startswith("apply_") or (name == LIB and function in GUARD_FUNCTIONS):
            exempt.update(range(first, last + 1))
    return exempt


def _bash() -> str:
    candidate = shutil.which("bash")
    if not candidate:
        pytest.skip("no bash on this machine")
    out = subprocess.run([candidate, "--version"], capture_output=True, text=True, check=False)
    if "GNU bash" not in out.stdout:
        pytest.skip(f"{candidate} is not GNU bash")
    return candidate


def _run_bash(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_bash(), "-c", script, "_", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        cwd=OPS,
        timeout=60,
    )


# --- shape --------------------------------------------------------------------------------------------------------


def test_the_kit_holds_the_scripts_the_owner_asked_for():
    present = {p.name for p in OPS.glob("*.sh")}
    assert present == set(ALL_FILES), sorted(present ^ set(ALL_FILES))


@pytest.mark.parametrize("name", ALL_FILES)
def test_every_script_is_strict_with_a_usage_header_and_lf_endings(name):
    raw = (OPS / name).read_bytes()
    assert b"\r" not in raw, f"{name}: CRLF line endings break bash on the server"
    text = raw.decode("utf-8")
    lines = text.splitlines()
    if name == LIB:
        assert lines[0] == "# shellcheck shell=bash"
        assert "set -x" not in text
        return
    assert lines[0] == "#!/usr/bin/env bash", name
    assert lines[1].startswith(f"# {name} - "), f"{name}: the second line names the script and says what it does"
    assert "Usage:" in "\n".join(lines[:12]), f"{name}: no usage header"
    assert "\nset -euo pipefail\n" in text, f"{name}: not strict"
    assert re.search(r"-h\|--help\)", text), f"{name}: no --help"
    assert not re.search(r"^\s*set\s+-[a-z]*x", text, flags=re.MULTILINE), f"{name}: set -x would trace secrets"
    assert f'/{LIB}"' in text, f"{name}: does not source the lib"


@pytest.mark.parametrize("name", ALL_FILES)
def test_every_script_parses(name):
    result = subprocess.run([_bash(), "-n", (OPS / name).as_posix()], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", SCRIPTS)
def test_every_script_answers_help_without_root_and_changes_nothing(name):
    result = _run_bash('bash "$1" --help', (OPS / name).as_posix())
    assert result.returncode == 0, result.stderr
    assert "Usage:" in result.stdout


# --- the --apply guard ----------------------------------------------------------------------------------------------


def test_the_guard_prints_without_apply_and_runs_with_it(tmp_path):
    target = tmp_path / "touched"
    script = 'set -euo pipefail; . ./ile-ops-lib.sh; ile_do touch "$1"; [ ! -e "$1" ] && echo absent'
    result = _run_bash(script, target.as_posix())
    assert result.returncode == 0, result.stderr
    assert "DRY-RUN would run: touch" in result.stdout and "absent" in result.stdout
    assert not target.exists()
    result = _run_bash('set -euo pipefail; . ./ile-ops-lib.sh; ILE_APPLY=1; ile_do touch "$1"', target.as_posix())
    assert result.returncode == 0, result.stderr
    assert target.exists()


def test_apply_cannot_come_from_the_environment(tmp_path):
    target = tmp_path / "touched"
    result = subprocess.run(
        [_bash(), "-c", 'set -euo pipefail; . ./ile-ops-lib.sh; ile_do touch "$1"', "_", target.as_posix()],
        capture_output=True,
        text=True,
        check=False,
        cwd=OPS,
        env={**os.environ, "ILE_APPLY": "1"},
    )
    assert result.returncode == 0, result.stderr
    assert not target.exists(), "ILE_APPLY=1 in the environment must not switch the guard off"


def test_a_file_is_written_only_with_apply_and_only_on_an_ile_path():
    result = _run_bash(
        'set -euo pipefail; . ./ile-ops-lib.sh; printf "x\\n" | ile_write_file /srv/italylegalentry/probe.unit 0644'
    )
    assert result.returncode == 0, result.stderr
    assert "DRY-RUN would write /srv/italylegalentry/probe.unit (mode 0644)" in result.stdout
    result = _run_bash('set -euo pipefail; . ./ile-ops-lib.sh; printf "x\\n" | ile_write_file /etc/nginx/x.conf 0644')
    assert result.returncode != 0 and "outside the ILE paths" in result.stderr
    result = _run_bash(". ./ile-ops-lib.sh; ile_in_scope /srv/italylegalentry/../etc/passwd && echo IN || echo OUT")
    assert result.stdout.strip() == "OUT"


def test_the_guard_functions_check_apply_first():
    spans = _function_spans(LIB)
    lines = _text(LIB).splitlines()
    for function in ("ile_do", "ile_write_file"):
        first, last = spans[function]
        body = "\n".join(lines[first - 1 : last])
        assert re.search(r'if \[ "\$\{ILE_APPLY\}" = 1 \]', body), f"{function} must test ILE_APPLY"
    first, last = spans["ile_tmp_rm"]
    assert "*/ile-ops.????????)" in "\n".join(lines[first - 1 : last]), "ile_tmp_rm removes only ile_mktemp_dir's dirs"
    assert re.search(r"^ILE_APPLY=0\b", _text(LIB), flags=re.MULTILINE), "the lib resets ILE_APPLY when sourced"


def test_the_detector_sees_what_it_must():
    """The guard test below is only as good as its detector: it must see these, and pass their guarded forms."""
    mutating = [
        'rm -f -- "$x"',
        'cmd | tee "$f"',
        'printf x >"$f"',
        'echo "$(cat a)" > out',
        "systemctl enable --now italylegalentry-x.timer",
        "find . -name x -delete",
        'PGPASSFILE=/x pg_restore -d db "$f"',
        "[ -d x ] || install -d x",
        "ile_manage send_queued_emails --limit 5",
        "ile_manage documents_purge_expired --apply",
        "ile_manage purge_orientation_sessions",
        "ile_manage shell -c \"print(E.objects.filter(x=1).update(status='cancelled'))\"",
        'gpg --batch --encrypt --output x "$f"',
    ]
    for line in mutating:
        assert _mutations(line), f"not seen: {line}"
    harmless = [
        'ile_die "install JOB first: set ILE_ENV=<path>"',
        "ile_require_tools gpg psql createdb dropdb",
        "ile_manage purge_orientation_sessions --dry-run",
        "ile_manage documents_purge_expired",
        'grep -c x "$f" 2>/dev/null || true',
        "echo oops >&2",
    ]
    for line in harmless:
        assert not _mutations(line), f"false alarm: {line}"
    for line in mutating:
        guarded = f"ile_do {line}"
        assert all(0 <= text.find("ile_do ") <= pos for text, pos in _mutations(guarded)), guarded
    inside = [line for number, line in _code_lines("ile-ops-backup.sh") if number in _exempt_lines("ile-ops-backup.sh")]
    assert sum(bool(_mutations(line)) for line in inside) >= 8, "the backup's apply_ functions must look mutating"


@pytest.mark.parametrize("name", ALL_FILES)
def test_every_mutating_command_is_behind_the_guard(name):
    exempt = _exempt_lines(name)
    offenders = []
    for number, line in _code_lines(name):
        if number in exempt:
            continue
        if MESSAGE.match(line) and not re.search(r"\||>|\$\(", _dequoted(line)):
            continue
        for text, position in _mutations(line):
            guard = text.find("ile_do ")
            if guard == -1 or guard > position:
                offenders.append(f"{name}:{number}: {line.strip()}")
                break
    assert not offenders, "a command changes something without --apply:\n" + "\n".join(offenders)


@pytest.mark.parametrize("name", ALL_FILES)
def test_apply_functions_run_only_through_the_guard(name):
    exempt = _exempt_lines(name)
    for number, line in _code_lines(name):
        if number in exempt:
            continue
        for call in re.finditer(r"\bapply_\w+", line):
            assert re.search(rf"\bile_do\s+{call.group(0)}\b", line), f"{name}:{number}: {call.group(0)} unguarded"


@pytest.mark.parametrize("name", SCRIPTS)
def test_apply_is_set_by_the_apply_option_alone(name):
    text = _text(name)
    settings = [line for line in text.splitlines() if re.search(r"\bILE_APPLY=1\b", line)]
    if name in READ_ONLY:
        assert not settings and "--apply" not in text, f"{name} is read-only: no --apply"
        return
    assert settings, f"{name} changes something: it needs --apply"
    for line in settings:
        assert line.strip().startswith("--apply) ILE_APPLY=1"), f"{name}: {line.strip()}"


@pytest.mark.parametrize("name", sorted(READ_ONLY))
def test_the_read_only_scripts_change_nothing_at_all(name):
    assert not [f for f in _function_spans(name) if f.startswith("apply_")], name
    assert "ile_do " not in _text(name) and "ile_write_file" not in _text(name), name


# --- scope ------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ALL_FILES)
def test_every_path_is_ile_s_and_shared_files_are_only_read(name):
    offenders = []
    for number, line in _code_lines(name):
        for path in PATH_LITERAL.findall(line):
            if path.startswith(ILE_PREFIXES) or path in OTHER_ALLOWED:
                continue
            if path in SHARED_READ_ONLY:
                if _mutations(line):
                    offenders.append(f"{name}:{number}: writes the shared file {path}")
                continue
            offenders.append(f"{name}:{number}: {path}")
        if re.search(r"/var/log/", line) and _mutations(line):
            offenders.append(f"{name}:{number}: writes under /var/log")
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("name", ALL_FILES)
def test_no_unit_but_ile_s(name):
    for number, line in _code_lines(name):
        for unit in re.findall(r"[\w@*.${}-]+\.(?:service|timer|socket|target|path|mount)\b", line):
            unit = unit.split("/")[-1]
            if unit.startswith("italylegalentry") or unit.startswith("$"):
                continue
            assert unit in FOREIGN_UNITS_ALLOWED, f"{name}:{number}: names {unit}"
            if unit == "postgresql.service":
                assert line.startswith("After="), f"{name}:{number}: postgresql.service only to order the units"


@pytest.mark.parametrize("name", ALL_FILES)
def test_nothing_forbidden(name):
    code = "\n".join(line for _, line in _code_lines(name))
    forbidden = {
        "restart or reload of nginx": r"systemctl\s+(?:\S+\s+)*?(?:restart|reload|stop|start)\s+nginx|nginx\s+-s\s",
        "restart of PostgreSQL": r"systemctl\s+\S+\s+postgresql|pg_ctl(?:cluster)?\b",
        "rm -rf /": r"rm\s+-[a-z]*r[a-z]*f?\s+(?:--\s+)?/(?:\s|$|\*)",
        "a wildcard start of timers": r"systemctl\s+(?:start|enable|restart)\b[^\n]*\*",
        "a package installation": r"^\s*(?:sudo\s+)?(?:apt|apt-get|dpkg|snap|pip)\s+install",
        "the server's TLS keys in an archive": r"etc/letsencrypt|/etc/ssl/private",
        "a global log configuration written": r"(?:logrotate\.d|journald\.conf)[^\n]*(?:(?<![0-9&])>(?!&|/dev/)|tee|sed -i)",
        "a generated private key": r"gpg\s+[^\n]*--(?:gen-key|quick-generate-key|full-generate-key)|ssh-keygen",
        "set -x": r"^\s*set\s+-[a-z]*x",
    }
    for what, pattern in forbidden.items():
        match = re.search(pattern, code, flags=re.MULTILINE)
        assert not match, f"{name}: {what}: {match.group(0) if match else ''}"


@pytest.mark.parametrize("name", ALL_FILES)
def test_no_secret_is_printed(name):
    text = _text(name)
    assert not re.search(r"\$\{?DATABASE_URL\b", text), f"{name}: expands DATABASE_URL"
    assert not re.search(r"\bPGPASSWORD=", text), f"{name}: a password in the environment of a command"
    secret_var = re.compile(r"\$\{?\w*(?:PASSWORD|PASSWD|SECRET|SALT|TOKEN|PRIVATE_KEY)\w*")
    for number, line in _code_lines(name):
        if MESSAGE.match(line) or re.search(r"\b(?:cat|echo|printf)\b", line):
            assert not secret_var.search(line), f"{name}:{number}: prints a secret: {line.strip()}"
        for key in re.findall(r"ile_env_get\s+\"?(\w+)", line):
            assert not re.search(r"PASSWORD|SECRET|SALT|KEY|TOKEN|DATABASE_URL", key), f"{name}:{number}: {key}"


# --- behaviour of the lib on a fake environment file -----------------------------------------------------------------

FAKE_PASSWORD = "Pw-NOT_A_SECRET-0123456789abcdef"
FAKE_ENV = f"""DJANGO_SECRET_KEY=placeholder-not-a-secret
DATABASE_URL="postgres://italylegalentry:{FAKE_PASSWORD}@db-cluster.example.com:25060/italylegalentry?sslmode=require&connect_timeout=5"
MEDIA_ROOT=/srv/italylegalentry/media
PRIVATE_MEDIA_ROOT='/srv/italylegalentry/private_media'
EMAIL_HOST=
"""


def _fake_env(tmp_path: Path) -> Path:
    path = tmp_path / "italylegalentry.env"
    path.write_bytes(FAKE_ENV.encode("utf-8"))
    return path


def test_database_url_is_read_without_its_password(tmp_path):
    env = _fake_env(tmp_path)
    result = _run_bash(
        'set -euo pipefail; . ./ile-ops-lib.sh; ILE_ENV="$1"; ile_db_parse;'
        ' echo "$DB_KIND|$DB_HOST|$DB_PORT|$DB_NAME|$DB_USER|$DB_SSLMODE|$DB_SSLROOTCERT"; ile_db_conninfo; echo;'
        " ile_env_is_set EMAIL_HOST; ile_env_is_set DJANGO_SECRET_KEY; ile_env_get PRIVATE_MEDIA_ROOT;"
        # BASH_ARGV holds this test's own arguments, the password among them: every other variable is counted.
        ' set | grep -v "^BASH_ARGV=" | grep -c "$2" || true',
        env.as_posix(),
        FAKE_PASSWORD,
    )
    assert result.returncode == 0, result.stderr
    out = result.stdout.splitlines()
    assert out[0] == "managed|db-cluster.example.com|25060|italylegalentry|italylegalentry|require|"
    assert (
        out[1] == "host=db-cluster.example.com port=25060 dbname=italylegalentry user=italylegalentry sslmode=require"
    )
    assert out[2:5] == ["VUOTA", "impostata", "/srv/italylegalentry/private_media"]
    assert out[5] == "0", "the password must sit in no shell variable"
    assert FAKE_PASSWORD not in "\n".join(out[:5])


def test_a_secret_cannot_be_read_by_name(tmp_path):
    env = _fake_env(tmp_path)
    result = _run_bash('. ./ile-ops-lib.sh; ILE_ENV="$1"; ile_env_get DJANGO_SECRET_KEY', env.as_posix())
    assert result.returncode != 0 and "never reads a secret" in result.stderr
    assert "placeholder" not in result.stdout


def test_verify_full_rewrites_one_line_and_keeps_the_rest(tmp_path):
    env = _fake_env(tmp_path)
    result = _run_bash('. ./ile-ops-lib.sh; ile_url_verify_full /srv/italylegalentry/db-ca.crt <"$1"', env.as_posix())
    assert result.returncode == 0, result.stderr
    before, after = FAKE_ENV.splitlines(), result.stdout.splitlines()
    assert len(before) == len(after)
    changed = [(b, a) for b, a in zip(before, after, strict=True) if b != a]
    assert len(changed) == 1
    assert changed[0][1] == (
        f'DATABASE_URL="postgres://italylegalentry:{FAKE_PASSWORD}@db-cluster.example.com:25060/italylegalentry'
        '?connect_timeout=5&sslmode=verify-full&sslrootcert=/srv/italylegalentry/db-ca.crt"'
    )


# --- the runbook --------------------------------------------------------------------------------------------------


def _catalogue() -> dict[str, tuple[str, str]]:
    body = _text("ile-ops-timers.sh")
    return {
        name: (calendar, command)
        for name, calendar, command in re.findall(
            r"^\s+([a-z-]+)\)\s+(?:JOB_KIND=\w+\s+JOB_DELAY=\d+;\s+)?JOB_CAL='([^']+)';\s+JOB_CMD='([^']+)'",
            body,
            flags=re.MULTILINE,
        )
    }


def test_the_timers_are_the_runbook_s_job_by_job():
    jobs = RUNBOOK[RUNBOOK.index("done <<'JOBS'\n") + len("done <<'JOBS'\n") : RUNBOOK.index("\nJOBS\n")]
    runbook = {name: (schedule, command) for name, schedule, command in (j.split("|") for j in jobs.splitlines())}
    catalogue = _catalogue()
    assert {k: v for k, v in catalogue.items() if k in runbook} == runbook
    assert set(catalogue) == set(runbook) | {"backup", "monitor"}
    backup_timer = RUNBOOK[RUNBOOK.index("sudo tee /etc/systemd/system/italylegalentry-backup.timer") :]
    assert f"OnCalendar={catalogue['backup'][0]}\n" in backup_timer[: backup_timer.index("\nEOF\n")]
    assert "ALL_JOBS=" in _text("ile-ops-timers.sh")
    listed = re.search(r'ALL_JOBS="([^"]+)"', _text("ile-ops-timers.sh"), flags=re.DOTALL).group(1).split()
    assert set(listed) == set(catalogue)


def _directives(unit: str) -> dict[str, str]:
    return dict(line.split("=", 1) for line in unit.splitlines() if "=" in line and not line.startswith("#"))


def test_the_job_unit_keeps_the_runbook_s_sandbox():
    """Same directives as the runbook's job unit; the values that differ are the ones read from this server."""
    opener = 'sudo tee "/etc/systemd/system/italylegalentry-$name.service" >/dev/null <<EOF'
    start = RUNBOOK.index("\n", RUNBOOK.index(opener)) + 1
    runbook = _directives(RUNBOOK[start : RUNBOOK.index("\nEOF\n", start)])
    timers = _text("ile-ops-timers.sh")
    start = timers.index("\n", timers.index("write_manage_units() {")) + 1
    start = timers.index("\n", start) + 1
    kit = _directives(timers[start : timers.index("\nEOF\n", start)])
    assert kit.keys() == runbook.keys()
    adapted = {"Description", "WorkingDirectory", "EnvironmentFile", "ExecStart", "ReadWritePaths"}
    assert {k for k in kit if kit[k] != runbook[k]} <= adapted
    assert kit["ReadWritePaths"] == "$ILE_MEDIA $ILE_PRIVATE" and kit["EnvironmentFile"] == "$ILE_ENV"


def test_the_backup_writes_the_runbook_s_set_and_messages():
    backup, drill = _text("ile-ops-backup.sh"), _text("ile-ops-restore-drill.sh")
    for part in (
        '"db-$TS.dump"',
        '"private-$TS.tar.gz"',
        '"media-$TS.tar.gz"',
        '"config-$TS.tar.gz"',
        '"SHA256SUMS-$TS"',
    ):
        assert part in backup, part
    for message in ("rows: migrations=", "written:", "copied off the server", "NOT COPIED OFF THE SERVER"):
        assert message in backup and message in RUNBOOK, message
    for name in ('"db-$TS.dump.gpg"', '"private-$TS.tar.gz.gpg"', '"media-$TS.tar.gz.gpg"', '"config-$TS.tar.gz.gpg"'):
        assert name in drill, name
    assert "--recipient-file" in backup and "exit 2" in backup
    assert "'^sec'" in backup, "a private key given as recipient is refused"


def test_the_restore_drill_refuses_the_server_and_works_on_scratch_copies():
    drill = _text("ile-ops-restore-drill.sh")
    assert "for marker in /etc/italylegalentry /etc/italylegalentry.env /srv/italylegalentry/app; do" in drill
    assert 'SCRATCH_DB="ile_restore_drill_$TS"' in drill and "already exists" in drill
    assert "SCRATCH=$(ile_mktemp_dir)" in drill and "trap apply_cleanup EXIT" in drill


# --- the README -------------------------------------------------------------------------------------------------------


def test_the_readme_names_every_script_and_what_is_unverified():
    for name in ALL_FILES:
        assert f"`{name}`" in README, f"README does not name {name}"
    assert "da verificare sul server" in README.lower()
    assert "tests/deployment/test_ops_kit.py" in README

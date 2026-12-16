#!/usr/bin/env python3
"""Hatch helper: deterministic steps for Hatch, the T3 Code bot maker.

Standard library only. Run `python3 scripts/hatch.py --help`.
"""
from __future__ import annotations

import argparse
import secrets
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from datetime import date
from pathlib import Path

HATCH_DIR = Path(__file__).resolve().parent.parent
DEFAULT_HOME = "~/.t3/projects/t3-hatch-bots"
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,40}")
RESERVED_SLUGS = {"hatch", "shared", "dashboard", "memory"}
POINTER = Path("~/.config/hatch/home")
PLACEHOLDER_RE = re.compile(r"\{\{[a-z_]+\}\}")

# Files and folders that hold a bot's live state or private data. Never shared.
SHARE_EXCLUDE_NAMES = {
    ".git", "__pycache__", ".tmp", "memory", "logs", "dashboard",
    "flight-log.md", "notes.md", "routing.md", ".mcp.json", "settings.local.json",
}
SHARE_EXCLUDE_SUFFIXES = (".log", ".jsonl", ".sqlite", ".db")
# Files a shared bot keeps. Other data files at the top of a bot's folder are usually live state: share warns.
SHARE_KEEP_DATA = {"routines.json", "requires.json", "t3.json"}
SHARE_DATA_SUFFIXES = (".json", ".tsv", ".csv", ".flag", ".txt", ".yaml", ".yml")
REQUIRES_KEYS = ("skills", "helpers", "mcp", "config")


# ---------------------------------------------------------------- basics

def bots_home() -> Path:
    """$HATCH_HOME, else the home saved by `init`, else the default."""
    if os.environ.get("HATCH_HOME"):
        return Path(os.path.expanduser(os.environ["HATCH_HOME"]))
    pointer = Path(os.path.expanduser(str(POINTER)))
    if pointer.exists() and pointer.read_text().strip():
        return Path(pointer.read_text().strip())
    return Path(os.path.expanduser(DEFAULT_HOME))


ID_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no look-alikes (0/o, 1/l/i)


def new_id(reg: dict) -> str:
    """A short permanent bot id such as bot-k7m2. It names the folder and never changes."""
    taken = {b.get("id") for b in reg["bots"]} | {b.get("folder") for b in reg["bots"]}
    while True:
        bot_id = "bot-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(4))
        if bot_id not in taken:
            return bot_id


def find_bot(reg: dict, key: str) -> dict | None:
    """Look a bot up by id, folder or name (any case)."""
    k = key.strip().lower()
    for b in reg["bots"]:
        if k in {str(b.get("id", "")).lower(), str(b.get("folder", "")).lower(), str(b.get("name", "")).lower()}:
            return b
        if k in [a.lower() for a in b.get("aliases", [])]:
            return b
    return None


def bot_readme(name: str, emoji: str, job: str) -> str:
    return f"# {emoji} {name}\n\n{job}. Folder names are permanent ids; the name lives in `personality.md`.\n"


def valid_slug(slug: str) -> bool:
    return bool(SLUG_RE.fullmatch(slug)) and slug not in RESERVED_SLUGS


def registry_path(home: Path) -> Path:
    return home / "bots.json"


def load_registry(home: Path) -> dict:
    return json.loads(registry_path(home).read_text())


def save_registry(home: Path, data: dict) -> None:
    """Write bots.json atomically, so a crash or a parallel writer never leaves half a file."""
    path = registry_path(home)
    tmp = path.with_name(f".bots.json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def read_owner(home: Path) -> dict:
    owner = {"name": "the owner", "address": "the owner", "language": "English", "tz": ""}
    path = home / "owner.md"
    if path.exists():
        keys = {"Name": "name", "Address as": "address", "Language": "language", "Time zone": "tz"}
        for line in path.read_text().splitlines():
            m = re.match(r"^- \*\*(.+?):\*\*\s*(.*)$", line)
            if m and m.group(1) in keys and m.group(2).strip():
                owner[keys[m.group(1)]] = m.group(2).strip()
    return owner


def owner_terms(home: Path) -> list[str]:
    """The owner's name, address and each name part of 3+ letters: private in anything shared."""
    owner = read_owner(home)
    terms: set[str] = set()
    for key in ("name", "address"):
        value = owner[key]
        if value and value != "the owner":
            terms.add(value)
            terms.update(part for part in re.split(r"\W+", value)
                         if len(part) >= 3 and part.lower() not in {"the", "owner"})
    return sorted(terms, key=len, reverse=True)


def swap_owner(text: str, home: Path) -> str:
    """Replace the bots-home path and the owner's names with neutral words (whole words, any case)."""
    text = text.replace(str(home), DEFAULT_HOME)
    for term in owner_terms(home):
        text = re.sub(rf"(?<!\w){re.escape(term)}(?!\w)", "the owner", text, flags=re.I)
    return text


def bot_dir(home: Path, bot: dict) -> Path:
    if bot.get("path"):
        return Path(os.path.expanduser(bot["path"]))
    return home / bot["folder"]


def skill_dirs() -> list[Path]:
    """Where skills are installed. The first is where `adopt` installs; the others get a link to it."""
    if os.environ.get("HATCH_SKILLS_DIRS"):
        return [Path(os.path.expanduser(p)) for p in os.environ["HATCH_SKILLS_DIRS"].split(os.pathsep) if p]
    return [Path(os.path.expanduser("~/.agents/skills")), Path(os.path.expanduser("~/.claude/skills"))]


NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")


class RequiresError(ValueError):
    pass


def load_requires(d: Path) -> dict | None:
    """A bot's requires.json: the skills, shared helpers, MCP servers and config paths its job needs.

    Skill, helper and MCP names are plain names (no '/', no '..'): a shared bot's requires.json is untrusted."""
    f = d / "requires.json"
    if not f.exists():
        return None
    try:
        data = json.loads(f.read_text())
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise RequiresError(f"requires.json is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RequiresError("requires.json must be an object with skills, helpers, mcp and config lists")
    needs: dict[str, list[str]] = {}
    for key in REQUIRES_KEYS:
        value = data.get(key, [])
        if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
            raise RequiresError(f"requires.json: '{key}' must be a list of names")
        if key != "config":
            bad = [x for x in value if not NAME_RE.fullmatch(x) or ".." in x]
            if bad:
                raise RequiresError(f"requires.json: '{key}' has names that aren't plain names: {', '.join(bad)}")
        needs[key] = value
    return needs


def inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def find_skill(name: str, home: Path, bot: Path | None = None) -> Path | None:
    places = ([bot / ".claude" / "skills"] if bot else []) + [home / "shared" / "skills"] + skill_dirs()
    for place in places:
        if (place / name / "SKILL.md").exists():
            return (place / name).resolve()
    return None


def skill_installed(name: str, bot: Path | None = None) -> bool:
    places = ([bot / ".claude" / "skills"] if bot else []) + skill_dirs()
    return any((place / name / "SKILL.md").exists() for place in places)


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True)


def git_commit(cwd: Path, message: str) -> None:
    """Commit everything in cwd. Uses a local identity only if none is configured."""
    git(cwd, "add", "-A")
    if not git(cwd, "status", "--porcelain").stdout.strip():
        return
    ident: list[str] = []
    if not git(cwd, "config", "user.email", check=False).stdout.strip():
        ident = ["-c", "user.name=Hatch", "-c", "user.email=hatch@localhost"]
    subprocess.run(["git", *ident, "commit", "-q", "-m", message], cwd=cwd, check=True)


def fill(text: str, values: dict) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def prompt_link(repo: str, prompt: str) -> str:
    repo_q = urllib.parse.quote(repo, safe="/")
    return f"https://app.t3.codes/new?repo={repo_q}&prompt={urllib.parse.quote(prompt, safe='')}"


# ---------------------------------------------------------------- commands

def cmd_preflight(args) -> int:
    """Prerequisite checks before setup. ⛔ blocks setup; ⚠️ only limits some features."""
    lines: list[tuple[str, str]] = []
    ok_py = sys.version_info >= (3, 10)
    lines.append(("✅" if ok_py else "⛔", f"Python {sys.version.split()[0]} (needs 3.10+)"))
    lines.append(("✅" if shutil.which("git") else "⛔", "git installed"))
    if shutil.which("git"):
        email = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True).stdout.strip()
        lines.append(("✅" if email else "⚠️", "git identity set" + ("" if email else " (Hatch will commit as 'Hatch')")))
    gh = shutil.which("gh")
    if gh:
        authed = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True).returncode == 0
        lines.append(("✅" if authed else "⚠️", "GitHub CLI signed in" + ("" if authed else ": run `gh auth login` to share bots")))
    else:
        lines.append(("⚠️", "GitHub CLI (gh) missing: needed only to share bots and send Hatch improvements"))
    lines.append(("✅" if shutil.which("gitleaks") else "⚠️",
                  "gitleaks installed" + ("" if shutil.which("gitleaks") else ": needed only to share bots")))
    home = bots_home()
    parent = home if home.exists() else home.parent
    while not parent.exists():
        parent = parent.parent
    lines.append(("✅" if os.access(parent, os.W_OK) else "⛔", f"bots home location writable ({home})"))
    if registry_path(home).exists():
        lines.append(("⚠️", "a bots home already exists here: setup will reuse it, not overwrite it"))
    for mark, text in lines:
        print(f"{mark} {text}")
    return 1 if any(m == "⛔" for m, _ in lines) else 0


def cmd_home(args) -> int:
    home = bots_home()
    if registry_path(home).exists():
        print(f"bots home: {home} (set up)")
        return 0
    print(f"bots home: {home} (not set up: run playbooks/setup.md)")
    return 1


def cmd_init(args) -> int:
    home = (Path(os.path.expanduser(args.home)) if args.home else bots_home()).resolve()
    if registry_path(home).exists():
        print(f"already set up: {home}")
        return 1
    for sub in ("shared", "hatch"):
        (home / sub).mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    address = args.address or args.name
    (home / "owner.md").write_text(
        "# Owner\n\nThe person these bots work for. Every bot reads this in step 0.\n\n"
        f"- **Name:** {args.name}\n- **Address as:** {address}\n"
        f"- **Language:** {args.language}\n- **Time zone:** {args.tz}\n\n"
        "## Preferences\n\n"
        "How the owner likes to work, shared by every bot. One dated line each, with where it came from\n"
        "(`- 2026-01-05: likes answers in 3 lines or fewer (Juno's thread)`). The owner's own words are written\n"
        "the same turn; a pattern a bot only noticed is proposed first. Superseded lines are marked, never deleted.\n"
    )
    shutil.copy(HATCH_DIR / "shared" / "bot-protocol.md", home / "shared" / "bot-protocol.md")
    (home / "hatch" / "notes.md").write_text(
        f"# Hatch notes\n\nDated lines: what {address} liked or rejected in bot designs.\n\n"
        f"- {today}: Hatch set up.\n"
    )
    (home / "hatch" / "private-terms.txt").write_text(
        "# Words that must never appear in anything shared or published (one per line).\n"
        "# Company and client names, machine names, private project names. Whole words, any case.\n"
        "# Start a line with ! for the owner's own handles or nicknames: no share may ever allow those.\n"
    )
    (home / ".gitignore").write_text("dashboard/\n")
    save_registry(home, {
        "_about": "Directory of bots. role is \"primary\" (exactly one), \"specialist\" or \"retired\" "
                  "(kept for its history; doctor skips it unless named). "
                  "Each bot updates only its own threadId/threadUpdated. Folder names are permanent.",
        "bots": [{
            "id": "hatch", "name": "Hatch", "role": "specialist" if args.specialist else "primary",
            "folder": "hatch", "path": str(HATCH_DIR),
            "projectId": None, "threadId": None, "threadUpdated": None,
            "askFor": "Designing a new bot, a checkup, sharing a bot, the bot dashboard",
        }],
    })
    git(home, "init", "-q", "-b", "main")
    git_commit(home, "Set up Hatch bots home")
    if not os.environ.get("HATCH_HOME"):
        pointer = Path(os.path.expanduser(str(POINTER)))
        pointer.parent.mkdir(parents=True, exist_ok=True)
        pointer.write_text(str(home.resolve()) + "\n")
    print(f"✅ bots home created: {home}")
    return 0


def cmd_new_bot(args) -> int:
    home = bots_home()
    reg = load_registry(home)
    if args.id and not valid_slug(args.id):
        print(f"⛔ id must be 2–41 lowercase letters, digits or dashes, and not one of {sorted(RESERVED_SLUGS)}")
        return 1
    bot_id = args.id or new_id(reg)
    target = home / bot_id
    if target.exists() or find_bot(reg, bot_id):
        print(f"⛔ '{bot_id}' is already taken")
        return 1
    owner = read_owner(home)
    values = {"name": args.name, "emoji": args.emoji, "job": args.job, "owner": owner["address"],
              "language": owner["language"], "home": str(home)}
    target.mkdir(parents=True)
    for name in ("AGENTS.md", "personality.md"):
        (target / name).write_text(fill((HATCH_DIR / "template" / name).read_text(), values))
    if args.delegates:
        shutil.copy(HATCH_DIR / "template" / "flight-log.md", target / "flight-log.md")
    (target / "memory").mkdir()
    (target / "memory" / "index.md").write_text(
        f"# {args.name} memory\n\nEvery page listed here with a one-line summary. Claims are dated.\n\n"
        f"- {date.today().isoformat()}: created by Hatch.\n"
    )
    (target / "CLAUDE.md").symlink_to("AGENTS.md")
    (target / "requires.json").write_text(json.dumps({k: [] for k in REQUIRES_KEYS}, indent=2) + "\n")
    (target / "README.md").write_text(bot_readme(args.name, args.emoji, args.job))
    reg["bots"].append({
        "id": bot_id, "name": args.name, "role": "specialist", "folder": bot_id, "projectId": None,
        "threadId": None, "threadUpdated": None, "askFor": args.ask_for or args.job,
    })
    save_registry(home, reg)
    git_commit(home, f"Hatch {args.name}")
    print(f"✅ {args.name} hatched at {target} (id {bot_id})")
    return 0


def cmd_adopt(args) -> int:
    """Register a bot folder that came from a shared repo."""
    home = bots_home()
    src = Path(os.path.expanduser(args.path)).resolve()
    if not (src / "AGENTS.md").exists():
        print(f"⛔ {src} has no AGENTS.md")
        return 1
    agents = src / "AGENTS.md"
    if agents.is_symlink() or agents.resolve().parent != src:
        print("⛔ AGENTS.md must be a regular file inside the folder")
        return 1
    reg = load_registry(home)
    slug = args.slug or new_id(reg)
    if not valid_slug(slug):
        print("⛔ the id must be lowercase letters, digits or dashes")
        return 1
    if find_bot(reg, slug):
        print(f"⛔ '{slug}' is already registered")
        return 1
    default = DEFAULT_HOME
    if str(home) != os.path.expanduser(default):
        for name in ("AGENTS.md",):
            p = src / name
            p.write_text(p.read_text().replace(default, str(home)))
    try:
        needs = load_requires(src)
    except RequiresError as exc:
        print(f"⛔ {exc}")
        return 1
    problems = install_bundle(src, home, needs) if needs else 0
    reg["bots"].append({
        "id": slug, "name": args.name or slug, "role": "specialist", "folder": slug, "path": str(src),
        "projectId": None, "threadId": None, "threadUpdated": None, "askFor": args.ask_for or "",
    })
    save_registry(home, reg)
    git_commit(home, f"Adopt {args.name or slug}")
    if problems:
        print(f"⛔ adopted {slug} from {src}, but {problems} required item(s) are missing: it won't work until they're installed")
        return 1
    print(f"✅ adopted {slug} from {src}")
    return 0


def install_bundle(src: Path, home: Path, needs: dict) -> int:
    """Install the skills and helpers a shared bot bundles. Never overwrites what is already there.

    Returns how many required skills or helpers are still missing."""
    dirs = skill_dirs()
    missing = 0
    for name in needs["skills"]:
        bundled = src / "shared" / "skills" / name
        safe = (not bundled.is_symlink() and inside(bundled, src)
                and not any(p.is_symlink() for p in bundled.rglob("*")) if bundled.exists() else True)
        if skill_installed(name, src):
            print(f"✅ skill {name}: already installed (kept yours)")
        elif not safe:
            print(f"⛔ skill {name}: the bundled copy contains symlinks; not installed")
            missing += 1
        elif (dirs[0] / name).exists() or (dirs[0] / name).is_symlink():
            print(f"⛔ skill {name}: {dirs[0] / name} exists but isn't a skill; not touched")
            missing += 1
        elif (bundled / "SKILL.md").exists():
            target = dirs[0] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(bundled, target, symlinks=False)
            for other in dirs[1:]:
                if other.parent.exists() and not (other / name).exists() and not (other / name).is_symlink():
                    other.mkdir(parents=True, exist_ok=True)
                    (other / name).symlink_to(target)
            print(f"✅ skill {name}: installed in {target}")
        else:
            print(f"⛔ skill {name}: not bundled and not installed")
            missing += 1
    for name in needs["helpers"]:
        bundled, target = src / "shared" / "bin" / name, home / "shared" / "bin" / name
        if target.exists() or target.is_symlink():
            print(f"✅ helper {name}: already in {target.parent} (kept yours)")
        elif bundled.exists() and (bundled.is_symlink() or not bundled.is_file() or not inside(bundled, src)
                                   or not inside(target.parent, home)):
            print(f"⛔ helper {name}: the bundled copy is not a plain file inside the repo; not installed")
            missing += 1
        elif bundled.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bundled, target)
            target.chmod(target.stat().st_mode | 0o111)
            print(f"✅ helper {name}: installed in {target}")
        else:
            print(f"⛔ helper {name}: not bundled")
            missing += 1
    for name in needs["mcp"]:
        print(f"❓ MCP server {name}: add it in T3 Code (Settings → Tools) with your own account")
    for path in needs["config"]:
        mark = "✅" if Path(os.path.expanduser(path)).exists() else "❓"
        print(f"{mark} config {path}" + ("" if mark == "✅" else ": put your own token or settings here"))
    return missing


def cmd_doctor(args) -> int:
    home = bots_home()
    lines: list[tuple[str, str]] = []
    if not registry_path(home).exists():
        print(f"⛔ bots home not set up: {home}")
        return 1
    try:
        reg = load_registry(home)
    except json.JSONDecodeError as exc:
        print(f"⛔ bots.json is not valid JSON: {exc}")
        return 1
    bots = reg.get("bots", [])
    primaries = [b for b in bots if b.get("role") == "primary"]
    hatch_entry = find_bot(reg, "hatch")
    if not primaries and hatch_entry and hatch_entry.get("role") == "specialist":
        lines.append(("⚠️", "no primary yet (the owner's front door registers itself when it moves in)"))
    else:
        lines.append(("✅" if len(primaries) == 1 else "⛔", f"exactly one primary ({len(primaries)} found)"))
    remotes = git(home, "remote", check=False).stdout.split() if (home / ".git").exists() else []
    lines.append(("✅" if not remotes else "⛔", "bots home has no git remote"
                  + (f" (found: {', '.join(remotes)}; back up by URL instead)" if remotes else "")))
    lines.append(("✅" if (home / "shared" / "bot-protocol.md").exists() else "⛔", "shared/bot-protocol.md"))
    lines.append(("✅" if (home / "owner.md").exists() else "⛔", "owner.md"))
    found = find_bot(reg, args.slug) if args.slug else None
    selected = [found] if found else ([] if args.slug else bots)
    if args.slug and not selected:
        print(f"⛔ no bot '{args.slug}'")
        return 1
    ids = [b.get("id") or b.get("folder") for b in bots]
    lines.append(("✅" if len(ids) == len(set(ids)) else "⛔", "bot ids are unique"))
    for bot in selected:
        if bot.get("role") == "retired" and not args.slug:
            continue
        name, d = bot["name"], bot_dir(home, bot)
        agents = d / "AGENTS.md"
        if not agents.exists():
            lines.append(("⛔", f"{name}: no AGENTS.md at {d}"))
            continue
        text = agents.read_text()
        claude = d / "CLAUDE.md"
        ok_link = claude.is_symlink() and os.readlink(claude) == "AGENTS.md"
        lines.append(("✅" if ok_link else "⛔", f"{name}: CLAUDE.md links to AGENTS.md"))
        lines.append(("✅" if (d / "personality.md").exists() else "⛔", f"{name}: personality.md"))
        if (d / ".mcp.json").exists() or (d / ".mcp.json").is_symlink():
            lines.append(("⚠️", f"{name}: has a .mcp.json (MCP servers belong in T3 Code's settings, named <org>-<service>)"))
        lines.append(("✅" if "bot-protocol.md" in text and "part A" in text else "⛔",
                      f"{name}: step 0 runs bot-protocol part A"))
        lines.append(("✅" if "owner.md" in text else "⚠️", f"{name}: step 0 reads owner.md (the owner's Preferences)"))
        left = sorted(set(PLACEHOLDER_RE.findall(text)))
        lines.append(("✅" if not left else "⛔", f"{name}: no unfilled placeholders" + (f" ({', '.join(left)})" if left else "")))
        todo = text.count("<TODO")
        lines.append(("✅" if not todo else "⚠️", f"{name}: no template lines left to fill" + (f" ({todo} left)" if todo else "")))
        lines.append(("✅" if bot.get("projectId") else "⚠️", f"{name}: T3 project registered"))
        lines.append(("✅" if bot.get("threadId") else "⚠️", f"{name}: thread registered"))
        try:
            needs = load_requires(d)
        except RequiresError as exc:
            needs = None
            lines.append(("⛔", f"{name}: {exc}"))
        else:
            if needs is None:
                lines.append(("⚠️", f"{name}: no requires.json (list the skills, helpers, MCP servers and config it needs)"))
            else:
                missing = [s for s in needs["skills"] if not skill_installed(s, d)]
                lines.append(("✅" if not missing else "⛔", f"{name}: required skills installed"
                              + (f" (missing: {', '.join(missing)})" if missing else "")))
                missing = [h for h in needs["helpers"] if not (home / "shared" / "bin" / h).exists()]
                lines.append(("✅" if not missing else "⛔", f"{name}: required helpers in shared/bin"
                              + (f" (missing: {', '.join(missing)})" if missing else "")))
                missing = [c for c in needs["config"] if not Path(os.path.expanduser(c)).exists()]
                lines.append(("✅" if not missing else "⚠️", f"{name}: required config present"
                              + (f" (missing: {', '.join(missing)})" if missing else "")))
        rfile = d / "routines.json"
        if rfile.exists():
            try:
                routines = json.loads(rfile.read_text()).get("routines", [])
                bad = [r.get("name", "?") for r in routines if r.get("mode") not in ("thread", "subagent", "board")]
                lines.append(("✅" if not bad else "⛔", f"{name}: routines.json modes valid" + (f" ({', '.join(bad)})" if bad else "")))
            except json.JSONDecodeError:
                lines.append(("⛔", f"{name}: routines.json is not valid JSON"))
    for mark, text in lines:
        print(f"{mark} {text}")
    return 1 if any(m == "⛔" for m, _ in lines) else 0


# ---------------------------------------------------------------- scan

IP_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
HOMEPATH_RE = re.compile(r"(?:/home/|/Users/|C:\\Users\\)([A-Za-z0-9._-]+)")
SAFE_IPS = {"127.0.0.1", "0.0.0.0"}
SAFE_EMAIL_DOMAINS = ("example.com", "example.org", "users.noreply.github.com", "localhost")
SAFE_HOME_USERS = {"user", "you", "me", "example", "runner", "<user>"}


def read_terms(extra: str | None) -> list[str]:
    """Raw lines of the private-terms files. A line starting with '!' is one of the owner's own names or handles."""
    files = [bots_home() / "hatch" / "private-terms.txt"]
    if extra:
        files.append(Path(os.path.expanduser(extra)))
    lines: list[str] = []
    for f in files:
        if f.exists():
            lines += [t.strip() for t in f.read_text().splitlines() if t.strip() and not t.startswith("#")]
    return lines


def private_terms(extra: str | None) -> list[str]:
    return owner_terms(bots_home()) + [t.lstrip("!").strip() for t in read_terms(extra) if t.lstrip("!").strip()]


def never_allowed_terms(extra: str | None) -> list[str]:
    """The owner's names: from owner.md, plus '!' lines in the private-terms files. No share may contain them."""
    return owner_terms(bots_home()) + [t[1:].strip() for t in read_terms(extra) if t.startswith("!") and t[1:].strip()]


def scan(root: Path, terms: list[str], honor_ignore: bool = True) -> list[str]:
    findings: list[str] = []
    patterns = [(t, re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.I)) for t in terms]
    for path in sorted(root.rglob("*")):
        if ".git" in path.relative_to(root).parts:
            continue
        rel = path.relative_to(root)
        if path.is_symlink():
            target = os.readlink(path)
            if not (rel.name == "CLAUDE.md" and target == "AGENTS.md"):
                findings.append(f"{rel}: symlink to '{target}' (only CLAUDE.md -> AGENTS.md is allowed)")
            continue
        if not path.is_file():
            continue
        honor = honor_ignore and rel.parts[0] == "tests"
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if honor and "hatch-scan: ignore" in line:
                continue
            for term, pat in patterns:
                if pat.search(line):
                    findings.append(f"{rel}:{n}: private term '{term}'")
            for m in HOMEPATH_RE.finditer(line):
                if m.group(1).lower() not in SAFE_HOME_USERS:
                    findings.append(f"{rel}:{n}: home-folder path '{m.group(0)}'")
            for m in EMAIL_RE.finditer(line):
                if not m.group(0).lower().endswith(SAFE_EMAIL_DOMAINS):
                    findings.append(f"{rel}:{n}: email '{m.group(0)}'")
            for m in IP_RE.finditer(line):
                if m.group(0) not in SAFE_IPS and not m.group(0).startswith("127."):
                    findings.append(f"{rel}:{n}: IP address '{m.group(0)}'")
    if shutil.which("gitleaks"):
        res = subprocess.run(["gitleaks", "dir", str(root), "--no-banner", "--redact", "-v"],
                             capture_output=True, text=True)
        if res.returncode not in (0,):
            findings.append("gitleaks: possible secret found\n" + (res.stdout or res.stderr).strip())
    else:
        findings.append("gitleaks is not installed: the secret scan did not run")
    return findings


def cmd_scan(args) -> int:
    root = Path(args.path).resolve()
    findings = scan(root, private_terms(args.terms))
    if args.allow_no_gitleaks:
        findings = [f for f in findings if not f.startswith("gitleaks is not installed")]
    if findings:
        print("\n".join(f"⛔ {f}" for f in findings))
        return 1
    print("clean")
    return 0


# ---------------------------------------------------------------- share

def share_ignored(path: Path, root: Path, extra: set[str]) -> bool:
    rel = path.relative_to(root)
    for part in rel.parts:
        if part in SHARE_EXCLUDE_NAMES or part in extra or part.startswith(".env"):
            return True
    return path.name.endswith(SHARE_EXCLUDE_SUFFIXES)


def copy_shared(src: Path, out: Path, home: Path, extra: set[str]) -> list[str]:
    """Copy src into out, owner swapped. Returns what was left out (excluded names and symlinks)."""
    dropped: list[str] = []
    for path in sorted(src.rglob("*")):
        if share_ignored(path, src, extra):
            rel = path.relative_to(src)
            if not any(str(parent) in dropped for parent in rel.parents):
                dropped.append(str(rel))
            continue
        dest = out / path.relative_to(src)
        if path.is_symlink():
            if path.name == "CLAUDE.md" and os.readlink(path) == "AGENTS.md":
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.symlink_to("AGENTS.md")
            else:
                print(f"⚠️ skipped symlink {path.relative_to(src)} (only CLAUDE.md -> AGENTS.md is shared)")
                dropped.append(str(path.relative_to(src)))
        elif path.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                text = path.read_text()
            except UnicodeDecodeError:
                shutil.copy2(path, dest)
                continue
            dest.write_text(swap_owner(text, home))
            dest.chmod(path.stat().st_mode)
    return dropped


def copy_file_shared(source: Path, dest: Path, home: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        dest.write_text(swap_owner(source.read_text(), home))
    except UnicodeDecodeError:
        shutil.copy2(source, dest)
    dest.chmod(source.stat().st_mode)


def needs_readme(needs: dict | None) -> str:
    if not needs or not any(needs.values()):
        return ""
    parts = ["## What it needs\n\n`hatch adopt` installs the bundled skills and helpers (it never overwrites "
             "yours) and lists the rest.\n"]
    labels = {"skills": "Skills (bundled in `shared/skills/`)", "helpers": "Helpers (bundled in `shared/bin/`)",
              "mcp": "MCP servers to add in T3 Code (Settings → Tools), with your own account",
              "config": "Config to create yourself (your own tokens; never committed)"}
    for key in REQUIRES_KEYS:
        if needs[key]:
            parts.append(f"- **{labels[key]}:** " + ", ".join(f"`{x}`" for x in needs[key]))
    return "\n".join(parts) + "\n\n"


def cmd_share(args) -> int:
    home = bots_home()
    args.allow_term = [t.strip() for t in args.allow_term]
    if args.allow_term:
        if not args.private:
            print("⛔ --allow-term is only for a private share: add --private")
            return 1
        if not all(args.allow_term):
            print("⛔ --allow-term needs a term")
            return 1
        owner = never_allowed_terms(args.terms)
        for term in args.allow_term:
            hit = next((o for o in owner if re.search(rf"(?<!\w){re.escape(o)}(?!\w)", term, re.I)), None)
            if hit:
                print(f"⛔ '{term}' is or contains the owner's name '{hit}': the owner's names are never allowed in a share")
                return 1
        known = {t.lower() for t in private_terms(args.terms)}
        for term in args.allow_term:
            if term.lower() not in known:
                print(f"⚠️ --allow-term '{term}' is not in the private-terms list: nothing to allow")
    reg = load_registry(home)
    bot = find_bot(reg, args.slug)
    if not bot:
        print(f"⛔ no bot '{args.slug}'")
        return 1
    src = bot_dir(home, bot)
    out = Path(os.path.expanduser(args.out)).resolve()
    if out.exists() and any(out.iterdir()):
        print(f"⛔ {out} is not empty")
        return 1
    extra: set[str] = set()
    ignore_file = src / ".hatchignore"
    if ignore_file.exists():
        extra = {l.strip() for l in ignore_file.read_text().splitlines() if l.strip() and not l.startswith("#")}
    try:
        needs = load_requires(src)
    except RequiresError as exc:
        print(f"⛔ {exc}")
        return 1
    bundle: list[tuple[Path, Path]] = []
    if needs:
        for skill in needs["skills"]:
            local = src / ".claude" / "skills" / skill
            if local.is_dir() and not local.is_symlink() and (local / "SKILL.md").exists():
                continue  # copied with the bot's folder
            found = local.resolve() if local.is_symlink() and (local / "SKILL.md").exists() else find_skill(skill, home)
            if not found:
                print(f"⛔ required skill {skill} not found (looked in the bot's .claude/skills, shared/skills and "
                      "the skill folders)")
                return 1
            bundle.append((found, Path("shared") / "skills" / skill))
        for helper in needs["helpers"]:
            found = home / "shared" / "bin" / helper
            if not found.is_file():
                print(f"⛔ required helper {helper} not found in {home / 'shared' / 'bin'}")
                return 1
            bundle.append((found, Path("shared") / "bin" / helper))
    out.mkdir(parents=True, exist_ok=True)
    copy_shared(src, out, home, extra)
    for source, rel in bundle:
        if source.is_dir():
            dropped = copy_shared(source, out / rel, home, extra)
            if dropped:
                print(f"⚠️ left out of {rel}: {', '.join(dropped)} (excluded names or symlinks)")
        else:
            copy_file_shared(source, out / rel, home)
    for f in sorted(out.rglob("*")):
        if f.is_symlink() or not f.is_file():
            continue
        if f.name.endswith(SHARE_DATA_SUFFIXES) and f.name not in SHARE_KEEP_DATA:
            rel = f.relative_to(out)
            print(f"⚠️ copied {rel}: if it is live state, add it to the bot's .hatchignore and share again")
    name = bot["name"]
    prompt = (f"Set up the {name} bot from this repo. If Hatch (github.com/glncy/t3-hatch) is set up, "
              f"run `hatch adopt` on this folder; otherwise read AGENTS.md and follow its step 0.")
    if True:  # the share README always carries the one-click link
        (out / "README.md").write_text(swap_owner(
            f"# {name}\n\n{bot.get('askFor') or ''}\n\n"
            f"## Set it up in T3 Code\n\n[Open in T3 Code]({prompt_link(args.repo, prompt)}): T3 Code clones this "
            "repo and opens a ready prompt. Press Send.\n\n" + needs_readme(needs) +
            "Made with [Hatch](https://github.com/glncy/t3-hatch).\n", home
        ))
    terms = private_terms(args.terms)
    if args.allow_term:
        allowed = {t.lower() for t in args.allow_term}
        terms = [t for t in terms if t.lower() not in allowed]
        print(f"ℹ️ allowed in this private share: {', '.join(sorted(args.allow_term))}")
    findings = scan(out, terms, honor_ignore=False)
    if findings:
        print("\n".join(f"⛔ {f}" for f in findings))
        print(f"\nShare copy left at {out} for review. Nothing was committed.")
        return 1
    git(out, "init", "-q", "-b", "main")
    git_commit(out, f"{bot['name']}: first {'private' if args.private else 'public'} version")
    if args.private:
        print("⚠️ private share: publish it only to a private repo (gh repo create --private)")
    print(f"✅ share copy ready at {out} (fresh history, scan clean)")
    print(f"link: {prompt_link(args.repo, prompt)}")
    return 0


def cmd_link(args) -> int:
    print(prompt_link(args.repo, args.prompt))
    return 0


# ---------------------------------------------------------------- dashboard

DASH_CSS = """
:root{--bg:#faf7f2;--card:#fff;--ink:#1d1b18;--mute:#6b665e;--line:#e7e1d7;--ok:#1f7a4d;--warn:#a15c00;--bad:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#14130f;--card:#1e1c18;--ink:#f1ece3;--mute:#a39d92;--line:#302c26;--ok:#5fcf95;--warn:#f0b35a;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 ui-sans-serif,system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:28px 16px}h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mute);margin:0 0 20px}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}
.card h2{font-size:17px;margin:0 0 2px}.role{color:var(--mute);font-size:13px}.job{margin:8px 0}
ul{margin:6px 0 0;padding-left:18px}.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.meta{color:var(--mute);font-size:13px;margin-top:8px}
"""


def open_items(d: Path) -> list[str]:
    log = d / "flight-log.md"
    if not log.exists():
        return []
    rows = []
    for line in log.read_text().splitlines():
        if line.startswith("|") and ("❓" in line or "⛔" in line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows.append(" · ".join(c for c in cells[:3] if c))
    return rows[:6]


def cmd_dashboard(args) -> int:
    home = bots_home()
    reg = load_registry(home)
    live_path = home / "dashboard" / "live.json"
    live = json.loads(live_path.read_text()) if live_path.exists() else {}
    cards = []
    for bot in reg["bots"]:
        d = bot_dir(home, bot)
        ok = (d / "AGENTS.md").exists() and (d / "personality.md").exists()
        status = '<span class="ok">● healthy</span>' if ok else '<span class="bad">● files missing</span>'
        items = open_items(d)
        extra = live.get(bot["folder"], {})
        lis = "".join(f"<li>{html.escape(i)}</li>" for i in items) or "<li>nothing open</li>"
        runs = "".join(f"<li>{html.escape(str(r))}</li>" for r in extra.get("lastRuns", []))
        cards.append(
            f'<section class="card"><h2>{html.escape(bot["name"])}</h2>'
            f'<div class="role">{html.escape(bot.get("role", ""))} · {status}</div>'
            f'<p class="job">{html.escape(bot.get("askFor") or "")}</p>'
            f"<strong>Open</strong><ul>{lis}</ul>"
            + (f"<strong>Last runs</strong><ul>{runs}</ul>" if runs else "")
            + f'<div class="meta">thread updated {html.escape(str(bot.get("threadUpdated") or "never"))}'
            + (f' · {html.escape(extra["state"])}' if extra.get("state") else "") + "</div></section>"
        )
    out = home / "dashboard"
    out.mkdir(exist_ok=True)
    page = (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Bot Dashboard</title><style>{DASH_CSS}</style><main><h1>🐣 Your bots</h1>"
            f"<p class=sub>{len(reg['bots'])} bots · built {date.today().isoformat()}</p>"
            f"<div class=grid>{''.join(cards)}</div></main></html>\n")
    (out / "index.html").write_text(page)
    print(f"✅ {out / 'index.html'}")
    return 0


# ---------------------------------------------------------------- updates

def upstream_ref() -> str | None:
    res = git(HATCH_DIR, "rev-parse", "--abbrev-ref", "origin/HEAD", check=False)
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()
    res = git(HATCH_DIR, "rev-parse", "--verify", "-q", "origin/main", check=False)
    return "origin/main" if res.returncode == 0 else None


def cmd_check_update(args) -> int:
    if git(HATCH_DIR, "remote", check=False).stdout.strip() == "":
        print("no remote: can't check for updates")
        return 1
    git(HATCH_DIR, "fetch", "-q", "origin", check=False)
    ref = upstream_ref()
    if not ref:
        print("can't find the upstream branch")
        return 1
    mine = (HATCH_DIR / "VERSION").read_text().strip()
    theirs = git(HATCH_DIR, "show", f"{ref}:VERSION", check=False).stdout.strip() or mine
    log = git(HATCH_DIR, "log", "--oneline", f"HEAD..{ref}").stdout.strip()
    if not log:
        print(f"up to date ({mine})")
        return 0
    print(f"update available: {mine} → {theirs}\n{log}")
    return 0


def cmd_update(args) -> int:
    try:
        return _update()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"⛔ update failed: {getattr(exc, 'stderr', '') or exc}")
        return 1


def _update() -> int:
    if git(HATCH_DIR, "status", "--porcelain").stdout.strip():
        print("⛔ the Hatch folder has local changes; move them to the bots home or a pull request first")
        return 1
    git(HATCH_DIR, "fetch", "-q", "origin")
    ref = upstream_ref()
    if not ref:
        print("⛔ can't find the upstream branch")
        return 1
    res = git(HATCH_DIR, "merge", "--ff-only", "-q", ref, check=False)
    if res.returncode != 0:
        print("⛔ can't fast-forward: " + res.stderr.strip())
        return 1
    print(f"✅ Hatch is now {(HATCH_DIR / 'VERSION').read_text().strip()}")
    return 0


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="hatch", description="Hatch, the T3 Code bot maker")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("home", help="show the bots home and whether it is set up").set_defaults(fn=cmd_home)
    sub.add_parser("preflight", help="prerequisite checks before setup").set_defaults(fn=cmd_preflight)

    s = sub.add_parser("init", help="create the bots home (first run)")
    s.add_argument("--name", required=True)
    s.add_argument("--address", help="how bots address the owner (default: name)")
    s.add_argument("--language", default="English")
    s.add_argument("--tz", default="")
    s.add_argument("--home", help=f"bots home (default: $HATCH_HOME or {DEFAULT_HOME})")
    s.add_argument("--specialist", action="store_true",
                   help="the owner already has a front-door bot; Hatch is not the primary")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("new-bot", help="build a new bot folder (named by a permanent id) from the template")
    s.add_argument("--id", help="use this id instead of a generated one (rare)")
    s.add_argument("--name", required=True)
    s.add_argument("--emoji", default="🤖")
    s.add_argument("--job", required=True, help="one line, e.g. 'personal chief of staff'")
    s.add_argument("--ask-for", help="what other bots should ask it for")
    s.add_argument("--delegates", action="store_true", help="add a flight log")
    s.set_defaults(fn=cmd_new_bot)

    s = sub.add_parser("adopt", help="register a bot folder cloned from a shared repo")
    s.add_argument("path")
    s.add_argument("--slug", "--id", dest="slug", help="id to register it under (default: a new one)")
    s.add_argument("--name")
    s.add_argument("--ask-for")
    s.set_defaults(fn=cmd_adopt)

    s = sub.add_parser("doctor", help="structural checks for all bots, or one (id, folder or name)")
    s.add_argument("slug", nargs="?", metavar="bot")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("scan", help="private-data and secret scan; prints 'clean' or findings")
    s.add_argument("path")
    s.add_argument("--terms", help="extra private-terms file")
    s.add_argument("--allow-no-gitleaks", action="store_true", help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("share", help="make a public-safe copy of a bot with fresh history")
    s.add_argument("slug", metavar="bot", help="id, folder or name")
    s.add_argument("--repo", required=True, help="<owner>/<name> on GitHub")
    s.add_argument("--out", required=True)
    s.add_argument("--terms", help="extra private-terms file")
    s.add_argument("--private", action="store_true",
                   help="the copy goes to a private repo (for a team); allows --allow-term")
    s.add_argument("--allow-term", action="append", default=[], metavar="TERM",
                   help="a private term this private share may contain, such as the team's org name (repeatable)")
    s.set_defaults(fn=cmd_share)

    s = sub.add_parser("link", help="print a T3 Code prompt link")
    s.add_argument("--repo", required=True)
    s.add_argument("--prompt", required=True)
    s.set_defaults(fn=cmd_link)

    sub.add_parser("dashboard", help="build the local bot dashboard").set_defaults(fn=cmd_dashboard)
    sub.add_parser("check-update", help="check the Hatch repo for a new version").set_defaults(fn=cmd_check_update)
    sub.add_parser("update", help="fast-forward the Hatch folder").set_defaults(fn=cmd_update)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

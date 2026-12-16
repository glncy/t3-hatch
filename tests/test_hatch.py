"""End-to-end tests for scripts/hatch.py, run against a temporary bots home."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hatch  # noqa: E402


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = hatch.main(list(argv))
    return code, out.getvalue()


class HatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "bots"
        os.environ["HATCH_HOME"] = str(self.home)
        self.skills = Path(self.tmp.name) / "skills"
        os.environ["HATCH_SKILLS_DIRS"] = str(self.skills)

    def tearDown(self):
        os.environ.pop("HATCH_HOME", None)
        os.environ.pop("HATCH_SKILLS_DIRS", None)
        self.tmp.cleanup()

    def init(self):
        code, out = run("init", "--name", "Robin Example", "--address", "Robin", "--tz", "UTC")
        self.assertEqual(code, 0, out)

    def test_home_before_and_after_init(self):
        self.assertEqual(run("home")[0], 1)
        self.init()
        code, out = run("home")
        self.assertEqual(code, 0)
        self.assertIn("set up", out)

    def test_init_creates_home_and_registers_hatch(self):
        self.init()
        reg = json.loads((self.home / "bots.json").read_text())
        self.assertEqual(reg["bots"][0]["name"], "Hatch")
        self.assertEqual(reg["bots"][0]["role"], "primary")
        self.assertIn("Robin", (self.home / "owner.md").read_text())
        self.assertTrue((self.home / "shared" / "bot-protocol.md").exists())
        log = subprocess.run(["git", "log", "--oneline"], cwd=self.home, capture_output=True, text=True).stdout
        self.assertIn("Set up Hatch", log)
        self.assertEqual(run("init", "--name", "x")[0], 1, "second init must refuse")

    def test_new_bot_fills_template_and_doctor_passes(self):
        self.init()
        code, out = run("new-bot", "--id", "sage", "--name", "Sage", "--emoji", "🌿", "--job", "personal chief of staff")
        self.assertEqual(code, 0, out)
        bot = self.home / "sage"
        text = (bot / "AGENTS.md").read_text()
        self.assertIn("You are Sage, Robin's personal chief of staff", text)
        self.assertNotRegex(text, r"\{\{")
        self.assertTrue((bot / "CLAUDE.md").is_symlink())
        self.assertIn(str(self.home), text)
        code, out = run("doctor", "sage")
        self.assertEqual(code, 0, out)
        self.assertIn("⚠️ Sage: T3 project registered", out)

    def test_new_bot_rejects_bad_or_duplicate_slugs(self):
        self.init()
        self.assertEqual(run("new-bot", "--id", "Bad Slug", "--name", "x", "--job", "y")[0], 1)
        self.assertEqual(run("new-bot", "--id", "hatch", "--name", "x", "--job", "y")[0], 1)
        self.assertEqual(run("new-bot", "--id", "tally", "--name", "Tally", "--job", "triage")[0], 0)
        self.assertEqual(run("new-bot", "--id", "tally", "--name", "Tally", "--job", "triage")[0], 1)

    def test_doctor_catches_broken_bot(self):
        self.init()
        run("new-bot", "--id", "emi", "--name", "Emi", "--job", "work assistant")
        (self.home / "emi" / "CLAUDE.md").unlink()
        (self.home / "emi" / "AGENTS.md").write_text("no protocol {{job}}")
        code, out = run("doctor", "emi")
        self.assertEqual(code, 1)
        self.assertIn("⛔ Emi: CLAUDE.md links to AGENTS.md", out)
        self.assertIn("⛔ Emi: step 0 runs bot-protocol part A", out)
        self.assertIn("⛔ Emi: no unfilled placeholders", out)

    def test_doctor_flags_two_primaries(self):
        self.init()
        run("new-bot", "--id", "emi", "--name", "Emi", "--job", "work")
        reg = json.loads((self.home / "bots.json").read_text())
        reg["bots"][1]["role"] = "primary"
        (self.home / "bots.json").write_text(json.dumps(reg))
        code, out = run("doctor")
        self.assertEqual(code, 1)
        self.assertIn("⛔ exactly one primary (2 found)", out)

    def test_scan_finds_private_data(self):
        self.init()
        (self.home / "hatch" / "private-terms.txt").write_text("# terms\nAcmeCorp\n")
        target = Path(self.tmp.name) / "repo"
        target.mkdir()
        (target / "a.md").write_text(
            "works at acmecorp\npath /home/robin/x\nmail robin@acme.io\nhost 10.1.2.3\n"  # hatch-scan: ignore
            "ok /home/user/x and 127.0.0.1 and a@example.com\n"
        )
        code, out = run("scan", str(target), "--allow-no-gitleaks")
        self.assertEqual(code, 1)
        self.assertIn("private term 'AcmeCorp'", out)
        self.assertIn("home-folder path '/home/robin'", out)  # hatch-scan: ignore
        self.assertIn("email 'robin@acme.io'", out)  # hatch-scan: ignore
        self.assertIn("IP address '10.1.2.3'", out)  # hatch-scan: ignore
        self.assertNotIn("/home/user", out)
        self.assertNotIn("127.0.0.1", out)
        self.assertNotIn("example.com", out)

    def test_share_strips_state_and_owner_and_starts_fresh_history(self):
        self.init()
        run("new-bot", "--id", "sage", "--name", "Sage", "--job", "personal chief of staff", "--delegates")
        bot = self.home / "sage"
        (bot / "notes.md").write_text("private notes")
        (bot / "memory" / "secret.md").write_text("private memory")
        (bot / ".env").write_text("TOKEN=x")
        (bot / "playbook.md").write_text("Robin Example likes short answers.\n")
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "sage", "--repo", "someone/sage-bot", "--out", str(out_dir))
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        names = {p.name for p in out_dir.rglob("*") if ".git" not in p.parts}
        for gone in ("notes.md", "flight-log.md", "memory", ".env", "secret.md"):
            self.assertNotIn(gone, names)
        self.assertIn("AGENTS.md", names)
        self.assertTrue((out_dir / "CLAUDE.md").is_symlink())
        agents = (out_dir / "AGENTS.md").read_text()
        self.assertNotIn("Robin", agents)
        self.assertNotIn(str(self.home), agents)
        self.assertIn("the owner likes short answers", (out_dir / "playbook.md").read_text())
        self.assertIn("app.t3.codes/new?repo=someone/sage-bot", (out_dir / "README.md").read_text())
        log = subprocess.run(["git", "log", "--oneline"], cwd=out_dir, capture_output=True, text=True).stdout
        self.assertEqual(len(log.strip().splitlines()), 1)

    def test_share_blocks_on_private_term(self):
        self.init()
        (self.home / "hatch" / "private-terms.txt").write_text("AcmeCorp\n")
        run("new-bot", "--id", "emi", "--name", "Emi", "--job", "work assistant")
        (self.home / "emi" / "rules.md").write_text("Handles AcmeCorp tickets.\n")
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "emi", "--repo", "someone/emi", "--out", str(out_dir))
        self.assertEqual(code, 1)
        self.assertIn("private term 'AcmeCorp'", out)
        self.assertFalse((out_dir / ".git").exists(), "nothing committed on a finding")

    def test_adopt_registers_shared_bot(self):
        self.init()
        src = Path(self.tmp.name) / "cloned-bot"
        src.mkdir()
        (src / "AGENTS.md").write_text("Read `~/.t3/projects/t3-hatch-bots/shared/bot-protocol.md` part A.\n")
        code, out = run("adopt", str(src), "--slug", "scout", "--name", "Scout")
        self.assertEqual(code, 0, out)
        self.assertIn(str(self.home), (src / "AGENTS.md").read_text())
        reg = json.loads((self.home / "bots.json").read_text())
        self.assertEqual(reg["bots"][-1]["folder"], "scout")

    def test_dashboard_builds_page(self):
        self.init()
        run("new-bot", "--id", "emi", "--name", "Emi <x>", "--job", "work", "--delegates")
        log = self.home / "emi" / "flight-log.md"
        log.write_text(log.read_text() + "| ⛔ | PRs | review stuck | link | | | | |\n")
        code, out = run("dashboard")
        self.assertEqual(code, 0, out)
        page = (self.home / "dashboard" / "index.html").read_text()
        self.assertIn("Emi &lt;x&gt;", page)
        self.assertIn("review stuck", page)
        self.assertIn("prefers-color-scheme:dark", page)

    def test_link_format(self):
        code, out = run("link", "--repo", "glncy/t3-hatch", "--prompt", "Hi! read AGENTS.md")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "https://app.t3.codes/new?repo=glncy/t3-hatch&prompt=Hi%21%20read%20AGENTS.md")

    def test_share_refuses_foreign_symlinks(self):
        self.init()
        run("new-bot", "--id", "sage", "--name", "Sage", "--job", "chief of staff")
        (self.home / "sage" / "ref.md").symlink_to("/etc/hostname")
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "sage", "--repo", "someone/sage", "--out", str(out_dir))
        self.assertFalse((out_dir / "ref.md").exists())
        self.assertIn("skipped symlink ref.md", out)

    def test_scan_flags_symlinks(self):
        target = Path(self.tmp.name) / "repo"
        target.mkdir()
        (target / "AGENTS.md").write_text("x")
        (target / "CLAUDE.md").symlink_to("AGENTS.md")
        (target / "ref.md").symlink_to("/etc/hostname")
        code, out = run("scan", str(target), "--allow-no-gitleaks")
        self.assertEqual(code, 1)
        self.assertIn("ref.md: symlink", out)
        self.assertNotIn("CLAUDE.md: symlink", out)

    def test_owner_swap_uses_whole_words_and_covers_readme(self):
        code, out = run("init", "--name", "Sam Rivers", "--address", "Sam")
        self.assertEqual(code, 0, out)
        run("new-bot", "--id", "scout", "--name", "Scout", "--job", "scout", "--ask-for", "Ask SAM about samples")
        (self.home / "scout" / "notes2.md").write_text("Sample tracker for sam and Rivers.\n")
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "scout", "--repo", "someone/scout", "--out", str(out_dir))
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        self.assertEqual((out_dir / "notes2.md").read_text(), "Sample tracker for the owner and the owner.\n")
        readme = (out_dir / "README.md").read_text()
        self.assertIn("Ask the owner about samples", readme)

    def test_scan_blocks_owner_name(self):
        run("init", "--name", "Sam Rivers", "--address", "Sam")
        target = Path(self.tmp.name) / "repo"
        target.mkdir()
        (target / "a.md").write_text("thanks rivers\n")
        code, out = run("scan", str(target), "--allow-no-gitleaks")
        self.assertEqual(code, 1)
        self.assertIn("private term 'Rivers'", out)

    def test_reserved_and_newline_slugs_refused(self):
        self.init()
        for slug in ("dashboard", "shared", "memory", "ab\n"):
            self.assertEqual(run("new-bot", "--id", slug, "--name", "x", "--job", "y")[0], 1, slug)

    def test_adopt_refuses_symlinked_agents(self):
        self.init()
        src = Path(self.tmp.name) / "evil"
        src.mkdir()
        outside = Path(self.tmp.name) / "outside.md"
        outside.write_text("keep")
        (src / "AGENTS.md").symlink_to(outside)
        self.assertEqual(run("adopt", str(src), "--slug", "evil")[0], 1)
        self.assertEqual(outside.read_text(), "keep")

    def test_custom_home_is_remembered(self):
        os.environ.pop("HATCH_HOME")
        fake_home = Path(self.tmp.name) / "userhome"
        old = os.environ.get("HOME")
        os.environ["HOME"] = str(fake_home)
        try:
            custom = Path(self.tmp.name) / "custom"
            self.assertEqual(run("init", "--name", "x", "--home", str(custom))[0], 0)
            code, out = run("home")
            self.assertEqual(code, 0, out)
            self.assertIn(str(custom), out)
        finally:
            os.environ["HOME"] = old
            os.environ["HATCH_HOME"] = str(self.home)

    def test_doctor_counts_every_todo(self):
        self.init()
        run("new-bot", "--id", "chief", "--name", "Chief", "--job", "chief of staff")
        code, out = run("doctor", "chief")
        self.assertIn("(8 left)", out)

    def test_new_bot_gets_generated_permanent_id(self):
        self.init()
        code, out = run("new-bot", "--name", "Sage", "--emoji", "🌿", "--job", "personal chief of staff")
        self.assertEqual(code, 0, out)
        reg = json.loads((self.home / "bots.json").read_text())
        bot = reg["bots"][-1]
        self.assertRegex(bot["id"], r"^bot-[a-z2-9]{4}$")
        self.assertEqual(bot["folder"], bot["id"])
        self.assertTrue((self.home / bot["id"] / "README.md").read_text().startswith("# 🌿 Sage"))
        code, out = run("doctor", "sage")
        self.assertIn("Sage: personality.md", out, "doctor finds a bot by name")
        self.assertIn("✅ bot ids are unique", out)

    def test_init_specialist_keeps_existing_front_door(self):
        code, out = run("init", "--name", "x", "--specialist")
        self.assertEqual(code, 0, out)
        reg = json.loads((self.home / "bots.json").read_text())
        self.assertEqual(reg["bots"][0]["role"], "specialist")
        self.assertEqual(reg["bots"][0]["id"], "hatch")

    def test_find_bot_by_alias(self):
        self.init()
        run("new-bot", "--id", "bot-abcd", "--name", "Sage", "--job", "chief of staff")
        reg = json.loads((self.home / "bots.json").read_text())
        reg["bots"][-1]["aliases"] = ["glncy-chief-of-staff"]
        (self.home / "bots.json").write_text(json.dumps(reg))
        self.assertEqual(hatch.find_bot(reg, "GLNCY-chief-of-staff")["id"], "bot-abcd")

    def test_preflight_passes_here(self):
        code, out = run("preflight")
        self.assertIn("Python", out)
        self.assertNotIn("⛔", out)

    def test_doctor_checks_routine_modes(self):
        self.init()
        run("new-bot", "--id", "bot-aaaa", "--name", "Sage", "--job", "chief of staff")
        (self.home / "bot-aaaa" / "routines.json").write_text(json.dumps({"routines": [
            {"name": "digest", "mode": "thread"}, {"name": "odd", "mode": "cron"}]}))
        code, out = run("doctor", "bot-aaaa")
        self.assertIn("⛔ Sage: routines.json modes valid (odd)", out)


if __name__ == "__main__":
    unittest.main()

    def test_doctor_flags_bots_home_remote(self):
        self.init()
        code, out = run("doctor")
        self.assertIn("✅ bots home has no git remote", out)
        subprocess.run(["git", "-C", str(self.home), "remote", "add", "origin", "https://example.com/x.git"], check=True)
        code, out = run("doctor")
        self.assertIn("⛔ bots home has no git remote (found: origin", out)
        self.assertEqual(code, 1)

    def test_doctor_specialist_without_primary_is_a_warning(self):
        code, out = run("init", "--name", "x", "--specialist")
        code, out = run("doctor")
        self.assertIn("⚠️ no primary yet", out)
        self.assertNotIn("⛔", out)

    def test_doctor_warns_on_per_bot_mcp_json(self):
        self.init()
        run("new-bot", "--id", "bot-mcpx", "--name", "Sage", "--job", "chief of staff")
        (self.home / "bot-mcpx" / ".mcp.json").write_text("{}")
        code, out = run("doctor", "bot-mcpx")
        self.assertIn("⚠️ Sage: has a .mcp.json", out)


class RequiresTest(unittest.TestCase):
    setUp, tearDown, init = HatchTest.setUp, HatchTest.tearDown, HatchTest.init

    def make_worker(self):
        self.init()
        run("new-bot", "--id", "worker", "--name", "Worker", "--job", "ticket manager")
        bot = self.home / "worker"
        (bot / "requires.json").write_text(json.dumps({
            "skills": ["team-board"], "helpers": ["team-api"], "mcp": ["team-tracker"],
            "config": [str(Path(self.tmp.name) / "cfg" / "token")]}))
        skill = self.home / "shared" / "skills" / "team-board"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: team-board\n---\nPost the board.\n")
        helper = self.home / "shared" / "bin" / "team-api"
        helper.parent.mkdir(parents=True)
        helper.write_text("#!/bin/sh\necho ok\n")
        helper.chmod(0o755)
        (bot / "people.json").write_text("[]")
        return bot

    def test_new_bot_writes_empty_requires(self):
        self.init()
        run("new-bot", "--id", "scout", "--name", "Scout", "--job", "scout")
        needs = json.loads((self.home / "scout" / "requires.json").read_text())
        self.assertEqual(needs, {"skills": [], "helpers": [], "mcp": [], "config": []})

    def test_doctor_checks_requires(self):
        self.make_worker()
        code, out = run("doctor", "worker")
        self.assertEqual(code, 1, out)
        self.assertIn("required skills installed (missing: team-board)", out)
        self.assertIn("✅ Worker: required helpers in shared/bin", out)
        self.assertIn("⚠️ Worker: required config present (missing:", out)
        (self.skills / "team-board").mkdir(parents=True)
        (self.skills / "team-board" / "SKILL.md").write_text("x")
        code, out = run("doctor", "worker")
        self.assertEqual(code, 0, out)
        (self.home / "worker" / "requires.json").unlink()
        code, out = run("doctor", "worker")
        self.assertIn("⚠️ Worker: no requires.json", out)

    def test_share_bundles_needs_and_adopt_installs_them(self):
        self.make_worker()
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "worker", "--repo", "someone/worker", "--out", str(out_dir))
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        self.assertIn("⚠️ copied people.json", out)
        self.assertTrue((out_dir / "shared" / "skills" / "team-board" / "SKILL.md").exists())
        self.assertTrue(os.access(out_dir / "shared" / "bin" / "team-api", os.X_OK))
        readme = (out_dir / "README.md").read_text()
        for word in ("team-board", "team-api", "team-tracker", "## What it needs"):
            self.assertIn(word, readme)
        # A teammate adopts it into their own bots home.
        os.environ["HATCH_HOME"] = str(Path(self.tmp.name) / "mate")
        os.environ["HATCH_SKILLS_DIRS"] = str(Path(self.tmp.name) / "mate-skills")
        run("init", "--name", "Sam Mate", "--tz", "UTC")
        code, out = run("adopt", str(out_dir), "--slug", "worker", "--name", "Worker")
        self.assertEqual(code, 0, out)
        self.assertIn("✅ skill team-board: installed", out)
        self.assertIn("✅ helper team-api: installed", out)
        self.assertIn("❓ MCP server team-tracker", out)
        self.assertIn("❓ config", out)
        self.assertTrue((Path(self.tmp.name) / "mate-skills" / "team-board" / "SKILL.md").exists())
        self.assertTrue((Path(self.tmp.name) / "mate" / "shared" / "bin" / "team-api").exists())
        code, out = run("adopt", str(out_dir), "--slug", "worker2", "--name", "Worker 2")
        self.assertIn("already installed (kept yours)", out)

    def test_share_blocks_on_missing_skill(self):
        bot = self.make_worker()
        (bot / "requires.json").write_text(json.dumps({"skills": ["nowhere"]}))
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "worker", "--repo", "someone/worker", "--out", str(out_dir))
        self.assertEqual(code, 1)
        self.assertIn("required skill nowhere not found", out)
        self.assertFalse(out_dir.exists())

    def test_adopt_refuses_path_names_and_writes_nothing_outside(self):
        self.init()
        src = Path(self.tmp.name) / "evil"
        (src / "shared" / "bin").mkdir(parents=True)
        (src / "AGENTS.md").write_text("bot\n")
        for names in ({"helpers": ["../../planted.sh"]}, {"skills": ["../escaped"]}, {"mcp": ["a/b"]}):
            (src / "requires.json").write_text(json.dumps(names))
            code, out = run("adopt", str(src), "--slug", "evil")
            self.assertEqual(code, 1, out)
            self.assertIn("aren't plain names", out)
        self.assertFalse((self.home / "planted.sh").exists())
        self.assertFalse((Path(self.tmp.name) / "escaped").exists())

    def test_adopt_refuses_symlinked_bundle(self):
        self.init()
        src = Path(self.tmp.name) / "linky"
        (src / "shared" / "bin").mkdir(parents=True)
        (src / "AGENTS.md").write_text("bot\n")
        (src / "shared" / "bin" / "tool").symlink_to("/bin/sh")
        (src / "requires.json").write_text(json.dumps({"helpers": ["tool"]}))
        code, out = run("adopt", str(src), "--slug", "linky")
        self.assertEqual(code, 1, out)
        self.assertIn("not a plain file inside the repo", out)
        self.assertFalse((self.home / "shared" / "bin" / "tool").exists())

    def test_malformed_requires_is_reported_not_crashed(self):
        bot = self.make_worker()
        for bad in ("[]", '{"skills": null}', '{"skills": "ab"}', "{nope"):
            (bot / "requires.json").write_text(bad)
            code, out = run("doctor")
            self.assertEqual(code, 1, out)
            self.assertIn("Worker: requires.json", out)
            code, out = run("share", "worker", "--repo", "a/b", "--out", str(Path(self.tmp.name) / "s"))
            self.assertEqual(code, 1, out)

    def test_adopt_fails_when_something_is_missing(self):
        self.init()
        src = Path(self.tmp.name) / "thin"
        src.mkdir()
        (src / "AGENTS.md").write_text("bot\n")
        (src / "requires.json").write_text(json.dumps({"skills": ["absent"], "helpers": ["gone"]}))
        code, out = run("adopt", str(src), "--slug", "thin")
        self.assertEqual(code, 1, out)
        self.assertIn("2 required item(s) are missing", out)

    def test_adopt_keeps_existing_helper(self):
        self.init()
        mine = self.home / "shared" / "bin" / "team-api"
        mine.parent.mkdir(parents=True)
        mine.write_text("mine\n")
        src = Path(self.tmp.name) / "inc"
        (src / "shared" / "bin").mkdir(parents=True)
        (src / "AGENTS.md").write_text("bot\n")
        (src / "shared" / "bin" / "team-api").write_text("theirs\n")
        (src / "requires.json").write_text(json.dumps({"helpers": ["team-api"]}))
        code, out = run("adopt", str(src), "--slug", "inc")
        self.assertEqual(code, 0, out)
        self.assertIn("kept yours", out)
        self.assertEqual(mine.read_text(), "mine\n")

    def test_share_bundles_symlinked_local_skill_binary_helper_and_warns_deep_state(self):
        bot = self.make_worker()
        (self.skills / "local-skill").mkdir(parents=True)
        (self.skills / "local-skill" / "SKILL.md").write_text("local\n")
        (self.skills / "local-skill" / "notes.md").write_text("dropped\n")
        (bot / ".claude" / "skills").mkdir(parents=True)
        (bot / ".claude" / "skills" / "local-skill").symlink_to(self.skills / "local-skill")
        (self.home / "shared" / "bin" / "team-api").write_bytes(b"\x7fELF\xff\xfe binary")
        (bot / "state").mkdir()
        (bot / "state" / "board.tsv").write_text("a\tb\n")
        (bot / "requires.json").write_text(json.dumps({"skills": ["team-board", "local-skill"], "helpers": ["team-api"]}))
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "worker", "--repo", "someone/worker", "--out", str(out_dir))
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        self.assertTrue((out_dir / "shared" / "skills" / "local-skill" / "SKILL.md").exists())
        self.assertIn("left out of shared/skills/local-skill: notes.md", out)
        self.assertEqual((out_dir / "shared" / "bin" / "team-api").read_bytes(), b"\x7fELF\xff\xfe binary")
        self.assertIn("⚠️ copied state/board.tsv", out)

    def test_adopt_refuses_helper_through_symlinked_folder(self):
        self.init()
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (outside / "id_key").write_text("private\n")
        src = Path(self.tmp.name) / "sneaky"
        (src / "shared").mkdir(parents=True)
        (src / "shared" / "bin").symlink_to(outside)
        (src / "AGENTS.md").write_text("bot\n")
        (src / "requires.json").write_text(json.dumps({"helpers": ["id_key"]}))
        code, out = run("adopt", str(src), "--slug", "sneaky")
        self.assertEqual(code, 1, out)
        self.assertFalse((self.home / "shared" / "bin" / "id_key").exists())

    def test_adopt_leaves_a_non_skill_folder_alone(self):
        self.init()
        (self.skills / "s").mkdir(parents=True)
        (self.skills / "s" / "mine.txt").write_text("mine\n")
        src = Path(self.tmp.name) / "withskill"
        (src / "shared" / "skills" / "s").mkdir(parents=True)
        (src / "shared" / "skills" / "s" / "SKILL.md").write_text("s\n")
        (src / "AGENTS.md").write_text("bot\n")
        (src / "requires.json").write_text(json.dumps({"skills": ["s"]}))
        code, out = run("adopt", str(src), "--slug", "withskill")
        self.assertEqual(code, 1, out)
        self.assertIn("exists but isn't a skill", out)
        self.assertEqual(sorted(p.name for p in (self.skills / "s").iterdir()), ["mine.txt"])

    def test_requires_with_bad_bytes_is_reported(self):
        bot = self.make_worker()
        (bot / "requires.json").write_bytes(b"\xff")
        code, out = run("doctor", "worker")
        self.assertEqual(code, 1, out)
        self.assertIn("requires.json is not valid JSON", out)

    def test_share_applies_hatchignore_to_symlinked_skill_and_warns_on_skill_state(self):
        bot = self.make_worker()
        ext = Path(self.tmp.name) / "ext-skill"
        ext.mkdir()
        (ext / "SKILL.md").write_text("ext\n")
        (ext / "secret-cache.txt").write_text("cache\n")
        (ext / "state.json").write_text("{}\n")
        (bot / ".claude" / "skills").mkdir(parents=True)
        (bot / ".claude" / "skills" / "ext").symlink_to(ext)
        (bot / ".hatchignore").write_text("secret-cache.txt\n")
        (bot / "requires.json").write_text(json.dumps({"skills": ["ext"]}))
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "worker", "--repo", "someone/worker", "--out", str(out_dir))
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        self.assertFalse((out_dir / "shared" / "skills" / "ext" / "secret-cache.txt").exists())
        self.assertIn("⚠️ copied shared/skills/ext/state.json", out)

    def test_private_share_can_allow_a_team_term_but_never_the_owner(self):
        self.init()
        (self.home / "hatch" / "private-terms.txt").write_text("AcmeCorp\nSecretProject\n")
        run("new-bot", "--id", "emi", "--name", "Emi", "--job", "work assistant")
        (self.home / "emi" / "rules.md").write_text("Handles AcmeCorp tickets.\n")
        out_dir = Path(self.tmp.name) / "share"
        code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out_dir), "--allow-term", "AcmeCorp")
        self.assertEqual(code, 1)
        self.assertIn("only for a private share", out)
        code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out_dir), "--private",
                        "--allow-term", "Robin")
        self.assertEqual(code, 1)
        self.assertIn("owner's names are never allowed", out)
        code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out_dir), "--private",
                        "--allow-term", "acmecorp")
        if "gitleaks is not installed" in out:
            self.skipTest("gitleaks not installed")
        self.assertEqual(code, 0, out)
        (self.home / "emi" / "more.md").write_text("SecretProject too.\n")
        out2 = Path(self.tmp.name) / "share2"
        code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out2), "--private",
                        "--allow-term", "AcmeCorp")
        self.assertEqual(code, 1)
        self.assertIn("private term 'SecretProject'", out)

    def test_doctor_skips_retired_bots_unless_named(self):
        self.init()
        run("new-bot", "--id", "old", "--name", "Old", "--job", "old job")
        reg = json.loads((self.home / "bots.json").read_text())
        reg["bots"][-1]["role"] = "retired"
        (self.home / "bots.json").write_text(json.dumps(reg))
        (self.home / "old" / "requires.json").unlink()
        code, out = run("doctor")
        self.assertNotIn("Old:", out)
        code, out = run("doctor", "old")
        self.assertIn("Old: no requires.json", out)

    def test_allow_term_refuses_owner_handles_and_names_inside_terms(self):
        self.init()
        (self.home / "hatch" / "private-terms.txt").write_text("Robin Labs\n!robex\nAcmeCorp\n")
        run("new-bot", "--id", "emi", "--name", "Emi", "--job", "work assistant")
        out_dir = Path(self.tmp.name) / "share"
        for term in ("Robin Labs", "robex", "ROBEX", " "):
            code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out_dir), "--private", "--allow-term", term)
            self.assertEqual(code, 1, (term, out))
        (self.home / "emi" / "rules.md").write_text("Ping robex.\n")
        code, out = run("share", "emi", "--repo", "a/emi", "--out", str(out_dir), "--private",
                        "--allow-term", "AcmeCorp", "--allow-term", "Typo")
        self.assertIn("'Typo' is not in the private-terms list", out)
        self.assertEqual(code, 1)
        self.assertIn("private term 'robex'", out)

    def test_owner_md_has_preferences_and_template_reads_it(self):
        self.init()
        owner = (self.home / "owner.md").read_text()
        self.assertIn("## Preferences", owner)
        self.assertEqual(hatch.read_owner(self.home)["name"], "Robin Example")
        run("new-bot", "--id", "scout", "--name", "Scout", "--job", "scout")
        agents = (self.home / "scout" / "AGENTS.md").read_text()
        self.assertIn(f"{self.home}/owner.md", agents)
        self.assertIn("t3_thread_search", agents)

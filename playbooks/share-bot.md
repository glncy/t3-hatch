# Share a bot

Turns one of the owner's bots into a public-safe repo that anyone can set up from one link.

1. Ask which bot, the GitHub repo name (`<owner>/<name>`) and whether it is public or private. A bot built for a
   team (its skills, helpers or MCP servers name the team's org) goes to a **private** repo the team can reach;
   recommend that.
   Check its `requires.json` first: everything the bot calls must be listed, or the copy arrives broken.
2. Run `hatch share <slug> --repo <owner>/<name> --out <folder>`. It:
   - copies the bot's rules (`AGENTS.md`, `personality.md`, `playbooks/`, `template/`, scripts) and leaves out
     live state and memory (flight logs, notes, logs, `memory/`, `.mcp.json`, `.env*`);
   - replaces the owner's name and bots-home paths with neutral words;
   - starts a fresh git history (one commit), so nothing from the private history goes public;
   - writes a README with the one-click T3 Code link;
   - bundles what `requires.json` lists: each skill into `shared/skills/` (from `<bots home>/shared/skills/` or
     the installed skill folders) and each helper into `shared/bin/`; a missing one blocks the share. MCP servers
     and config paths are listed in the README for the receiver to set up with their own accounts and tokens;
   - warns about data files it copied (`people.json`, `*.tsv`, `*.flag`…): live state goes in the bot's
     `.hatchignore`, then share again;
   - refuses symlinks other than `CLAUDE.md -> AGENTS.md`;
   - runs the private-data scan (including the owner's names) and `gitleaks`. A finding, or `gitleaks` not being
     installed, blocks the share.
3. Show the owner the file list and any scan findings. Read every file yourself before calling it clean: the scan
   catches patterns, not meaning.
   For a **private** team repo, the owner may allow named private terms (the team's org name, for example) with
   `--private --allow-term <term>`; every other term, the owner's names, home paths, emails, IP addresses and
   secrets still block it. The owner's names are their name and "address as" from `owner.md`, plus any line in
   `hatch/private-terms.txt` that starts with `!` (put the owner's handles and nicknames there); they can never be
   allowed, not even inside a longer term. Never use `--allow-term` for a public share.
4. **Publishing needs the owner's yes.** On yes: `gh repo create <owner>/<name> --<public|private> --source
   <folder> --push`. Never force-push.
5. Give the owner the link from the README. The receiver runs `hatch adopt <folder>`: it installs the bundled
   skills (in `~/.agents/skills`, linked into `~/.claude/skills`) and helpers, never overwriting their own, and
   lists the MCP servers and config they still need. Names in `requires.json` must be plain names (no `/` or `..`);
   bundled symlinks are refused, and `adopt` exits with ⛔ while a required skill or helper is missing.

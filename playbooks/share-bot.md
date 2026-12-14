# Share a bot

Turns one of the owner's bots into a public-safe repo that anyone can set up from one link.

1. Ask which bot, the GitHub repo name (`<owner>/<name>`) and whether it is public or private.
2. Run `hatch share <slug> --repo <owner>/<name> --out <folder>`. It:
   - copies the bot's rules (`AGENTS.md`, `personality.md`, `playbooks/`, `template/`, scripts) and leaves out
     live state and memory (flight logs, notes, logs, `memory/`, `.mcp.json`, `.env*`);
   - replaces the owner's name and bots-home paths with neutral words;
   - starts a fresh git history (one commit), so nothing from the private history goes public;
   - writes a README with the one-click T3 Code link;
   - refuses symlinks other than `CLAUDE.md -> AGENTS.md`;
   - runs the private-data scan (including the owner's names) and `gitleaks`. A finding, or `gitleaks` not being
     installed, blocks the share.
3. Show the owner the file list and any scan findings. Read every file yourself before calling it clean: the scan
   catches patterns, not meaning.
4. **Publishing needs the owner's yes.** On yes: `gh repo create <owner>/<name> --<public|private> --source
   <folder> --push`. Never force-push.
5. Give the owner the link from the README.

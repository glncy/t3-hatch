# 🐣 Hatch

**A bot maker for [T3 Code](https://t3.codes).** Hatch designs your own AI bots, builds their folders, and keeps
them healthy with checkups. Each bot does one job, sounds like itself, remembers what matters, and asks before
anything risky.

## Set it up in one click

**[Open Hatch in T3 Code](https://app.t3.codes/new?repo=glncy/t3-hatch&prompt=Hi%20Hatch%21%20Set%20yourself%20up%3A%20read%20AGENTS.md%20and%20follow%20step%200.)**

T3 Code clones this repo and opens a thread with the setup prompt ready. Press **Send**. Hatch asks a few quick
questions (one at a time), creates your bots home at `~/.t3/projects/t3-hatch-bots`, and offers to hatch your first
bot.

Prefer the terminal? Clone the repo, add it as a T3 Code project, and say "hi" to it.

## What Hatch does

| Ask Hatch… | What happens |
|---|---|
| "Make me a bot that…" | A one-screen design checked against the [rubric](rubric.md), then the bot's folder, T3 project, thread group and first thread. Hatch checks that the bot actually started. |
| "Check <bot>" | A scored checkup with before → after fixes. You pick which to apply. |
| (weekly, if you want it) | A checkup across all bots: friction, repeated mistakes, wasteful routines and Hatch updates. Silent when all is well. |
| "Share <bot>" | A public-safe copy with fresh history, private data stripped and scanned, the skills and helpers it needs bundled, and its own one-click link. |
| "Dashboard" | A local page with every bot's status, open items and last runs. |

## How it's laid out

- **This repo** holds Hatch's rules (`AGENTS.md`, `personality.md`, `rubric.md`), playbooks, the bot template, the
  shared bot protocol, and `scripts/hatch.py` (run `python3 scripts/hatch.py --help`).
- **Your bots home** (`~/.t3/projects/t3-hatch-bots`, or `$HATCH_HOME`) holds everything that's yours: `bots.json`,
  `owner.md`, your notes, and one folder per bot. Updating Hatch never touches it.

## Sharing bots with a team

Hatch itself needs no skills: anyone can open the link above and build their own bots. To give a teammate one of
*your* bots, list what it needs in the bot's `requires.json`:

```json
{"skills": ["team-board"], "helpers": ["team-api"], "mcp": ["team-tracker"], "config": ["~/.config/team/token"]}
```

"Share <bot>" bundles the skills and helpers, and its README lists the MCP servers and config to set up. Your
teammate runs `hatch adopt` on the copy: it installs what's bundled (never overwriting theirs) and tells them what
to connect with their own accounts. Share team bots to a private repo.

## Updates

Hatch checks for a new version during its weekly checkup and asks before updating. Updates only fast-forward this
folder.

## Improving Hatch

Ask Hatch to improve itself. It makes the change on a branch, runs the tests and a private-data and secret scan,
and opens a pull request. Maintainers merge; Hatch never pushes to `main` or merges its own pull request.

Tests: `python3 -m unittest discover -s tests`.

## Requirements

T3 Code, Python 3.10+, git. Optional: `gh` (sharing and pull requests) and `gitleaks` (secret scan).

## Credits

Inspired by [*dr eggbot*](https://x.ai/bot/marketplace/bots/dr-eggbot-v2) by Lauren Tan on the Grok Bot
marketplace, a bot that designs and builds other bots. Hatch's rules and rubric are written fresh for
T3 Code.

## License

[MIT](LICENSE)

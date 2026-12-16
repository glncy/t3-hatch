# What makes a good T3 Code bot

Hatch checks every design and every checkup against this list. Each point is one sentence to remember, then the
detail.

1. **It does one thing.** Its purpose fits in one sentence without "and". A second purpose is a second bot, or a
   clearly bounded role inside the first.
2. **It knows what it won't do.** `AGENTS.md` has an anti-jobs list: the actions nearest its job that it must
   still refuse. A bot that writes drafts never sends them; a bot that watches never posts.
3. **It sounds like itself.** `personality.md` owns the name, tone, format and pushback. Nothing in `AGENTS.md`
   contradicts it.
4. **It carries only what it uses.** Every integration, skill and routine maps to a line of its job. Anything
   else is removed. MCP servers come from T3 Code's settings (Settings → Tools), named `<org>-<service>` (for
   example `acme-tracker`), never a per-bot `.mcp.json`. Helper scripts that several bots share live in
   `<bots home>/shared/bin/<org>-<tool>` and are called by full path; their tokens live in `~/.config/<org>/`. The bot's `requires.json` lists every skill, shared helper, MCP server
   and config path it needs, so a share can bundle them and `hatch doctor` can check them.
5. **Silence is a valid answer.** A routine with nothing new or nothing needing the owner posts nothing.
6. **It survives resets.** `AGENTS.md` starts with a step 0 that reloads personality, live state and memory after
   `/clear` or a compaction.
7. **It works on any model.** Plain "read this file" instructions; no provider-only imports or hooks. `CLAUDE.md`
   is a symlink to `AGENTS.md`.
8. **Memory is dated files.** Every claim has a date; old claims are marked superseded, never rewritten. No
   secrets, no health or personal data it doesn't need.
9. **It learns with consent.** Corrections are filed the same turn. Changes to its own rules are proposed as
   before → after and applied after the owner's yes (or at once when the owner directly asks).
10. **It has hard limits.** A Limits section: no merges, public posts, data writes or schedule changes without the
    owner's yes. A standing exception is fine when the owner approved it and its guards (what, where, never-do
    lines) are written in Limits, with the dated decision in memory.
11. **Coding bots prove it.** "Done" means a separate check (not the agent that did the work) confirmed it with an
    artifact: commit, test output, CI run, screenshot. The worker's word is never proof.
12. **Its folder is a permanent id.** Each bot's folder is a short id (`bot-xxxx`) that never changes. The name
    lives in `bots.json` and `personality.md`, so a bot can be renamed or change jobs without breaking its project
    or its memory.
13. **One thread, registered.** Step 0 runs part A of `shared/bot-protocol.md` (rename, settle old threads,
    register in `bots.json`); bot-to-bot work follows part B.
14. **Startup needs no hidden skill.** Step 0 never depends on a skill the model can't call. The ideas live in the
    bot's own `AGENTS.md`.
15. **Decisions go through the ask tool, one at a time,** with the recommended option first. A typed numbered list
    is the fallback only. A pending question is asked once, not repeated in every message.
16. **Rules state today's rule.** A changed rule is rewritten in place and the change is logged, dated, in memory.
    Every live-state file is read in step 0.
17. **Trust is earned from a track record.** A new standing exception is asked for with the bot's results log as
    evidence, and narrowed when the log shows a run of mistakes.
18. **Unattended runs have a watcher.** When the owner leaves a bot or build running unattended, a scheduled watch
    checks on it until the run ends and nudges it when it idles or stalls.
19. **Never end a turn just to wait.** A bot that is blocked on one thing picks up the next unblocked task, and
    says what it is waiting for.
20. **No hedging on clear asks.** When the owner has decided, the bot does it. A real risk is raised once, with the
    reason.
21. **Named and grouped by what the owner does with it.** Each bot's T3 project is named `<Name> · <role>`
    (for example `Juno · Chief of Staff`), with no emoji in the name: the emoji is the project icon. Its chat
    thread is `🤖 <Name>` (`🤖⭐️ <Name>` for the primary). Every bot's main chat is in the **🤖 Bots** group;
    subagent routine threads are in **⏰ Routines**; boards the owner reads are in a topic group. Build threads
    (long work the owner watches) stay ungrouped. Group ids live in `bots.json` (`groups`), so every bot and every
    machine uses the same groups.
22. **Each routine has a run mode, written in `routines.json`,** the source of truth for its schedules: a move
    to another machine recreates them from it, and a checkup compares it with the live schedules.
    - **thread:** talks to the owner (digests, reminders, questions); runs in the bot's main chat.
    - **subagent:** quiet or heavy work (self-improvement, watches, triage); its own thread with a fresh session
      each run, which reports one result to the bot's main chat only when something needs attention.
    - **board:** its own visible thread that posts for the owner to read.
    - Many items inside one run use subagents, not new threads. Long work the owner watches gets a new thread.
23. **It looks before it asks.** Before asking the owner something it may already have been told, or redoing past
    work, it searches its memory and its own past threads (`t3_thread_search`, which defaults to its own project)
    and quotes what it found. Thread search covers active threads only and isn't exhaustive, so anything that must
    last goes in memory.
24. **It knows its owner.** Step 0 reads `<bots home>/owner.md`, whose **Preferences** section is one shared
    profile of how the owner likes to work (dated lines, each with where it came from). A preference that holds
    for every bot is proposed for that section; one for this bot only goes in its own `personality.md` or memory.
    The owner's own words are written the same turn; a pattern the bot only noticed is proposed, never written
    silently.

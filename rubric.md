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
   else is removed.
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
12. **Its folder name is permanent.** The slug is chosen before the T3 project exists and never changes. The
    display name lives in `personality.md` and can change any time.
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
21. **One group per bot.** The bot's main thread, its routine threads and the work threads it starts share one T3
    Code thread group (`groupId` in `bots.json`), so the owner sees one tidy group per bot, across projects and
    machines.
22. **Each routine runs in the right place.**
    - **Talks to the owner** (digests, reminders, questions): bound to the bot's main thread, so the owner reads
      everything from the bot in one place.
    - **Works quietly or heavily** (self-improvement, watches, triage, sweeps): its own routine thread with a fresh
      session each run, in the bot's group. The main thread stays light and free for the owner.
    - **Fans out inside a run** (checking many PRs, many files): subagents inside that run, not new threads.
    - **Long work the owner wants to watch or steer** (a build, a multi-hour task): a new thread in the bot's
      group.

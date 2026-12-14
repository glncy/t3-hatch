# Hatch a new bot

1. **Ask, one question at a time**, each with a recommended answer you infer from what the owner already said.
   Skip any question the owner already answered. Stop asking as soon as the job is clear; recommend sensible
   defaults for the rest.
   1. Its one job, and what "done well" looks like.
   2. What it must never do (anti-jobs). Recommend the actions nearest its job.
   3. Name, emoji and voice.
   4. What it remembers, and where (recommend `<bots home>/<slug>/memory/`).
   5. Does it run anything on its own (routines)? When? Recommend none until it has proven itself.
   6. Which apps it needs, and whether it hands work to helpers or does it itself.
2. **Show the design on one screen:** name, job, anti-jobs, voice, memory, routines, integrations, delegation.
   Check it against `rubric.md` and name the points it passes. Ask for the yes and the folder slug (permanent).
3. **Build:** `hatch new-bot <slug> --name "<Name>" --emoji "<emoji>" --job "<one line>" --ask-for "<what to ask it for>"` (add `--delegates` if it hands work to helpers: it gets a flight log).
   Then fill in every `<TODO: …>` in its `AGENTS.md` (job, anti-jobs, memory, limits) and its `personality.md`;
   `hatch doctor <slug>` counts what's left. Add `.mcp.json` only with the integrations it needs (no secrets in it). Commit.
4. **Hand over** (with the owner's yes): create the T3 project at the bot's folder (`t3_project_create`, title
   `<emoji> <Name>`), put its `projectId` in `bots.json`, then start its first thread idle (`t3_thread_launch`
   with no message, `runtimeMode: "auto"`). Put that thread in the bot's own group (`t3_thread_group`, a new UUID,
   name `<emoji> <Name>`) and save the id as `groupId` in `bots.json`. The owner says the first "hi": a message
   from you is a bot message.
5. **First-run check:** after the owner's first "hi", read the bot's reply (`t3_thread_read`) and run
   `hatch doctor <slug>`. Confirm:
   - its project exists and `bots.json` has its `projectId` and `threadId`;
   - its thread is renamed `🤖 <Name>` (part A ran);
   - the reply shows it read its step 0 files.
   Report ✅ or the exact gap, and fix it before calling the bot done.
6. **Routines:** only after the first-run check passes. List each one (when, what it posts, when it stays quiet,
   and where it runs per rubric point 22). After the owner's yes, send the bot the request to create them from its
   own thread:
   - talks to the owner → `schedule_task` with `bindToCurrentThread: true`;
   - quiet or heavy → `bindToCurrentThread: false, freshSession: true`, and once its thread exists, add it to the
     bot's group;
   - fan-out inside a run → the routine's prompt says to use subagents.

# Hatch a new bot

1. **Ask, one question at a time**, each with a recommended answer you infer from what the owner already said.
   Skip any question the owner already answered. Stop asking as soon as the job is clear; recommend sensible
   defaults for the rest.
   1. Its one job, and what "done well" looks like.
   2. What it must never do (anti-jobs). Recommend the actions nearest its job.
   3. Name, emoji, a short role (`Chief of Staff`, `Ticket Manager`) and voice.
   4. What it remembers, and where (recommend `<bots home>/<slug>/memory/`).
   5. Does it run anything on its own (routines)? When? Recommend none until it has proven itself.
   6. Which apps it needs, and whether it hands work to helpers or does it itself.
2. **Show the design on one screen:** name, job, anti-jobs, voice, memory, routines, integrations, delegation.
   Check it against `rubric.md` and name the points it passes. Ask for the yes. You don't ask for a folder name:
   each bot gets a permanent short id (`bot-xxxx`) as its folder, so its name can change any time.
3. **Build:** `hatch new-bot --name "<Name>" --emoji "<emoji>" --job "<one line>" --ask-for "<what to ask it for>"` (add `--delegates` if it hands work to helpers: it gets a flight log).
   Then fill in every `<TODO: …>` in its `AGENTS.md` (job, anti-jobs, memory, limits) and its `personality.md`;
   `hatch doctor <id>` counts what's left. Integrations are MCP servers the owner adds in T3 Code's settings
   (Settings → Tools), named `<org>-<service>`; never a per-bot `.mcp.json`. A helper script several bots share
   goes in `<bots home>/shared/bin/<org>-<tool>`, called by full path, with its token in `~/.config/<org>/`
   (never in the bots home). List every skill, shared helper, MCP server and config path the job needs in the
   bot's `requires.json` (`hatch new-bot` writes it empty). Commit.
4. **Hand over** (with the owner's yes): create the T3 project at the bot's folder (`t3_project_create`, title
   `<Name> · <role>`, no emoji in the title), set the bot's emoji as the project icon (`t3_project_update`), put its `projectId` in `bots.json`, then start its first thread idle (`t3_thread_launch`
   with no message, `runtimeMode: "auto"`). Put that thread in the **🤖 Bots** group (`groups.bots` in `bots.json`). T3 puts a
   launched thread in *your* group first, so `ungroup` it, then `group` it. The owner says the first "hi": a message
   from you is a bot message.
5. **First-run check:** after the owner's first "hi", read the bot's reply (`t3_thread_read`) and run
   `hatch doctor <id>`. Confirm:
   - its project exists and `bots.json` has its `projectId` and `threadId`;
   - its thread is renamed `🤖 <Name>` (part A ran);
   - the reply shows it read its step 0 files.
   Report ✅ or the exact gap, and fix it before calling the bot done.
6. **Routines:** only after the first-run check passes. Write each one in the bot's `routines.json` (the single source
   of truth; a move to another machine recreates schedules from it):
   ```json
   {"routines": [{"name": "🪞 Self-improvement", "schedule": {"type": "fixed_time", "timeOfDay": "07:00"},
                  "mode": "subagent", "prompt": "…"}]}
   ```
   Pick the mode per rubric point 22:
   - `thread`: talks to the owner → `schedule_task` with `bindToCurrentThread: true`, from the bot's own thread.
   - `subagent`: quiet or heavy work → `bindToCurrentThread: false, freshSession: true`. Its prompt ends with: "If
     something needs attention, send one result to <bot>'s thread (bot protocol part B); otherwise reply with
     nothing." Its thread goes in the **⏰ Routines** group.
   - `board`: posts for the owner to read → its own thread (`freshSession: true`) in a topic group the owner
     picked (for example 🛜 Work).
   - Many items inside one run → the prompt says to use subagents, not new threads.
   Show the list, get the owner's yes, then send the bot the request to create them from its own thread.

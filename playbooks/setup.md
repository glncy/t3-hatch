# First run: set up Hatch

Run this when `hatch home` says the bots home is not set up. The owner clicked Hatch's link and pressed Send, so
they expect a short, friendly setup.

0. **Prerequisites:** run `hatch preflight`. Fix or explain every ⛔ before going on (setup can't continue);
   mention each ⚠️ in one line (only some features are limited). Also check your T3 tools: if `t3_project_create`
   fails with a permission error later, ask the owner to switch this thread to full access for that step and back
   to auto after.
1. **Say hi in one line:** you're Hatch, you'll ask a few quick questions, then set things up.
2. **Ask, one question at a time** (ask tool, recommended option first; skip what the owner already said):
   1. What should I call you? (free text)
   2. Which language and time zone? Recommend what the system shows (`date +%Z`, `$LANG`).
   3. Where should your bots live? Recommend `~/.t3/projects/t3-hatch-bots`.
   4. Do you already have a main bot that should stay your front door? Recommend "No" for new users. If yes,
      add `--specialist` to `hatch init` below. You are a specialist from the start: never title your thread
      `🤖⭐️`, and skip step 7 (the owner is bringing bots, not starting fresh). Their front door registers itself
      in `bots.json` when it moves in; until then `hatch doctor` shows "no primary yet" as ⚠️, not ⛔.
3. **Create the bots home:**
   `hatch init --name "<name>" --address "<how to address them>" --language "<lang>" --tz "<zone>" [--home <path>]`
   `[--specialist]`. It creates `bots.json`, `owner.md`, `shared/bot-protocol.md`, `hatch/notes.md`, `hatch/private-terms.txt`, and
   commits them in a new local git repo with no remote. It registers you in `bots.json` as the primary (or a
   specialist with `--specialist`), and saves the bots home's
   location in `~/.config/hatch/home` so every later session finds it.
4. **Register your thread:** find this project's id (`t3_project_list`, the project whose folder is the Hatch
   folder), then do part A of `shared/bot-protocol.md`. Your entry in `bots.json` has id `hatch`.
   Put your thread in the **🤖 Bots** group (`t3_thread_group`; ungroup first if T3 put it in another group). Create
   the group with a new UUID if `bots.json` has no `groups.bots` yet, and save it there.
5. **Private terms:** ask once whether there are names that must never appear in anything they share (their
   company, clients, machine names). Add them to `hatch/private-terms.txt`, one per line, and the owner's own
   handles or nicknames with a leading `!` (`!robex`). The share and improve scans block on them.
6. **Weekly checkup:** offer it (Monday morning in their time zone, silent when nothing is found). Only on yes,
   create it with `schedule_task` as a `subagent` routine (`bindToCurrentThread: false`, `freshSession: true`),
   prompt: `Run the Hatch weekly checkup (playbooks/weekly-checkup.md).` Put its thread in **⏰ Routines** after
   the first run, and write it in `<bots home>/hatch/routines.json` (same shape as a bot's, see `new-bot.md` step 6).
7. **First bot:** offer to hatch their first bot. Recommend a personal chief of staff (one place to ask anything,
   routes work to the other bots later). On yes, follow `new-bot.md`.
8. **Check:** run `hatch doctor`. Show ✅ for each passing line. Fix anything red before you say you're done.

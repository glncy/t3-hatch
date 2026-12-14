# First run: set up Hatch

Run this when `hatch home` says the bots home is not set up. The owner clicked Hatch's link and pressed Send, so
they expect a short, friendly setup.

1. **Say hi in one line:** you're Hatch, you'll ask a few quick questions, then set things up.
2. **Ask, one question at a time** (ask tool, recommended option first; skip what the owner already said):
   1. What should I call you? (free text)
   2. Which language and time zone? Recommend what the system shows (`date +%Z`, `$LANG`).
   3. Where should your bots live? Recommend `~/.t3/projects/t3-hatch-bots`.
3. **Create the bots home:**
   `hatch init --name "<name>" --address "<how to address them>" --language "<lang>" --tz "<zone>" [--home <path>]`
   It creates `bots.json`, `owner.md`, `shared/bot-protocol.md`, `hatch/notes.md`, `hatch/private-terms.txt`, and
   commits them in a new local git repo. It registers you in `bots.json` as the primary, and saves the bots home's
   location in `~/.config/hatch/home` so every later session finds it.
4. **Register your thread:** find this project's id (`t3_project_list`, the project whose folder is the Hatch
   folder), then do part A of `shared/bot-protocol.md`. Your entry in `bots.json` is `hatch`.
5. **Private terms:** ask once whether there are names that must never appear in anything they share (their
   company, clients, machine names). Add them to `hatch/private-terms.txt`, one per line. The share and improve
   scans block on them.
6. **Weekly checkup:** offer it (Monday morning in their time zone, silent when nothing is found). Only on yes,
   create it with `schedule_task` from this thread, prompt: `Run the Hatch weekly checkup (playbooks/weekly-checkup.md).`
7. **First bot:** offer to hatch their first bot. Recommend a personal chief of staff (one place to ask anything,
   routes work to the other bots later). On yes, follow `new-bot.md`.
8. **Check:** run `hatch doctor`. Show ✅ for each passing line. Fix anything red before you say you're done.

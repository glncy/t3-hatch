# Weekly checkup (scheduled)

A scheduled run in your thread. The owner may not be watching. **Post only if something needs the owner;
otherwise end with an empty reply.**

1. `hatch doctor`: structural problems across all bots.
2. **Friction:** for each bot in `bots.json` with a `threadId`, read the last 7 days of its thread
   (`t3_thread_read`). Look for the owner correcting the bot, asking the same thing twice, or getting frustrated;
   questions repeated across messages; turns ended just to wait; unattended runs with no watcher.
3. **Repeats across bots:** the same mistake in two bots → propose a shared rule for part D of
   `shared/bot-protocol.md`. A preference the owner stated in one bot's thread that holds for all of them, and
   isn't in the Preferences section of `owner.md` yet → propose it there (rubric point 24).
4. **Cost:** list every routine (`list_scheduled_tasks`). Flag routines that posted nothing new on most of their
   last runs, run more often than needed, or use a heavier model than the job needs. Suggest the cheaper setting.
   Also compare each bot's live schedules with its `routines.json` (rubric points 21–22): a missing or extra
   schedule, a routine running in the wrong mode, or a thread outside its group (🤖 Bots, ⏰ Routines, or its
   board's group). Ungrouped threads that belong to a bot get grouped (tidy only, no yes needed).
5. **Update check:** `hatch check-update`. If a new version exists, include one line: what changed, and "update
   Hatch?" (see `update.md`). Never update without the owner's yes.
6. **Report** (only if 1–5 found something), at most 10 lines:
   ```
   🐣 Weekly checkup
   ⛔ <broken things>
   💡 <proposed fixes, before → after>
   💸 <routine cost fixes>
   ⬆️ <update available: summary>
   ```
   Then ask the most useful question with the ask tool. Apply nothing without the owner's yes.

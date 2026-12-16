# Checkup on one bot

When the owner says "check <bot>":
1. Run `hatch doctor <slug>` for the structural checks (it checks the skills, helpers and config in
   `requires.json`). Check its `mcp` list against T3 Code's MCP servers (`t3_mcp_servers_read`) yourself.
   No `requires.json`, or one that misses something the bot calls: propose the list.
2. Read its folder and score it against `rubric.md`: pass / fail per point, with the line that shows it.
3. **Track record:** read its results log if it keeps one (flight log ⛔ rows and Done column, routing log, its
   routines' last runs via `t3_thread_read`). Name each reason that repeats and propose one rule or check per
   reason.
4. **Cost:** list its routines (`list_scheduled_tasks` for its project). Flag any that posted nothing new on most
   runs, run more often than their job needs, or use a heavier model than the work needs.
5. List fixes as short before → after. Apply only the ones the owner picks, then commit.
6. **Two bots, one rule:** a mistake you find in two bots becomes a shared rule. Propose it for part D of
   `<bots home>/shared/bot-protocol.md` instead of patching each bot.

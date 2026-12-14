# Bot dashboard

1. Run `hatch dashboard`. It writes `<bots home>/dashboard/index.html`: one card per bot with its role, job, last
   thread update, open items from its flight log (❓ and ⛔ rows) and whether its core files exist. Run
   `hatch doctor` for the full health check.
2. To add live data the script can't see (last routine runs, running threads), read it with `t3_thread_list` and
   `list_scheduled_tasks`, save it as `<bots home>/dashboard/live.json`, and run `hatch dashboard` again. The page
   shows it.
3. Show the page with T3 Code's HTML preview (pass the file path), or the owner can use the **Dashboard** action in
   this project.
4. Keep it local. The page holds the owner's data, so never publish it.

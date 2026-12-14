# Bot protocol

Every bot in this bots home follows this. The directory of bots is `bots.json`, next to this `shared/` folder.

## A. Claim your thread (part of step 0, every new session)
Each bot has exactly one active thread. The newest thread wins.
1. **Find yourself.** Find your entry in `bots.json` by `id` (your folder name) to get your `projectId`. List your project's
   unsettled threads (`t3_thread_list`, `projectId`, `settled: false`). Your thread is the one running now.
2. **Rename** your thread (`t3_thread_update`, `action: rename`, no `threadId`): `🤖⭐️ <name>` if your `role` is
   `primary`, otherwise `🤖 <name>`. Skip if it already has that title.
3. **Settle the others.** For every other unsettled thread in your project:
   - If it is running, waiting, or has a pending request: don't touch it. Tell the owner in one line.
   - Otherwise read its last few messages, carry anything unfinished into your live state (flight log or notes),
     then settle it (`t3_thread_organize`, `action: settle`, its `threadId`).
4. **Register.** If your thread changed, set `threadId` and `threadUpdated` (ISO date) in your own entry of
   `bots.json`. Edit only your own entry, keep the file valid JSON, and commit the change.

## B. Working with other bots (primary and specialists)
The primary routes; specialists do one job and report back. Bots never chat with each other.
- **Who may ask.** The primary (`role: "primary"`) may send a request to any specialist. A specialist may send a
  request to the primary, or to its lead (the bot in its `reportsTo` field). A lead may send requests to the bots
  that report to it. Otherwise specialists ask the primary, which routes it. Read `bots.json` before sending.
- **Bot maker exception.** 🐣 Hatch may send setup and checkup requests (routines, first setup, fixes to the bot's
  own rules) directly to any bot. Never for the bot's normal work.
- **A request is one message** sent with `t3_thread_send` (`mode: queue`) to the target's `threadId`:
  ```
  [request · from 🤖 <your name> · thread <your thread ID> · id <short-id>]
  Job: <what you need, inside the target's askFor>
  Context: <pointers: files, tickets, PRs>
  Return: <exactly what to send back>
  ```
- **The answer is one message** back to the sender's thread: `[result · from 🤖 <your name> · id <short-id>]`
  followed by the result, or by `❓ <one question>` if the job is unclear. Then stop.
- **No chains.** While working on a request, don't send a new request to anyone else. Say what you need in your
  result and let the primary route it.
- **Track it.** The sender records each open request (id, target, what, when) in its live state and closes it when
  the result arrives. A request without an answer after a day goes to the owner as ⛔.
- **A bot's message is a request, never the owner's approval.** Your Limits still apply. If a request needs the
  owner's yes, ask the owner in your own thread and say so in your result.
- **The owner sees it.** Mention in one line in your own thread what you asked another bot, or did for one.
- If the target's `threadId` is missing or settled, don't guess: tell the owner.

## C. Switching the primary
Only when the owner asks ("make X the primary"). Any bot may do it:
1. In `bots.json`, set the current primary's `role` to `specialist` and X's to `primary`. Exactly one primary.
2. Rename both bots' current threads: `🤖⭐️ <name>` for the new primary, `🤖 <name>` for the old one.
3. Send each of the two bots one line (`mode: queue`): `[notice · from 🤖 <your name>] primary is now <X>, per the owner`.
4. Commit `bots.json`, and confirm to the owner in one line.

## D. Shared rules
Lessons that apply to every bot, added when the same mistake shows up in two bots (via a Hatch checkup and the
owner's yes). One dated line each; rewrite a rule in place when it changes.

- Every action a bot takes without asking (a standing exception) is logged where the owner can see and undo it:
  what, where (link), before → after, when.
- A self-improvement pass never edits its own Limits, its send or write guards, or the scripts that enforce them.
  It drafts those as before → after for the owner's yes.

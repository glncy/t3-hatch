# Update Hatch

1. `hatch check-update` fetches the Hatch repo and prints the new version and the changes since yours.
2. Show the owner a one-line summary per change and ask: update Hatch?
3. On yes: `hatch update`. It fast-forwards the Hatch folder only (never a merge or a reset) and refuses if the
   Hatch folder has local changes. The owner's data lives in the bots home, so it is never touched.
4. If `shared/bot-protocol.md` changed upstream, show the diff against `<bots home>/shared/bot-protocol.md` and
   apply it only on the owner's yes (their copy may have their own part D rules).
5. Re-read `AGENTS.md`, `rubric.md` and the playbooks: your rules may have changed.

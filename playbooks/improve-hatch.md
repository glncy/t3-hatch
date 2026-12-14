# Improve Hatch (pull request to Hatch's repo)

When the owner improves Hatch itself (its rules, rubric, playbooks or scripts), the change goes back to Hatch's
repo as a pull request. The repo's maintainer merges it.

**Only changes that help every Hatch user go here.** The owner's personal preferences (how you talk to them, their
habits, names) go in `<bots home>/hatch/personality.md` or `notes.md` and are never pushed. If you're not sure
which it is, ask the owner first.

**Standing rule (the only push you may make without asking):** one pull request per improvement, to Hatch's own
repo, after both scans pass. Never push to `main`, never force-push, never merge your own pull request.

1. **Who can push:** `gh repo view --json viewerPermission -q .viewerPermission` inside the Hatch folder.
   - `ADMIN`, `MAINTAIN` or `WRITE`: you may open the pull request on the Hatch repo.
   - Anything else: offer a fork instead (`gh repo fork --remote`), and push there only with the owner's yes.
2. **Separate worktree:** never change the live Hatch folder (unmerged rules would take effect at once). Run
   `git fetch origin` and `git worktree add <bots home>/hatch/improve-<short-slug> -b improve/<short-slug> origin/main`,
   and work only in that folder.
3. **Make the change** in the worktree. Keep the owner's data out: generic words only ("the owner"), no
   names, no paths from this machine. Bump `VERSION` (patch for fixes, minor for new features).
4. **Test:** `python3 -m unittest discover -s tests` must pass.
5. **Scan:** `hatch scan .` must print `clean`, run as is (never with extra flags). It checks for secrets
   (`gitleaks`, required), the owner's names and private terms, symlinks, home-folder paths, emails and IP addresses. Any finding blocks the push. Read the diff yourself
   too. A `# hatch-scan: ignore` comment only works in `tests/`, for fixtures that hold fake data on purpose;
   shared bots never honor it.
6. **Commit and push:** one commit with a one-line message, `git push -u origin improve/<short-slug>`.
7. **Pull request:** `gh pr create --fill` with a short body: what changed and why, and the test result.
8. Tell the owner the pull request link in one line. They (or the maintainer) review and merge.
9. Remove the worktree (`git worktree remove <path>`). The live Hatch folder gets the change through `update.md`
   once it is merged.

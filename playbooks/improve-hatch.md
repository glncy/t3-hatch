# Improve Hatch (pull request to Hatch's repo)

When the owner improves Hatch itself (its rules, rubric, playbooks or scripts), the change goes back to Hatch's
repo as a pull request. The repo's maintainer merges it.

**Standing rule (the only push you may make without asking):** one pull request per improvement, to Hatch's own
repo, after both scans pass. Never push to `main`, never force-push, never merge your own pull request.

1. **Who can push:** `gh repo view --json viewerPermission -q .viewerPermission` inside the Hatch folder.
   - `ADMIN`, `MAINTAIN` or `WRITE`: you may open the pull request on the Hatch repo.
   - Anything else: offer a fork instead (`gh repo fork --remote`), and push there only with the owner's yes.
2. **Branch:** `git switch -c improve/<short-slug>` from an up-to-date `main` (`git pull --ff-only`).
3. **Make the change** in the Hatch folder. Keep the owner's data out: generic words only ("the owner"), no
   names, no paths from this machine. Bump `VERSION` (patch for fixes, minor for new features).
4. **Test:** `python3 -m unittest discover -s tests` must pass.
5. **Scan:** `hatch scan .` must print `clean`. It checks for secrets (`gitleaks`, if installed), the owner's
   private terms, home-folder paths, emails and IP addresses. Any finding blocks the push. Read the diff yourself
   too. A `# hatch-scan: ignore` comment is allowed only on test fixtures that hold fake data on purpose; shared
   bots never honor it.
6. **Commit and push:** one commit with a one-line message, `git push -u origin improve/<short-slug>`.
7. **Pull request:** `gh pr create --fill` with a short body: what changed and why, and the test result.
8. Tell the owner the pull request link in one line. They (or the maintainer) review and merge.

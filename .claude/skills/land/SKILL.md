---
name: land
description: Finish a piece of work on Marrow by committing it and pushing it straight to origin/main, after bringing in new work from origin/main and making sure lint and tests pass. Use it whenever the user says to land, ship, finish or push the work, "commit and push", or "get this onto main", even if they don't name the skill. Marrow doesn't use pull requests, so use this instead of opening one. Use it only when the user asks, because finishing a task is not by itself a request to land it.
---

# Land

Work on Marrow goes straight to `origin/main`, with no pull request. So nobody looks at it between here and `main`, and the checks below are the only gate. What reaches `main` must be exactly what passed them.

Being asked to land is permission to commit and push this work. Don't ask again unless something below says to.

## 1. Commit

Look at `git status` and `git diff`, then stage the files that belong to this work by name. Other sessions and the user may have edits here too. Leave those alone and say so at the end.

If everything is already committed, go on.

Write the message like the ones in `git log`: a plain sentence saying what changed for someone using Marrow, then a short paragraph on why, if it isn't obvious. Keep the attribution line that your instructions give.

## 2. Bring in new work

```bash
git fetch origin
git log --oneline HEAD..origin/main   # new on main
git log --oneline origin/main..HEAD   # about to land
```

Everything in the second list will land. If it has commits that aren't part of this work, ask first.

If the first list isn't empty, run `git rebase origin/main`. If edits that aren't yours stop the rebase, ask what to do with them; don't stash or discard them. Fix a conflict if it is clear what both sides meant. If not, run `git rebase --abort` and ask.

## 3. Check

```bash
mise run lint
mise run test
```

They don't depend on each other, so run them at the same time. Lint fails on warnings, not on advice.

**Skip a check that has already passed on this same code**, in this session. Committing doesn't change the code, so a pass from just before the commit counts. It no longer counts if, since then:

- any code, test or build file was edited, or
- the rebase brought in new commits that touch any. Two changes can each pass alone and fail together, even without a conflict.

Changes only to `docs` or other Markdown don't need the checks again. If you can't tell whether a check ran on this code, run it.

If one fails, don't push. Fix it if this work caused it, commit the fix, and check again. If it looks unrelated or comes and goes, show the user the failure and let them decide.

## 4. Push

```bash
git push origin HEAD:main
```

This works from a worktree, whatever its branch is called. If it is rejected because `main` has moved, go back to step 2. Never force it: that would delete someone else's work.

Then run `git fetch origin` and confirm that `git rev-parse HEAD origin/main` prints the same commit twice.

## 5. Report

Say in a few lines which commits landed, whether new work came in from `main`, and whether the checks ran now or had already passed. Mention anything left uncommitted.

Leave the user's main checkout and installed app as they are. If the app changed, say that they need to pull there and run `mise run install` to get it.

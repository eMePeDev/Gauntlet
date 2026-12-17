---
name: public-push-check
description: 'Before pushing to a public repository, or before turning on GitHub issue sync, check what is about to become public — local home paths, e-mail addresses, private IPs and local hostnames in the added lines, and author identities never published before — and report them with file and line for the user to decide. Read-only: it never pushes or rewrites. Use before every `git push` to a public remote, before `gauntlet sync`/`link` or setting `[github] issues = true`, and when the user says "pode dar push", "push", "publish this", "is it safe to push", "tem algo pessoal no diff?".'
user-invocable: true
---

# public-push-check — what is about to become public

Goal: nothing personal or machine-specific leaves the machine by
accident. The check reads and reports; what to do about a finding is the
user's decision. Credentials are not re-checked here: the pre-push hook's
`secret-scan` gate (`gauntlet verdict --stage prepush`) already does that.

## When to use

Right before `git push` to a remote, and before the first `gauntlet
sync`/`gauntlet link` of a feature or enabling `[github] issues = true` in
`themis.toml` (sync publishes the feature's spec, plan and task list to
the issue).

## Steps

Every command here only reads. Run them from the project root.

1. **Is the remote public?** Find the push remote and branch
   (`git rev-parse --abbrev-ref --symbolic-full-name @{u}`, else
   `origin/<current branch>`), its GitHub repository
   (`git remote get-url <remote>`), then
   `gh repo view <owner>/<name> --json visibility -q .visibility`.
   Not `PUBLIC` → say so and stop: nothing to check. No `gh`, or not a
   GitHub remote → ask the user whether it is public.
2. **What would be published.** `git fetch <remote>` (read-only for the
   working tree), then `BASE=<remote>/<branch>` when it exists, else the
   whole history (`BASE=$(git hash-object -t tree /dev/null)`). List the
   commits with `git log --oneline "$BASE"..HEAD` and write the added
   lines with their location:

   ```sh
   git diff -U0 "$BASE" HEAD | awk '
     /^\+\+\+ b\//            { f = substr($0, 7); next }
     /^@@/                    { split($3, a, /[+,]/); n = a[2]; next }
     /^\+/ && !/^\+\+\+/      { print f ":" n ": " substr($0, 2); n++ }
   ' > "$TMPDIR/added.txt"
   ```

   With issue sync on, add the `spec.md`, `plan.md` and `tasks.md` of
   every feature that has an `issue` in `core/state.json` (scan them
   whole: their content goes to the issue).
3. **Scan** `added.txt` (and those documents) with `grep -nE`:
   - home paths: `/Users/[^/ ]+`, `/home/[^/ ]+`, `[A-Za-z]:\\Users\\`,
     and the literal value of `$HOME` and of `whoami`;
   - e-mail addresses: `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}`,
     ignoring the reserved `example.com`/`example.org`/`example.net`
     domains and GitHub `noreply` addresses;
   - private IPs and local names: `10\.[0-9]+\.[0-9]+\.[0-9]+`,
     `192\.168\.[0-9]+\.[0-9]+`, `172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+`,
     and host names ending in `.local` or `.lan`.
   A placeholder such as `/Users/<name>` in documentation is not a
   finding; a real user name is.
4. **Author identities.** New ones:
   `git log --format='%an <%ae>%n%cn <%ce>' "$BASE"..HEAD | sort -u`,
   compared with the same for `"$BASE"` (the history already public).
   Report an identity not in the public history as **new**. Also report,
   as **already public**, an identity whose e-mail contains a private IP
   or a local host name (git builds one from the machine's name when
   `user.email` is unset) — the fix is the user's: `git config
   user.email <address>` for future commits.
5. **Report** each finding as `file:line: <kind>: <the matched text>`,
   grouped by kind, then stop and ask the user what to do. Or say
   plainly: "nothing found in <n> commits / <m> added lines".

## Never

- Push, force-push, amend, rebase or rewrite history — even to remove a
  finding. Propose it; the user decides.
- Post findings anywhere outside this conversation (issue, PR, chat).
- Skip the check because the same identity or path was published before
  without being asked: report it as already public.

## Done when

The user has seen either "nothing found" or every finding with its file
and line, and decided.

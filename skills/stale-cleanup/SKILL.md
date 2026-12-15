---
name: stale-cleanup
description: Clean up stale branches (remote AND local) and stale PRs in a GitHub repo. Finds (1) branches whose PR was merged or closed a while ago with no open PR left, (2) local branches in the clone whose work already landed, and (3) open PRs with no activity for a while — tags the author asking if still relevant, then closes + deletes after a grace period with no response. Default is a dry-run report; nothing is touched without --execute. Use this whenever the user says "clean up stale branches", "delete old branches", "prune my local branches", "stale PRs", "close abandoned PRs", "sweep old PRs", "repo cleanup", "how many dead branches do we have", or otherwise wants to find or remove dead branches / abandoned pull requests in a repo.
argument-hint: "[--repo owner/name] [--all] [--execute] [--branch-age 14] [--pr-age 14] [--grace 7]"
allowed-tools: Bash, Read, AskUserQuestion
---

# Stale cleanup

sweep a repo for dead branches and abandoned PRs. two targets, two lifecycles:

1. **stale branches** — the PR for the branch was merged or closed ≥ `branch-age` days ago and no open PR uses the branch. action: delete the branch (remote, and local when running from a clone).
2. **stale PRs** — open PR with no activity (commits, reviews, comments) for ≥ `pr-age` days. two-step action:
   - step 1: post a comment tagging the author, asking if it's still relevant.
   - step 2: on a later run, if ≥ `grace` days passed since that comment and there's still no activity, close the PR and delete its head branch.

## flags

- `--repo owner/name` — target repo. default: the repo of the cwd (`gh repo view --json nameWithOwner`). if cwd isn't a git repo and no --repo given, ask.
- `--all` — sweep the whole repo. default is only the current user's stuff: branches whose closed PR was authored by them, PRs they authored. get the login via `gh api user -q .login`.
- `--execute` — actually do it. without this flag the skill is a pure report: no deletions, no comments, no closes. this is the safety gate, so respect it strictly — in dry-run mode every gh call must be read-only.
- `--branch-age N` (default 14), `--pr-age N` (default 14), `--grace N` (default 7) — thresholds in days.

## finding stale branches

one paginated GraphQL query gets every branch, its tip commit author, and its NEWEST associated PR — no N+1 calls, no search-API 1000-result cap, and branch reuse is handled for free (you always see the most recent PR, so a branch whose latest PR is open or belongs to someone else is correctly skipped):

```
gh api graphql -f owner={o} -f repo={r} -f query='
query($owner:String!,$repo:String!,$cursor:String){
  repository(owner:$owner,name:$repo){
    refs(refPrefix:"refs/heads/",first:100,after:$cursor){
      pageInfo{hasNextPage endCursor}
      nodes{
        name
        target{... on Commit{committedDate author{user{login}}}}
        associatedPullRequests(last:1){
          nodes{number state closedAt mergedAt isDraft author{login}}
        }
      }
    }
  }
}'
```

loop with `-f cursor=<endCursor>` until `hasNextPage` is false (a 1000-branch repo is ~10 calls). the first call must OMIT the cursor variable entirely — `-f cursor=""` is not GraphQL null and returns nothing. do NOT use `gh pr list --author` to drive this — it goes through the search API which silently caps at 1000 results and old branches fall out of the window.

then classify each branch:

1. drop the default branch (`gh repo view --json defaultBranchRef`), protected branches (`gh api repos/{o}/{r}/branches --paginate -q '.[] | select(.protected) | .name'`), and long-lived names (master, main, develop, release/*, staging, production).
2. a branch is stale when its newest PR is CLOSED or MERGED with `closedAt` ≥ branch-age days ago AND the branch tip is not newer than that close — compare `target.committedDate` (already in the query) against `closedAt`. a tip newer than the PR close means the branch was reused after the PR (new commits, no new PR yet); report it as "reused after PR, skipped", never delete it. a branch whose newest PR is OPEN is never a candidate.
3. without `--all`, keep only branches whose newest PR author is the current user.
4. branches with no PR at all are never deleted — they might be WIP that never reached a PR. the tip commit author lets you attribute them though, so report the user's own no-PR branches as a distinct "no PR, skipped (yours)" line instead of one anonymous count.

deletion (only with `--execute`): `git push origin --delete <branch>` from a clone, or `gh api -X DELETE repos/{o}/{r}/git/refs/heads/<branch>`. if a delete fails because the branch is gone already or protected, note it and move on.

## local branches

when running from a clone, also sweep local branches — they outlive their remote counterparts and pile up fastest. a local branch is stale by the same rule: its newest PR is merged/closed ≥ branch-age days ago. also treat as stale: branches fully merged into the default branch even without a PR — compare against `origin/<default>` (run `git fetch origin <default>` first; fetching is fine even in dry-run), since local master can lag and `git branch --merged master` would under-report. safe direction either way.

finding PRs for local branches:

- branches that still exist on the remote are already covered by the GraphQL data above.
- local-only branches (remote deleted) need a per-branch lookup. `gh pr list --head <branch> --state all --json number,state,closedAt,author` works but is one call per branch — fine for a handful, slow past ~30. for big sweeps batch them with aliased GraphQL searches, ~25 per call:

  ```
  query { b0: search(query:"repo:{o}/{r} type:pr head:branch-name", type:ISSUE, first:5){ nodes{... on PullRequest{number state closedAt author{login} headRefName headRepository{nameWithOwner}}} } b1: search(...) ... }
  ```

  `head:` matches by ref name, which can cross-match same-named branches from forks — that's why `first:5` plus fields to verify: only accept PRs whose `headRefName` equals the branch exactly and whose `headRepository` is `{o}/{r}` itself, then take the newest. an unverified match can mark the wrong branch stale. and the tip-vs-closedAt guard from the remote sweep applies here too, against the LOCAL tip (`git log -1 --format=%cI <branch>`) — a local branch with unpushed commits newer than the PR close is reused work, not garbage.

- the "mine" scope filter doesn't apply to local branches — everything in the user's own clone is theirs to clean regardless of who authored the PR. just flag foreign-PR branches in the report so it's not surprising.

deletion and reporting:

- never touch the currently checked-out branch or the default branch.
- delete with `git branch -D` (only with `--execute`) — `-d` refuses squash-merged branches even though the code landed, so `-D` is the practical choice; the merged/closed-PR check above is the real safety, and reflog keeps it recoverable for ~90 days anyway.
- report local and remote candidates in separate sections — deleting a local branch is low stakes, deleting a remote one affects everyone.

## finding stale PRs

1. candidates: `gh pr list --state open --limit 1000 --json number,title,author,updatedAt,url,isDraft`, then filter by `updatedAt` older than today minus pr-age. no `--search` — that routes through the search API and its 1000-result cap. if the result count equals the limit you hit truncation: page the rest via GraphQL (`pullRequests(states:OPEN, first:100, after:...)`) rather than silently reporting a partial sweep. `updatedAt` is a proxy for activity (it bumps on labels too), which is fine — it only makes the skill more conservative.
2. without `--all`, keep only PRs authored by the current user. with `--all`, everything — that's the point of tagging authors.
3. skip drafts by default: a draft is an explicit "not ready", not abandonment. mention them in the report as "draft, skipped".
4. classify each candidate in its own read-only subagent — one per PR, in parallel (`subagent_type: general-purpose`). the activity fetch below returns a lot of json (every comment, review, commit) but only a one-line verdict survives, so fan it out and keep the raw activity out of the main thread. each subagent runs ONLY read-only `gh` calls — never comment/close/delete, classification only (this also keeps dry-run's read-only guarantee intact). it fetches the full activity picture, not just comments: `gh pr view <n> --json comments,reviews,commits` — comments alone can't see a review or a pushed commit, and missing those means closing a PR someone actually reacted to. it reads the marker (an HTML comment in the body, invisible on github but greppable) and returns ONE line: the bucket plus the fields the main thread needs to report and act (author, days-inactive, marker date + days-since, days-remaining). the marker:

```
<!-- stale-cleanup:tagged:YYYY-MM-DD -->
```

the four buckets each subagent decides between — the main thread collects the verdicts and performs the `--execute` actions below, so all mutation stays in one place and the dry-run gate is trivially honored:

- **no marker → step 1.** with `--execute`, post:

  ```
  <!-- stale-cleanup:tagged:2026-07-03 -->
  @author this PR has had no activity for N days. is it still relevant?
  if there's no response or new activity within 7 days, it will be closed and the branch deleted.
  ```

  (real date, real author login, real thresholds.) use `gh pr comment <n> --body ...`.

- **marker exists, activity after it → recovered.** activity = the newest of: commit `committedDate`, review `submittedAt`, non-marker comment `createdAt` (all from the `--json comments,reviews,commits` call above). anything newer than the marker date means someone reacted — report it as "active again" and leave it alone. next time it goes stale the cycle restarts from step 1.

- **marker exists, ≥ grace days old, no activity since → step 2.** with `--execute`: comment a short closing note ("no response after the stale check, closing. reopen if this is still needed."), then `gh pr close <n> --delete-branch`. if `--delete-branch` fails (fork PRs, permissions), close still counts — note the branch couldn't be deleted.

- **marker exists but < grace days old → waiting.** report days remaining.

closing other people's PRs (only reachable with `--all --execute`) is the most aggressive thing this skill does — the marker comment they were tagged in IS the warning, that's by design, but make sure the report before execution shows the author of every PR about to be closed.

## report format

always print the report, dry-run or not. group by action, numbered, with enough context to judge each line:

```
stale remote branches (would delete / deleted):
1. fix/login-retry — PR #123 merged 45d ago (you)
2. chore/bump-deps — PR #140 closed 20d ago (you, closed not merged)

stale local branches (would delete / deleted):
3. old-experiment — PR #101 merged 90d ago
4. hotfix-typo — fully merged into master, no PR

stale PRs, step 1 (would tag / tagged author):
5. #150 "add webhook retries" — no activity 21d (author: someuser)

stale PRs, step 2 (would close / closed):
6. #131 "wip refactor" — tagged 12d ago, no response

waiting on grace period:
7. #144 — tagged 3d ago, 4d left

skipped: 2 drafts, 3 remote branches with no PR (2 yours), 1 protected branch
```

in dry-run mode end with: rerun with `--execute` to act on this.

## judgment calls

- if numbers look off — e.g. the sweep wants to delete 50+ branches or close a teammate's clearly-active-looking PR — pause and ask before executing, even with `--execute`. mass deletion that surprises the user is worse than one extra question.
- merged-PR branches are safe to delete (the code landed). closed-unmerged ones deserve a flag in the report (`closed, not merged`) since the work is only recoverable until the branch is gone — still delete them when past threshold, just make it visible.
- if `gh` hits rate limits mid-sweep on a huge repo, finish with what's fetched and say the sweep was partial rather than silently reporting a clean repo.

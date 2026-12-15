---
name: contribution-summary
description: Analyze a GitHub user's contributions in a git repo over a given timeframe, enriched with Jira ticket context
---

# Contribution Summary

Analyze a GitHub user's contributions in the current git repo over a given timeframe. Summarize features worked on, enriched with Jira ticket context.

## Input

Arguments: `[github-username] [start-date] [end-date]`

- If any argument is missing, ask the user interactively for the missing values
- Dates are flexible: accept formats like "jan 2026", "2026-01-01", "25.02", "last month", etc.
- Normalize all dates to YYYY-MM-DD format for git commands. For partial dates like "jan 2026", use the first day of the month for start and last day for end as appropriate.

## Steps

### 1. Detect Repository

Run `git remote -v` to determine the GitHub owner/repo (e.g. owner/repo). This is needed for constructing PR and ticket links.

### 2. Find Merged Commits

Run:
```
git log --author=<username> --after=<start-date> --before=<end-date> --oneline --all
```
on the default branch to collect all merged commits in the timeframe.

### 3. Find Open (Unmerged) PRs

Run:
```
gh pr list --author <username> --state open --search "created:<start-date>..<end-date>" --json number,title,url,body,headRefName
```
to find PRs the user opened during the period that are not yet merged.

### 4. Extract Jira Ticket IDs

Scan commit messages, PR titles, and PR bodies for Jira ticket ID patterns (e.g. PROJ-12345, ABC-999 — uppercase letters, a hyphen, then digits).

Deduplicate the list of ticket IDs.

Use the `acli` CLI to fetch the summary and description for each unique ticket. Run in parallel where possible:

```bash
acli jira workitem view <TICKET-ID> --fields summary,description --json
```

### 5. Produce Output

CRITICAL CONSTRAINTS:
- The entire output MUST fit on one screen (~40 lines max), regardless of how many commits or tickets exist.
- Be neutral and concise. No praise, no editorializing, no "great work", no "important for architectural integrity". Just state what was done.
- Do not list individual commits. Summarize at the topic level.

Format:

**Merged Work**

Group by TOPIC, not by individual Jira ticket. Cluster related Jira tickets that touch the same area/feature into a single line item. Each line item:
- Topic name (1-5 words)
- One sentence of what was done
- Jira ticket IDs inline (e.g. PROJ-123, PROJ-456)

If there are commits with no Jira ticket, group them under "Other".

**In Progress (Open PRs)**

One line per PR:
- PR title (linked), associated Jira IDs, one-sentence description

**Summary**

2-3 neutral sentences: what areas the user worked on, what the main themes were. No fluff.

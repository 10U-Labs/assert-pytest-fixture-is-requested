---
name: autopilot
description: Work through the open issues on a recurring reminder, or with `--no-loop` only the first of them. Use when the user says "start autopilot", "restart autopilot" or "stop autopilot". Takes `start`, `restart` or `stop`; `start` and `restart` also take `--skip-label <label>`, repeatable, and `--no-loop`.
argument-hint: start|restart [--skip-label <label>]... [--no-loop] | stop
---

# Autopilot

Load `CronCreate`, `CronDelete` and `CronList` with `ToolSearch`.

## `start`

If an autopilot reminder exists, suggest `restart` and stop here. If the repository has no `needs decision` label, create it: `gh label create 'needs decision' --description 'Left to a person' --color d876e3`.

Create a recurring `3,18,33,48 * * * *` reminder with exactly this prompt, then start working on it:

```text
REMINDER (autopilot)
1. List the open issues that do not need a decision: gh issue list --state open --limit 10000 --json number,labels --jq 'map(select(all(.labels[]; .name != "needs decision"))) | map(.number) | sort'
2. If the list is empty, delete this reminder with CronList and CronDelete, and tell me.
3. Otherwise work each issue, lowest number first, until it closes. If one needs a decision from me, add the "needs decision" label to it, comment explaining the decision, and move on to the next.
```

For each `--skip-label`, add a space and `and .name != "LABEL"` right after `.name != "needs decision"`.

With `--no-loop`, run that list command once yourself. If the list is empty, say so and create no reminder. Otherwise use this prompt instead, with the lowest number listed as `N`:

```text
REMINDER (autopilot)
Work issue #N until it closes, and take no other issue. If it needs a decision from me, add the "needs decision" label to it and comment explaining the decision. Once it is closed or has that label, delete this reminder with CronList and CronDelete, and tell me.
```

Report the reminder's ID, next run and expiry, and that it ends with this session.

## `restart`

`stop`, then `start` with the flags given to `restart`.

## `stop`

Delete every reminder whose prompt begins `REMINDER (autopilot)`, check `CronList`, report. Take no further issue.

---
name: wp-standup
description: This skill should be used when the user asks to Prepare an evidence-based WordPress and portfolio stand-up or status from journals, sessions, tickets, pull requests and available service systems.
version: 0.1.0
argument-hint: "[date|status request]"
---

# WordPress standup

<!-- doc-slide: Prepare an evidence-based WordPress and portfolio stand-up or status from journals, sessions, tickets, pull requests and available service systems. -->

This is a portfolio-wide status, not only WordPress. Follow the user's existing shared standup skill and `~/Library/Application Support/boost/stand-up-setup/instruction.md` when available; otherwise use the bundled [standup process](references/standup-process.md). Gather the local dated journal and available Claude, Codex and Cursor sessions; verify current issue and PR state through available Jira, Bitbucket and GitHub connections. Include ServiceNow incidents or requests when a configured connection is available and relevant; otherwise explicitly mark that source unavailable, never invent records or infer that access failure means the VPN is down. Include other available sources as requested. Attribute actions to their actual authors, distinguish completed work from plans and report evidence gaps. Prepare a concise Y/T/B preview. Post or send only when the user explicitly authorizes it, and preserve other people's entries.

When present, use the existing shared helpers rather than maintaining a second
copy: `python3 -I ~/.claude/skills/standup/scripts/collect.py YYYY-MM-DD` for
repository, PR and Jira evidence since the start date, and `python3 -I
~/.claude/skills/standup/scripts/sessions.py YYYY-MM-DD` for each relevant
local day. Check the collector's final incomplete-sources line and verify
important claims against current source records. The collector may truncate PR
or Jira results; follow pagination when it reports incomplete coverage. If a
helper or source is unavailable, report the gap and use other authorized
read-only sources. Resolve the reporting dates and attribution under the shared
standup instructions; a ticket assignment or merge alone does not establish who
did the work.

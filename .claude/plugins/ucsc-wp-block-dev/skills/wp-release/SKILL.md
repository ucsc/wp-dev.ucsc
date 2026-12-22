---
name: wp-release
description: This skill should be used when the user asks to Report, audit, or integration-test the changes between WordPress release refs.
version: 0.1.0
argument-hint: "[report|audit|integration] [from] [to]"
---

# WordPress release

<!-- doc-slide: Report, audit, or integration-test the changes between WordPress release refs. -->

Resolve the repository and both refs from the request; never assume a production ref. If either is ambiguous, ask. Record resolved SHAs and freshness, then inventory commits, changed files, associated PRs and issue keys across the range. Distinguish merge-base diffs from commit ranges and report unlinked work. For `audit`, examine interactions among changes, block markup and attribute compatibility, dependency changes, migrations and rollback risks. For `integration`, use the project runtime and focused tests to exercise the combined target and upgrade path when available. Report commands, evidence and gaps. Do not deploy, publish, push or change release state without explicit authorization.

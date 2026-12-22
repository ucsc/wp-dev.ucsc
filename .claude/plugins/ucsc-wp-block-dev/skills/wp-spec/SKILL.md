---
name: wp-spec
description: This skill should be used when the user asks to Create, compare, or reconcile a WordPress block specification and its implementation or tests.
version: 0.1.0
argument-hint: "[sync|tests] [block or scope]"
---

# WordPress spec

<!-- doc-slide: Create, compare, or reconcile a WordPress block specification and its implementation or tests. -->

Resolve the block or feature, its documented requirements and any requested Jira or other source. First produce a read-only gap report distinguishing implemented behavior, missing or contradictory requirements, stale evidence and untested acceptance criteria, citing source files and issue links. Include editor attributes, frontend rendering, accessibility and failure states when relevant. Do not assume code is the source of truth: apply an explicitly requested direction, otherwise ask which side should change before reconciling conflicting requirements. Use wp-develop or wp-validate for implementation or test work.

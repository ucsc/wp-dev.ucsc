---
name: wp-user-docs
description: This skill should be used when the user asks to Check or prepare WordPress editor and administrator documentation for a requested change.
version: 0.1.0
argument-hint: "[check|suggest|adopt|mark-published] [file]"
---

# WordPress user-docs

<!-- doc-slide: Check or prepare WordPress editor and administrator documentation for a requested change. -->

User guides are opt-in. Resolve the requested Markdown guide and target before changing it. Compare documented editor and frontend behavior with the implementation and identify gaps with evidence. For linked Google Docs, the reusable [doc-sync.py](scripts/doc-sync.py) tracks local body hashes and prepares manual paste text; run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/wp-user-docs/scripts/doc-sync.py" --help` for its supported options and specify the appropriate `--docs-dir`. A missing or unlinked guide is not an error. Do not mark a guide published unless the user confirms it was published; do not publish or send content without authorization. Plugin-maintainer documentation belongs to wp-maintainer docs.

The sync helper was adapted from ucsc-laravel-vue-dev at commit `50edaea` (2026-12-21); Laravel-specific discovery and API publishing were removed.

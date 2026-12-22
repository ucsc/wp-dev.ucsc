---
name: wp-security
description: This skill should be used when the user asks to Triage WordPress dependency scanner findings and known CVEs with evidence of exposure and applicability.
version: 0.1.0
argument-hint: "[scanner output|CVE|target]"
---

# WordPress security

<!-- doc-slide: Triage WordPress dependency scanner findings and known CVEs with evidence of exposure and applicability. -->

Identify the exact component, installed or deployed version, advisory and affected range from authoritative sources. Determine whether it is shipped, enabled and reachable in the actual WordPress environment, including editor/build-only dependencies. Distinguish vulnerable version, reachability, exploit evidence and unknowns; do not infer safety from an accepted finding in another application. Check existing project-specific decisions and expiry where present. Report affected paths, evidence, remediation options and verification; use wp-review for a diff and wp-audit for a repository audit. Never suppress or modify scanner findings without a requested change.

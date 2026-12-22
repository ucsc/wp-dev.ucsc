---
name: wp-audit
description: This skill should be used when the user asks to Audit an entire WordPress repository or find one verified bug; use wp-review for a diff or pull request.
version: 0.1.0
argument-hint: "[full|bug-hunt|tools] [scope]"
---

# WordPress audit

<!-- doc-slide: Audit an entire WordPress repository or find one verified bug; use wp-review for a diff or pull request. -->

Map the selected repository, entry points and trust boundaries first. Exclude generated, vendor, dependency and build trees except their manifests. Review WordPress capabilities and nonces, sanitization and contextual escaping, REST and AJAX handlers, block attribute and render consistency, data access, accessibility, performance and tests. Run existing read-only tools when available; verify each candidate against its reachable execution path and report severity, impact, file and line, evidence, and a validation recommendation. State limitations. Do not change application code.

For `bug-hunt`, run [hunt-bug-candidates.py](scripts/hunt-bug-candidates.py)
from the block plugin root. Use `--help` for scope and output options. It ranks
lexical candidates for WordPress REST, AJAX, admin handlers and other PHP
security risks; its matches and suggested probes are not findings. Inspect the
real execution path, permissions and effects, and stop after the first verified
actionable bug. Run a suggested probe only against an authorized development
target after checking its effects; do not send mail, write production data, or
create test users without appropriate authorization. If a candidate cannot be
verified safely, report the uncertainty instead of claiming a result.

For `tools`, discover existing UCSC PHP and Node review runners and use their
documented interfaces; report unavailable tools and verify their findings. Never
assume a tool is installed. Use Docker for PHP when the target project requires
it. The bug-hunt scanner and its tests were adapted from the WordPress plugin's
standalone checkout (base commit `918f459`, including its local audit changes).

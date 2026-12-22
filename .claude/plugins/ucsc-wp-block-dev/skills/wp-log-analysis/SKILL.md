---
name: wp-log-analysis
description: This skill should be used when the user asks to Summarize a WordPress build, test, Docker, PHP or runtime log and identify the next diagnostic step.
version: 0.1.0
argument-hint: "[log file|output|request]"
---

# WordPress log-analysis

<!-- doc-slide: Summarize a WordPress build, test, Docker, PHP or runtime log and identify the next diagnostic step. -->

Resolve the relevant log and time window. Read bounded failure landmarks and surrounding context rather than dumping full logs; redact credentials and personal data. Separate the first causal error from later symptoms, identify the target command or component, and state evidence, likely cause, uncertainty and the smallest next diagnostic. Distinguish application, dependency, build, environment and remote-service failures. Use existing collectors only for sources and scopes the user authorized.

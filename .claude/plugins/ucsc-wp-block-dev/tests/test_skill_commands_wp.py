"""Public skill invocations use the renamed commands."""
import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def test_live_skill_instructions_do_not_invoke_old_names():
    patterns = [
        re.compile(r"ucsc-wp-block-dev:(?:develop|maintainer|hub|review|run|validate|verify|feedback)\b"),
        re.compile(r"`(?:develop|maintainer) (?:feature|fix|self-test|validate|training|docs|retro|skill|all|publish)\b"),
        re.compile(r"(?:Invoke as|code use) `(?:develop|maintainer|hub|review|run|validate|verify|feedback)`"),
    ]
    failures = []
    for path in SKILLS.rglob("*.md"):
        if path.name.startswith("archived-") or path.name.startswith("generate-docs-"):
            continue
        for line_no, line in enumerate(path.read_text().splitlines(), 1):
            if any(pattern.search(line) for pattern in patterns):
                failures.append(f"{path.relative_to(SKILLS)}:{line_no}: {line}")
    assert not failures, "Stale skill invocations:\n" + "\n".join(failures)

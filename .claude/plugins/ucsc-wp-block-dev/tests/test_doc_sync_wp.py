"""WordPress adaptation of the shared documentation sync workflow."""
import json
import shlex
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/wp-user-docs/scripts/doc-sync.py"


def run_sync(*args, cwd):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], cwd=cwd,
                          capture_output=True, text=True)


def test_check_is_opt_in_and_detects_changed_linked_doc(tmp_path):
    (tmp_path / ".git").mkdir()
    docs = tmp_path / "docs"
    docs.mkdir()
    guide = docs / "editor.md"
    guide.write_text("---\ntitle: Editor\ngoogle_doc_id: abc123\n---\n# Editor\n")
    assert run_sync("--mark-published", guide, cwd=tmp_path).returncode == 0
    assert run_sync("--check", cwd=tmp_path).returncode == 0
    guide.write_text(guide.read_text() + "Changed.\n")
    result = run_sync("--check", cwd=tmp_path)
    assert result.returncode == 1
    assert "stale" in result.stdout.lower()
    (docs / "unlinked.md").write_text("# Unlinked\n")
    result = run_sync("--suggest", "--json", cwd=tmp_path)
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["suggest"][0]["file"] == "editor.md"
    assert all(item["file"] != "unlinked.md" for item in data["suggest"])
    assert "api_command" not in data["suggest"][0]


def test_suggested_mark_command_works_from_another_directory(tmp_path):
    docs = tmp_path / "docs with spaces"
    docs.mkdir()
    guide = docs / "editor guide.md"
    guide.write_text("---\ngoogle_doc_id: abc123\n---\n# Editor\n")
    result = run_sync('--suggest', '--docs-dir', docs, guide, cwd=tmp_path)
    assert result.returncode == 0
    command = next(line.strip() for line in result.stdout.splitlines() if '--mark-published' in line)
    marked = subprocess.run(shlex.split(command), cwd=tmp_path, capture_output=True, text=True)
    assert marked.returncode == 0, marked.stderr + marked.stdout

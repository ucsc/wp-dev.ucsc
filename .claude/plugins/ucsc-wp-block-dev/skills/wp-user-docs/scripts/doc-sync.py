#!/usr/bin/env python3
# ---
# name: doc_sync
# description: Track which of an app's Markdown user docs have drifted out of sync with their Google Docs, and prepare an easy manual publish
# ---
"""Sync bookkeeping for an application's Markdown user docs.

Each Markdown file under the app's docs directory carries YAML frontmatter
naming the Google Doc it publishes to, plus the state captured at the last
time someone pasted it into that Doc:

    ---
    title: WordPress Editor Guide
    google_doc_id: 1AbC...
    published_sha: 9f2a1c4e77b0
    published_at: 2026-08-06T18:22:41Z
    ---

`published_sha` hashes the Markdown body (frontmatter excluded) as of that last
publish, so staleness is decided locally — no network, no git history, and
uncommitted edits count.

There is no API integration here: publishing to Google Docs is a manual
copy/paste, by design. This script performs no network calls and
imports only the standard library. `--suggest` makes the manual step easy: it
prints the target Doc's URL and writes a frontmatter-stripped copy of the body
ready to paste. `--mark-published` records that a paste happened.

Run with --help for usage.
"""

import hashlib
import json
import re
import shlex
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# Frontmatter keys this script owns. Every other key is preserved untouched, in
# its original position, so this script never reformats a developer's
# frontmatter as a side effect.
KEY_DOC_ID = "google_doc_id"
KEY_SHA = "published_sha"
KEY_AT = "published_at"

STATES = ("current", "stale", "unpublished", "unlinked")

USAGE = """Usage: doc-sync.py [action] [options] [FILE ...]

Sync bookkeeping for an app's Markdown user docs and their Google Docs.
Publishing itself is a manual copy/paste (see --suggest below) — this script
never talks to Google, on purpose.

Actions (default: --check):
  --check                 Report each doc's sync state. Exit 1 only when a doc
                          that is already linked to a Google Doc has drifted,
                          so this can gate CI or a review without pressuring
                          apps that do not publish docs.
  --suggest [FILE ...]    Make publishing easy: print each doc's target Doc
                          URL and write a frontmatter-stripped copy of its
                          body to paste in. With no FILE, covers every linked
                          doc that is stale or has never been published.
  --mark-published FILE   Record that FILE's current content was pasted into
                          its Google Doc. Accepts --doc-id to also (re)point
                          the file at a different Doc in the same step.
  --adopt FILE            Point FILE at a Google Doc. Requires --doc.

Options:
  --docs-dir PATH         Directory holding the Markdown docs
                          (default: <app root>/docs).
  --doc URL_OR_ID         Google Doc target, for --adopt.
  --doc-id ID             Doc id override, for --mark-published.
  --json                  Machine-readable output, for --check and --suggest.
  --quiet                 With --check, print only when a published doc has
                          drifted, and stay silent otherwise. Intended for
                          automatic checks that must not nag.
  -h, --help              Show this help and exit.

States:
  current      Local Markdown matches what was last published.
  stale        Local Markdown changed since the last publish.
  unpublished  Has a google_doc_id but has never been published.
  unlinked     No google_doc_id. The doc does not take part in this workflow;
               it is reported for information only and never drives the exit
               code. Linking one is an explicit choice, made with --adopt.

Examples:
  doc-sync.py --check
  doc-sync.py --check --json
  doc-sync.py --suggest
  doc-sync.py --suggest docs/admin-guide.md
  doc-sync.py --adopt docs/admin-guide.md --doc https://docs.google.com/document/d/1AbC/edit
  doc-sync.py --mark-published docs/admin-guide.md
"""


# --------------------------------------------------------------------------
# Frontmatter
#
# Hand-rolled rather than PyYAML: the plugin does not bundle Python
# dependencies, and doc frontmatter is a flat key/value block.
# --------------------------------------------------------------------------

def split_frontmatter(text):
    """Split *text* into (pairs, body).

    pairs is a list of (key, value) tuples in file order, empty when there is
    no frontmatter block. body is everything after the closing fence.
    """
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return [], text
    lines = text.splitlines(keepends=True)
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return _parse_pairs(lines[1:i]), "".join(lines[i + 1:]).lstrip("\n")
    # No closing fence — treat the whole file as body rather than guessing.
    return [], text


def _parse_pairs(block_lines):
    pairs = []
    for line in block_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        pairs.append((key.strip(), value.strip().strip('"').strip("'")))
    return pairs


def frontmatter_dict(pairs):
    return dict(pairs)


def render_document(pairs, body):
    """Render pairs + body back into a complete file."""
    if not pairs:
        return body
    out = ["---\n"]
    out.extend(f"{key}: {value}\n" for key, value in pairs)
    out.append("---\n\n")
    return "".join(out) + body.lstrip("\n")


def set_pairs(pairs, updates):
    """Apply *updates*, keeping existing keys in place and appending new ones."""
    seen = set()
    out = []
    for key, value in pairs:
        if key in updates:
            out.append((key, updates[key]))
            seen.add(key)
        else:
            out.append((key, value))
    out.extend((key, value) for key, value in updates.items() if key not in seen)
    return out


def content_hash(body):
    """Stable short hash of a doc body, insensitive to line endings and trailing space."""
    normalized = body.replace("\r\n", "\n").rstrip() + "\n"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


# --------------------------------------------------------------------------
# Discovery
# --------------------------------------------------------------------------

def find_app_root(start=None):
    """Walk up to the nearest Git repository root."""
    start = Path(start or Path.cwd()).resolve()
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return start


def resolve_docs_dir(argv, cwd=None):
    explicit = flag_value(argv, "--docs-dir")
    if explicit:
        return Path(explicit).expanduser().resolve()
    return find_app_root(cwd) / "docs"


def iter_docs(docs_dir):
    if not docs_dir.is_dir():
        return []
    return sorted(p for p in docs_dir.glob("*.md") if p.is_file())


def extract_doc_id(url_or_id):
    """Accept a full Docs URL or a bare id and return the id."""
    if not url_or_id:
        return None
    value = url_or_id.strip()
    if "/document/d/" in value:
        value = value.split("/document/d/", 1)[1].split("/")[0].split("?")[0]
    return value or None


def doc_url(doc_id):
    return f"https://docs.google.com/document/d/{doc_id}/edit"


def doc_title(pairs, body, path):
    """Title for the Doc: frontmatter title, else first H1, else the filename."""
    title = frontmatter_dict(pairs).get("title")
    if title:
        return title
    match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return path.stem.replace("-", " ").replace("_", " ").title()


# --------------------------------------------------------------------------
# Status
# --------------------------------------------------------------------------

def doc_status(path):
    """Return the sync record for one Markdown doc."""
    pairs, body = split_frontmatter(path.read_text())
    fm = frontmatter_dict(pairs)
    current = content_hash(body)
    doc_id = extract_doc_id(fm.get(KEY_DOC_ID))
    published = fm.get(KEY_SHA) or ""

    if not doc_id:
        state = "unlinked"
    elif not published:
        state = "unpublished"
    elif published == current:
        state = "current"
    else:
        state = "stale"

    return {
        "path": path,
        "name": path.name,
        "doc_id": doc_id,
        "state": state,
        "current_sha": current,
        "published_sha": published,
        "pairs": pairs,
        "body": body,
        "title": doc_title(pairs, body, path),
    }


def collect_status(docs_dir):
    return [doc_status(p) for p in iter_docs(docs_dir)]


def needs_publish(record):
    return record["state"] in ("stale", "unpublished")


# --------------------------------------------------------------------------
# Argument helpers
# --------------------------------------------------------------------------

VALUE_FLAGS = {"--docs-dir", "--doc", "--doc-id", "--mark-published", "--adopt"}


def flag_value(argv, name):
    for i, arg in enumerate(argv):
        if arg.startswith(f"{name}="):
            return arg.split("=", 1)[1].strip()
        if arg == name and i + 1 < len(argv):
            return argv[i + 1].strip()
    return None


def positional_files(argv):
    """Non-flag arguments that aren't the value of a value-taking flag."""
    files = []
    skip = False
    for arg in argv:
        if skip:
            skip = False
            continue
        if arg in VALUE_FLAGS:
            skip = True
            continue
        if arg.startswith("-"):
            continue
        files.append(arg)
    return files


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------

def action_check(records, as_json, quiet=False):
    # Only docs that already carry a google_doc_id take part in this workflow.
    # An unlinked doc is one the team has not opted in, so it never drives the
    # exit code and never produces a prompt to link it.
    actionable = [r for r in records if needs_publish(r)]

    if quiet:
        if actionable:
            print(f"{len(actionable)} user doc(s) drifted from their published Google Docs:")
            for r in actionable:
                print(f"  {r['name']} ({r['state']})")
        return 1 if actionable else 0

    if as_json:
        print(json.dumps([
            {
                "file": r["name"],
                "path": str(r["path"]),
                "state": r["state"],
                "doc_id": r["doc_id"],
                "current_sha": r["current_sha"],
                "published_sha": r["published_sha"],
            }
            for r in records
        ], indent=2))
    elif not records:
        print("No Markdown docs found.")
        return 0
    else:
        width = max(len(r["name"]) for r in records)
        print(f"{'DOC'.ljust(width)}  STATE        TARGET")
        for r in records:
            label = r["state"].upper() if r["state"] == "stale" else r["state"]
            print(f"{r['name'].ljust(width)}  {label.ljust(11)}  {r['doc_id'] or '(not published)'}")

        unlinked = [r for r in records if r["state"] == "unlinked"]
        print()
        if actionable:
            print(f"{len(actionable)} doc(s) need publishing.")
        elif any(r["state"] == "current" for r in records):
            print("All published docs are in sync with their Google Docs.")
        if unlinked:
            # Stated as a fact, not a to-do. Linking a doc is opt-in.
            print(f"{len(unlinked)} doc(s) are not published to Google Docs.")

    return 1 if actionable else 0


def action_suggest(records, as_json):
    """Make the manual publish easy: a link plus a clean file to paste from.

    Bodies are written to a temp directory with frontmatter stripped, because
    the frontmatter is sync bookkeeping and must never end up in the Doc.
    """
    linked = [r for r in records if r["doc_id"]]
    unlinked = [r for r in records if not r["doc_id"]]

    if not linked:
        if as_json:
            print(json.dumps({"suggest": [], "unlinked": [r["name"] for r in unlinked]}))
        else:
            print("Nothing to suggest — no linked docs need publishing.")
        return 0

    tmpdir = Path(tempfile.mkdtemp(prefix="ucsc-user-docs-"))
    entries = []
    for r in linked:
        body_file = tmpdir / r["name"]
        body_file.write_text(r["body"])
        entries.append({
            "file": r["name"],
            "path": str(r["path"]),
            "doc_id": r["doc_id"],
            "doc_url": doc_url(r["doc_id"]),
            "body_file": str(body_file),
            "state": r["state"],
        })

    if as_json:
        print(json.dumps({"suggest": entries, "unlinked": [r["name"] for r in unlinked]}, indent=2))
        return 0

    for e in entries:
        print(f"{e['file']} → {e['doc_url']}")
        print(f"  Clean copy to paste: {e['body_file']}")
    print()
    print("In the Google Doc: right-click → \"Paste from Markdown\" (renders headings,")
    print("lists, tables, and links — a plain paste does not). First time only: that")
    print("option appears after Tools → Preferences → \"Enable Markdown\" is turned on.")
    print()
    print("After pasting, mark it published:")
    for e in entries:
        print(f"  python3 {shlex.quote(str(Path(__file__).resolve()))} --mark-published {shlex.quote(e['path'])}")
    return 0


def action_adopt(path, doc_url_arg):
    doc_id = extract_doc_id(doc_url_arg)
    if not doc_id:
        print("[ERROR] --adopt requires --doc URL_OR_ID", file=sys.stderr)
        return 2
    if not path.exists():
        print(f"[ERROR] No such file: {path}", file=sys.stderr)
        return 1

    pairs, body = split_frontmatter(path.read_text())
    path.write_text(render_document(set_pairs(pairs, {KEY_DOC_ID: doc_id}), body))
    print(f"[SUCCESS] {path.name} now targets Google Doc {doc_id}")
    return 0


def action_mark_published(path, doc_id_override):
    if not path.exists():
        print(f"[ERROR] No such file: {path}", file=sys.stderr)
        return 1

    pairs, body = split_frontmatter(path.read_text())
    resolved = extract_doc_id(doc_id_override) or extract_doc_id(frontmatter_dict(pairs).get(KEY_DOC_ID))
    if not resolved:
        print(f"[ERROR] No {KEY_DOC_ID} in {path.name} and none given via --doc-id",
              file=sys.stderr)
        return 2

    updates = {
        KEY_DOC_ID: resolved,
        KEY_SHA: content_hash(body),
        KEY_AT: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    path.write_text(render_document(set_pairs(pairs, updates), body))
    print(f"[SUCCESS] Marked {path.name} as published (sha {updates[KEY_SHA]}).")
    print("Commit the frontmatter change so the team shares one view of what is published.")
    return 0


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    if "-h" in argv or "--help" in argv:
        print(USAGE)
        return 0

    adopt_target = flag_value(argv, "--adopt")
    if adopt_target:
        return action_adopt(Path(adopt_target).expanduser(), flag_value(argv, "--doc"))

    mark_target = flag_value(argv, "--mark-published")
    if mark_target:
        return action_mark_published(Path(mark_target).expanduser(), flag_value(argv, "--doc-id"))

    quiet = "--quiet" in argv
    as_json = "--json" in argv
    explicit_dir = flag_value(argv, "--docs-dir") is not None
    docs_dir = resolve_docs_dir(argv)

    if not docs_dir.is_dir():
        # An app with no docs directory has not opted into this workflow. That
        # is a legitimate state, not a failure: exit clean and say nothing, so
        # develop never nags a team that has no user docs.
        # An explicitly named directory is different — a bad --docs-dir is a
        # typo the caller wants to hear about.
        if explicit_dir:
            print(f"[ERROR] Docs directory not found: {docs_dir}", file=sys.stderr)
            return 1
        if not quiet:
            print(f"No docs directory at {docs_dir} — nothing to sync.")
        return 0

    records = collect_status(docs_dir)

    if "--suggest" in argv:
        named = positional_files(argv)
        if named:
            wanted = {Path(n).expanduser().resolve() for n in named}
            selected = [r for r in records if r["path"].resolve() in wanted]
            missing = wanted - {r["path"].resolve() for r in selected}
            for path in sorted(missing):
                print(f"[ERROR] {path} is not a Markdown doc under {docs_dir}", file=sys.stderr)
            if missing:
                return 1
        else:
            selected = [r for r in records if needs_publish(r)]
        return action_suggest(selected, as_json)

    return action_check(records, as_json, quiet)


if __name__ == "__main__":
    sys.exit(main())

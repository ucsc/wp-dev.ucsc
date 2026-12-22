#!/usr/bin/env python3
"""Rank likely bugs in a block plugin's PHP API surface (audit bug-hunt mode).

Usage:
  hunt-bug-candidates.py                     # scan the plugin in the current folder
  hunt-bug-candidates.py --top 5
  hunt-bug-candidates.py --skip 2            # candidates 1-2 were false positives
  hunt-bug-candidates.py --path classes --path src
  hunt-bug-candidates.py --list-detectors
  hunt-bug-candidates.py --json

This is the opening step of wp-audit's `bug-hunt` mode. It is not an audit. It reads the plugin's PHP, finds its API entry
points (REST routes, wp_ajax_ / admin_post_ / network_admin_edit_ handlers) and
the risky sinks they can reach, and ranks every hit by severity x confidence.
Each candidate carries the evidence line, a `verify:` hint naming what decides
it, and, for entry points, a `probe:` command to run against the dev stack.

Detectors are text patterns and expect false positives: the output is ranked,
not asserted. The caller verifies candidate #1 in the code before calling it a
bug. Read-only: the script never writes files or runs the probes it prints.
"""
import argparse
import json
import re
import sys
from pathlib import Path

EXCLUDE_PARTS = {
    "vendor", "node_modules", "build", "dist", "coverage", ".git", "tests",
    "test", "artifacts", "__pycache__", ".boost", "openspec",
}
SEVERITY_WEIGHT = {"critical": 4, "high": 3, "medium": 2, "low": 1}
CONFIDENCE_WEIGHT = {"high": 3, "medium": 2, "low": 1}

TAINT_RE = re.compile(
    r"\$_(?:GET|POST|REQUEST|COOKIE|SERVER)\b|\$request\s*\[|"
    r"->get_(?:param|params|json_params|body_params|query_params|body)\s*\("
)
INT_CAST_RE = re.compile(r"^\s*(?:\(int\)|\(bool\)|absint\s*\(|intval\s*\(|floatval\s*\()")
NONCE_RE = re.compile(r"check_ajax_referer|wp_verify_nonce|check_admin_referer")
CAP_RE = re.compile(r"current_user_can|user_can\s*\(|is_super_admin")
LOGIN_RE = re.compile(r"is_user_logged_in|get_current_user_id")
SIDE_EFFECT_RE = re.compile(
    r"wp_mail\s*\(|wp_insert_\w+\s*\(|wp_update_\w+\s*\(|wp_delete_\w+\s*\(|"
    r"update_(?:site_)?option\s*\(|add_(?:site_)?option\s*\(|delete_(?:site_)?option\s*\(|"
    r"update_\w*meta\s*\(|\$wpdb->(?:query|insert|update|delete|replace)\s*\(|"
    r"file_put_contents\s*\(|unlink\s*\(|move_uploaded_file\s*\("
)
EXTERNAL_RE = re.compile(r"ldap_\w+\s*\(|wp_remote_\w+\s*\(|curl_exec\s*\(|file_get_contents\s*\(\s*['\"]?https?")
WRITE_METHOD_RE = re.compile(r"POST|PUT|PATCH|DELETE|EDITABLE|CREATABLE|DELETABLE|ALLMETHODS")


# --------------------------------------------------------------------------
# text helpers
# --------------------------------------------------------------------------

def clean_php(text):
    """Blank inline HTML and comments, keeping strings and every newline.

    Offsets stay identical to the original text, so line numbers match.
    """
    out = list(text)
    i, n = 0, len(text)
    mode = "html"

    def blank(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        if mode == "html":
            j = text.find("<?", i)
            if j == -1:
                blank(i, n)
                break
            blank(i, j)
            i = j + (5 if text.startswith("<?php", j) else 3 if text.startswith("<?=", j) else 2)
            mode = "php"
            continue
        c = text[i]
        if c in ("'", '"'):
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
        elif text.startswith("?>", i):
            i += 2
            mode = "html"
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            blank(i, j)
            i = j
        elif text.startswith("//", i) or (c == "#" and not text.startswith("#[", i)):
            j = i
            while j < n and text[j] != "\n" and not text.startswith("?>", j):
                j += 1
            blank(i, j)
            i = j
        else:
            i += 1
    return "".join(out)


def match_close(text, open_idx):
    """Index of the bracket closing text[open_idx], skipping strings; -1 if none."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack = [pairs[text[open_idx]]]
    i, n = open_idx + 1, len(text)
    while i < n:
        c = text[i]
        if c in ("'", '"'):
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c in pairs:
            stack.append(pairs[c])
        elif stack and c == stack[-1]:
            stack.pop()
            if not stack:
                return i
        i += 1
    return -1


def split_args(argtext):
    """Split a call's argument source on top-level commas."""
    args, depth, start, i, n = [], 0, 0, 0, len(argtext)
    while i < n:
        c = argtext[i]
        if c in ("'", '"'):
            j = i + 1
            while j < n and argtext[j] != c:
                j += 2 if argtext[j] == "\\" else 1
            i = j + 1
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            args.append(argtext[start:i].strip())
            start = i + 1
        i += 1
    tail = argtext[start:].strip()
    if tail:
        args.append(tail)
    return args


def call_args(text, m):
    """Argument source of the call whose `(` ends match m."""
    open_idx = m.end() - 1
    close = match_close(text, open_idx)
    return text[open_idx + 1:close] if close != -1 else ""


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def line_text(lines, lineno, limit=140):
    s = lines[lineno - 1].strip() if 0 < lineno <= len(lines) else ""
    return s[:limit] + ("..." if len(s) > limit else "")


FUNC_RE = re.compile(r"\bfunction\s+&?\s*(\w+)\s*\(")


def functions(clean):
    """Map of function/method name -> list of (start, end, body)."""
    found = {}
    for m in FUNC_RE.finditer(clean):
        close = match_close(clean, m.end() - 1)
        if close == -1:
            continue
        k = close + 1
        while k < len(clean) and clean[k] not in "{;":
            k += 1
        if k >= len(clean) or clean[k] != "{":
            continue
        end = match_close(clean, k)
        if end == -1:
            continue
        found.setdefault(m.group(1), []).append((m.start(), end, clean[k:end + 1]))
    return found


def enclosing_body(funcs, offset, clean):
    best = None
    for spans in funcs.values():
        for start, end, body in spans:
            if start <= offset <= end and (best is None or start > best[0]):
                best = (start, body)
    return best[1] if best else clean


ASSIGN_RE = re.compile(r"(\$\w+)\s*(?:\[[^\]]*\])?\s*\.?=\s*([^;]+);")


def tainted_vars(body):
    """Variables assigned from request input, followed through two passes."""
    tainted = set()
    for _ in range(2):
        for m in ASSIGN_RE.finditer(body):
            var, rhs = m.group(1), m.group(2)
            if INT_CAST_RE.match(rhs):
                continue
            if TAINT_RE.search(rhs) or any(re.search(re.escape(t) + r"\b", rhs) for t in tainted):
                tainted.add(var)
    return tainted


def is_tainted(expr, tainted):
    return bool(TAINT_RE.search(expr)) or any(re.search(re.escape(t) + r"\b", expr) for t in tainted)


def resolve_body(all_funcs, handler, home_funcs):
    """Body of a handler named by string, array($this,'x') or [$this,'x']."""
    names = re.findall(r"['\"](?:[\w\\]*\\)?(\w+)['\"]", handler)
    if not names:
        return None
    name = names[-1]
    spans = home_funcs.get(name) or all_funcs.get(name)
    return spans[0][2] if spans else None


def body_has(body, pattern, all_funcs, depth=1):
    """True when body, or a function it calls (one level), matches pattern."""
    if pattern.search(body):
        return True
    if depth <= 0:
        return False
    for name in set(re.findall(r"\b(\w+)\s*\(", body)):
        for _s, _e, callee in all_funcs.get(name, []):
            if callee is not body and pattern.search(callee):
                return True
    return False


# --------------------------------------------------------------------------
# detectors: each yields (detector, severity, confidence, offset, why, verify, probe)
# --------------------------------------------------------------------------

REST_RE = re.compile(r"\bregister_rest_route\s*\(")
OPEN_PERM_RE = re.compile(
    r"['\"]permission_callback['\"]\s*=>\s*(?:"
    r"['\"]__return_true['\"]|"
    r"function\s*\([^)]*\)\s*(?:use\s*\([^)]*\)\s*)?\{\s*return\s+true\s*;?\s*\}|"
    r"fn\s*\([^)]*\)\s*=>\s*true\b)"
)
PERM_RE = re.compile(r"['\"]permission_callback['\"]\s*=>\s*([^\n]+)")
CALLBACK_RE = re.compile(r"['\"]callback['\"]\s*=>\s*([^\n]+)")
METHODS_RE = re.compile(r"['\"]methods['\"]\s*=>\s*([^\n]+)")


def resolve_str(arg, clean):
    """Value of a quoted string, or of a const/define it names; else the source."""
    arg = arg.strip()
    if arg[:1] in ("'", '"'):
        return arg.strip("'\"")
    name = arg.split("::")[-1]
    m = re.search(r"\bconst\s+" + re.escape(name) + r"\s*=\s*['\"]([^'\"]*)['\"]", clean) or \
        re.search(r"\bdefine\s*\(\s*['\"]" + re.escape(name) + r"['\"]\s*,\s*['\"]([^'\"]*)['\"]", clean)
    return m.group(1) if m else arg


def rest_probe(route, method):
    return (
        "docker compose exec wpcli wp eval "
        f"'wp_set_current_user(0); $r = rest_do_request(new WP_REST_Request(\"{method}\", \"{route}\")); "
        "echo $r->get_status(), \" \", substr(wp_json_encode($r->get_data()), 0, 300);'"
    )


def detect_rest(clean, funcs, all_funcs):
    for m in REST_RE.finditer(clean):
        args = split_args(call_args(clean, m))
        if len(args) < 3:
            continue
        ns = resolve_str(args[0], clean)
        path = resolve_str(args[1], clean)
        route = "/" + ns.strip("/") + "/" + path.lstrip("/")
        opts = " ".join(args[2:])
        methods = METHODS_RE.search(opts)
        method_src = methods.group(1) if methods else "GET"
        writes = bool(WRITE_METHOD_RE.search(method_src))
        method = "POST" if writes else "GET"
        cb = CALLBACK_RE.search(opts)
        cb_body = resolve_body(all_funcs, cb.group(1), funcs) if cb else None
        probe = rest_probe(route, method)

        if not PERM_RE.search(opts):
            yield ("rest-missing-permission-callback", "high", "high", m.start(),
                   f"REST route {route} has no permission_callback, so anyone can call it "
                   "(WordPress only logs a notice).",
                   "Confirm no permission check happens inside the callback before it acts.",
                   probe)
            continue

        if OPEN_PERM_RE.search(opts):
            side = cb_body is not None and body_has(cb_body, SIDE_EFFECT_RE, all_funcs)
            ext = cb_body is not None and body_has(cb_body, EXTERNAL_RE, all_funcs)
            if writes or side:
                sev, conf = "high", ("high" if side else "medium")
                why = (f"Public {method} route {route} "
                       + ("writes data or sends mail" if side else "accepts writes")
                       + " with no permission check: anonymous callers can trigger it.")
                verify = ("Read the callback: is the effect safe for anonymous users (rate limit, "
                          "captcha, nonce, fixed recipient)? A contact form may be intended.")
            elif ext:
                sev, conf = "medium", "medium"
                why = (f"Public route {route} reaches LDAP or a remote service with no permission "
                       "check: anonymous callers can enumerate data or drive outbound calls.")
                verify = ("Read the callback: which fields does it return, and can the input "
                          "widen the query or the URL? Public directory data may be intended.")
            else:
                sev, conf = "low", "medium"
                why = f"Public read route {route} has no permission check."
                verify = "Confirm the returned data is meant to be public."
            yield ("rest-public-route", sev, conf, m.start(), why, verify, probe)
            continue

        perm_body = resolve_body(all_funcs, PERM_RE.search(opts).group(1), funcs)
        if perm_body is not None and not body_has(perm_body, CAP_RE, all_funcs) \
                and not body_has(perm_body, NONCE_RE, all_funcs):
            conf = "medium" if LOGIN_RE.search(perm_body) else "high"
            yield ("rest-permission-without-capability", "high" if writes else "medium", conf,
                   m.start(),
                   f"Permission callback for {route} checks no capability"
                   + (" (only that the user is logged in)" if conf == "medium" else "") + ".",
                   "Read the permission callback: can a subscriber or anonymous user pass it?",
                   probe)


HOOK_RE = re.compile(
    r"\badd_action\s*\(\s*['\"](wp_ajax_nopriv_|wp_ajax_|admin_post_nopriv_|admin_post_|"
    r"network_admin_edit_)(\w+)['\"]\s*,\s*([^;]+?)\)\s*;"
)


def ajax_probe(prefix, action):
    if prefix.startswith("network_admin_edit_"):
        return f"curl -sk -o /dev/null -w '%{{http_code}}\\n' -X POST 'https://wp-dev.ucsc/wp-admin/network/edit.php?action={action}'"
    endpoint = "admin-post.php" if prefix.startswith("admin_post") else "admin-ajax.php"
    return (f"curl -sk -X POST https://wp-dev.ucsc/wp-admin/{endpoint} -d action={action}"
            "   (anonymous; for a subscriber see references/bug-hunt.md)")


def detect_hooks(clean, funcs, all_funcs):
    for m in HOOK_RE.finditer(clean):
        prefix, action, handler = m.group(1), m.group(2), m.group(3)
        body = resolve_body(all_funcs, handler, funcs)
        if body is None:
            continue
        nopriv = "nopriv" in prefix
        probe = ajax_probe(prefix, action)
        has_nonce = body_has(body, NONCE_RE, all_funcs)
        has_cap = body_has(body, CAP_RE, all_funcs)
        side = body_has(body, SIDE_EFFECT_RE, all_funcs)
        if nopriv:
            yield ("ajax-nopriv-handler", "high" if side else "medium", "medium", m.start(),
                   f"Anonymous visitors can call {prefix}{action}"
                   + (", and it writes data or sends mail." if side else "."),
                   "Read the handler: is every effect safe for an anonymous caller?", probe)
        if not has_nonce:
            yield ("handler-without-nonce", "high" if side else "medium", "high", m.start(),
                   f"{prefix}{action} checks no nonce, so another site can make a logged-in "
                   "user's browser call it (CSRF).",
                   "Confirm the handler, and any helper it calls, has no nonce check.", probe)
        if not nopriv and not has_cap:
            yield ("handler-without-capability", "high" if side else "medium", "high", m.start(),
                   f"{prefix}{action} checks no capability, so any logged-in user, "
                   "including a subscriber, can call it.",
                   "Confirm no current_user_can() guards it, then probe as a subscriber.", probe)


WPDB_RE = re.compile(r"\$wpdb->(query|get_results|get_var|get_row|get_col)\s*\(")
LDAP_RE = re.compile(r"\bldap_(search|list|read)\s*\(")
UNSERIALIZE_RE = re.compile(r"\b(?<!maybe_)unserialize\s*\(")
SSL_RE = re.compile(r"['\"]sslverify['\"]\s*=>\s*(?:false|0)\b|CURLOPT_SSL_VERIFYPEER\s*,\s*(?:false|0)\b")
FIXED_HOST_RE = re.compile(r"\s*(?:['\"]https?://[^'\"$]+/|(?:self|static|[A-Z]\w*)::[A-Z_]+|[A-Z_]{3,}\b)")
REMOTE_RE = re.compile(r"\b(wp_remote_get|wp_remote_post|wp_remote_request|wp_remote_head|"
                       r"download_url|file_get_contents|curl_init)\s*\(")


def detect_sinks(clean, funcs, all_funcs):
    taint_cache = {}

    def taint_at(offset):
        body = enclosing_body(funcs, offset, clean)
        key = id(body)
        if key not in taint_cache:
            taint_cache[key] = tainted_vars(body)
        return taint_cache[key]

    for m in WPDB_RE.finditer(clean):
        args = split_args(call_args(clean, m))
        if not args or args[0].startswith("$wpdb->prepare") or "$" not in args[0]:
            continue
        hot = is_tainted(args[0], taint_at(m.start()))
        yield ("sql-not-prepared", "high", "high" if hot else "low", m.start(),
               "SQL built from a variable without $wpdb->prepare()"
               + (", and the variable comes from request input." if hot else "."),
               "Trace each variable in the query back to its source; only constants are safe.",
               None)

    for m in LDAP_RE.finditer(clean):
        args = split_args(call_args(clean, m))
        if len(args) < 3 or "$" not in args[2]:
            continue
        hot = is_tainted(args[2], taint_at(m.start()))
        escaped = "ldap_escape" in clean
        conf = "high" if hot and not escaped else "low" if escaped else "medium"
        yield ("ldap-filter-not-escaped", "high", conf, m.start(),
               "LDAP filter built from a variable; unescaped input can widen the search.",
               "Trace every value in the filter: each must pass ldap_escape(..., LDAP_ESCAPE_FILTER).",
               None)

    for m in UNSERIALIZE_RE.finditer(clean):
        arg = call_args(clean, m)
        if "allowed_classes" in arg:
            continue
        hot = is_tainted(arg, taint_at(m.start()))
        yield ("unserialize-input", "high" if hot else "medium", "high" if hot else "low", m.start(),
               "unserialize() without allowed_classes can instantiate objects (PHP object injection).",
               "Can a request, option or remote response control the serialized string?", None)

    for m in SSL_RE.finditer(clean):
        yield ("tls-verification-off", "medium", "high", m.start(),
               "TLS certificate verification is turned off for an outbound request.",
               "Check whether this runs in production, not only in local development.", None)

    for m in REMOTE_RE.finditer(clean):
        args = split_args(call_args(clean, m))
        if not args or not is_tainted(args[0], taint_at(m.start())):
            continue
        first = re.search(re.escape(args[0]) + r"\s*=\s*([^;]+);",
                          enclosing_body(funcs, m.start(), clean)) if args[0].startswith("$") else None
        if first and FIXED_HOST_RE.match(first.group(1)):
            yield ("remote-url-from-input", "medium", "low", m.start(),
                   f"{m.group(1)}() puts request input into the path or query of a fixed host.",
                   "Is the input validated (for example digits only), so it cannot add path "
                   "segments or query parameters?", None)
            continue
        yield ("remote-url-from-input", "high", "medium", m.start(),
               f"{m.group(1)}() fetches a URL taken from request input (SSRF): a caller can "
               "make the server request internal hosts.",
               "Is the URL checked against an allowlist, or is wp_safe_remote_get() used?",
               None)


DETECTORS = [
    ("rest-missing-permission-callback", "REST route with no permission_callback"),
    ("rest-public-route", "REST route open to everyone; ranked by what its callback does"),
    ("rest-permission-without-capability", "permission callback that checks no capability"),
    ("ajax-nopriv-handler", "wp_ajax_nopriv_ / admin_post_nopriv_ handler"),
    ("handler-without-nonce", "AJAX / admin-post / network edit handler with no nonce check"),
    ("handler-without-capability", "logged-in handler with no capability check"),
    ("sql-not-prepared", "$wpdb query built from a variable without prepare()"),
    ("ldap-filter-not-escaped", "LDAP filter built from a variable"),
    ("unserialize-input", "unserialize() without allowed_classes"),
    ("tls-verification-off", "sslverify false / CURLOPT_SSL_VERIFYPEER false"),
    ("remote-url-from-input", "outbound request to a URL from request input (SSRF)"),
]


# --------------------------------------------------------------------------
# driver
# --------------------------------------------------------------------------

def php_files(paths):
    for root in paths:
        p = Path(root)
        files = [p] if p.is_file() else sorted(p.rglob("*.php"))
        for f in files:
            if f.suffix == ".php" and not (set(f.parts) & EXCLUDE_PARTS):
                yield f


def collect(paths):
    sources = []
    for f in php_files(paths):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        clean = clean_php(text)
        sources.append((f, text, clean, functions(clean)))

    all_funcs = {}
    for _f, _t, _c, funcs in sources:
        for name, spans in funcs.items():
            all_funcs.setdefault(name, []).extend(spans)

    rows = []
    for f, text, clean, funcs in sources:
        lines = text.splitlines()
        for gen in (detect_rest, detect_hooks, detect_sinks):
            for det, sev, conf, offset, why, verify, probe in gen(clean, funcs, all_funcs):
                ln = line_of(clean, offset)
                rows.append({
                    "detector": det, "severity": sev, "confidence": conf,
                    "score": SEVERITY_WEIGHT[sev] * CONFIDENCE_WEIGHT[conf],
                    "file": str(f), "line": ln, "evidence": line_text(lines, ln),
                    "why": why, "verify": verify, "probe": probe,
                })
    return rows, len(sources)


def parse_args(argv):
    ap = argparse.ArgumentParser(
        usage="hunt-bug-candidates.py [--path P ...] [--top N] [--skip N] [--json] [--list-detectors]",
        description="Rank likely bugs in a block plugin's PHP API surface (bug-hunt mode).")
    ap.add_argument("--path", action="append", help="folder or file to scan (default: current folder)")
    ap.add_argument("--top", type=int, default=3, help="candidates to show (default 3)")
    ap.add_argument("--skip", type=int, default=0, help="skip the first N ranked candidates")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--list-detectors", action="store_true", help="list detectors and exit")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.list_detectors:
        for did, desc in DETECTORS:
            print(f"{did:36} {desc}")
        return 0

    paths = args.path or ["."]
    rows, scanned = collect(paths)
    rows.sort(key=lambda r: (-r["score"], r["file"], r["line"], r["detector"]))
    total = len(rows)
    window = rows[args.skip:args.skip + max(args.top, 1)]

    if args.json:
        print(json.dumps({"scanned_files": scanned, "total_candidates": total,
                          "skipped": args.skip, "candidates": window}, indent=2))
        return 0
    if not total:
        print(f"No candidates across {scanned} PHP files in: {', '.join(paths)}")
        print("A clean result means these classes were not found, not that the plugin is bug-free.")
        return 0
    if not window:
        print(f"{total} candidate(s) found but --skip {args.skip} passed them all.")
        return 0

    print(f"Bug-hunt candidates: {total} hit(s) across {scanned} PHP files, ranked by severity x confidence.")
    print("Heuristics only. Verify #1 in the code before reporting it; if it does not hold up, "
          "re-run with --skip.\n")
    for i, r in enumerate(window, start=args.skip + 1):
        print(f"#{i}  score {r['score']}  {r['severity'].upper()}/{r['confidence']}-confidence  {r['detector']}")
        print(f"    {r['file']}:{r['line']}")
        print(f"    evidence: {r['evidence']}")
        print(f"    why: {r['why']}")
        print(f"    verify: {r['verify']}")
        if r["probe"]:
            print(f"    probe: {r['probe']}")
        print()
    remaining = total - (args.skip + len(window))
    if remaining > 0:
        print(f"({remaining} lower-ranked candidate(s) not shown.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

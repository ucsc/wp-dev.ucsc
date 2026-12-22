"""Detector tests for skills/wp-audit/scripts/hunt-bug-candidates.py.

Every registered detector must fire on its fixture and stay quiet on the matching
clean case, so a detector that silently stops matching fails here instead of
leaving a confident ranked list built from whatever detectors remain.
"""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "wp-audit" / "scripts" / "hunt-bug-candidates.py"
spec = importlib.util.spec_from_file_location("hunt_bug_candidates", SCRIPT)
hunt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hunt)


def detectors_for(tmp_path, php):
    (tmp_path / "plugin.php").write_text("<?php\n" + php)
    rows, _ = hunt.collect([str(tmp_path)])
    return {r["detector"] for r in rows}, rows


CASES = {
    "rest-missing-permission-callback": (
        "register_rest_route('ns/v1', '/x', array('methods' => 'GET', 'callback' => 'cb'));\n"
        "function cb() { return 1; }\n",
        "register_rest_route('ns/v1', '/x', array('methods' => 'GET', 'callback' => 'cb',\n"
        "  'permission_callback' => 'perm'));\n"
        "function cb() { return 1; }\n"
        "function perm() { return current_user_can('edit_posts'); }\n",
    ),
    "rest-public-route": (
        "register_rest_route('ns/v1', '/x', array('methods' => 'POST', 'callback' => 'cb',\n"
        "  'permission_callback' => function() {return true;}));\n"
        "function cb($r) { wp_mail('a@b.c', 's', $r->get_param('m')); }\n",
        "register_rest_route('ns/v1', '/x', array('methods' => 'POST', 'callback' => 'cb',\n"
        "  'permission_callback' => 'perm'));\n"
        "function cb($r) { wp_mail('a@b.c', 's', 'm'); }\n"
        "function perm() { return current_user_can('edit_posts'); }\n",
    ),
    "rest-permission-without-capability": (
        "register_rest_route('ns/v1', '/x', array('methods' => 'POST', 'callback' => 'cb',\n"
        "  'permission_callback' => array($this, 'perm')));\n"
        "function cb() { return 1; }\n"
        "function perm() { return is_user_logged_in(); }\n",
        "register_rest_route('ns/v1', '/x', array('methods' => 'POST', 'callback' => 'cb',\n"
        "  'permission_callback' => array($this, 'perm')));\n"
        "function cb() { return 1; }\n"
        "function perm() { return current_user_can('manage_options'); }\n",
    ),
    "ajax-nopriv-handler": (
        "add_action('wp_ajax_nopriv_go', 'go');\n"
        "function go() { check_ajax_referer('n'); update_option('x', 1); }\n",
        "add_action('wp_ajax_go', 'go');\n"
        "function go() { check_ajax_referer('n'); if (!current_user_can('edit_posts')) return; update_option('x', 1); }\n",
    ),
    "handler-without-nonce": (
        "add_action('wp_ajax_go', array($this, 'go'));\n"
        "function go() { if (!current_user_can('edit_posts')) return; update_option('x', 1); }\n",
        "add_action('wp_ajax_go', array($this, 'go'));\n"
        "function go() { guard(); update_option('x', 1); }\n"
        "function guard() { check_ajax_referer('n'); return current_user_can('edit_posts'); }\n",
    ),
    "handler-without-capability": (
        "add_action('admin_post_go', 'go');\n"
        "function go() { check_admin_referer('n'); update_option('x', $_POST['x']); }\n",
        "add_action('admin_post_go', 'go');\n"
        "function go() { check_admin_referer('n'); if (!current_user_can('manage_options')) wp_die(); }\n",
    ),
    "sql-not-prepared": (
        "function q() { global $wpdb; $id = $_GET['id'];\n"
        "  return $wpdb->get_results(\"SELECT * FROM t WHERE id = $id\"); }\n",
        "function q() { global $wpdb; $id = $_GET['id'];\n"
        "  return $wpdb->get_results($wpdb->prepare('SELECT * FROM t WHERE id = %d', $id)); }\n",
    ),
    "ldap-filter-not-escaped": (
        "function f($c) { $u = $_GET['u']; return ldap_search($c, 'ou=people', \"(uid=$u)\"); }\n",
        "function f($c) { return ldap_search($c, 'ou=people', '(objectClass=person)'); }\n",
    ),
    "unserialize-input": (
        "function f() { return unserialize($_COOKIE['c']); }\n",
        "function f() { return unserialize($_COOKIE['c'], ['allowed_classes' => false]); }\n",
    ),
    "tls-verification-off": (
        "wp_remote_get('https://x.test/', array('sslverify' => false));\n",
        "wp_remote_get('https://x.test/', array('sslverify' => true));\n",
    ),
    "remote-url-from-input": (
        "function f($request) { $url = $request->get_param('u'); return wp_remote_get($url); }\n",
        "function f($request) { $url = $request->get_param('u'); return wp_safe_remote_get($url); }\n",
    ),
}


def test_every_registered_detector_has_a_case():
    assert {d for d, _ in hunt.DETECTORS} == set(CASES)


@pytest.mark.parametrize("detector", sorted(CASES))
def test_detector_fires(tmp_path, detector):
    found, _ = detectors_for(tmp_path, CASES[detector][0])
    assert detector in found


@pytest.mark.parametrize("detector", sorted(CASES))
def test_detector_quiet_on_clean_case(tmp_path, detector):
    found, _ = detectors_for(tmp_path, CASES[detector][1])
    assert detector not in found


def test_commented_out_code_is_ignored_and_lines_are_kept(tmp_path):
    php = ("/* register_rest_route('ns/v1', '/old', array()); */\n"
           "// add_action('wp_ajax_nopriv_old', 'old');\n"
           "$u = 'https://x.test/#frag';\n"
           "function f() { return unserialize($_COOKIE['c']); }\n"
           "function old() { return 1; }\n")
    found, rows = detectors_for(tmp_path, php)
    assert found == {"unserialize-input"}
    assert rows[0]["line"] == 5


def test_inline_html_apostrophes_do_not_break_parsing(tmp_path):
    php = ("function t() { ?>\n<p>Don't stop</p>\n<?php }\n"
           "function f() { return unserialize($_COOKIE['c']); }\n")
    found, _ = detectors_for(tmp_path, php)
    assert "unserialize-input" in found


def test_route_namespace_constant_is_resolved(tmp_path):
    php = ("class A { private const NS = 'ucsc/v1';\n"
           "function r() { register_rest_route(self::NS, '/terms', array('methods' => 'GET',\n"
           "  'callback' => 'cb', 'permission_callback' => '__return_true')); } }\n"
           "function cb() { return 1; }\n")
    _, rows = detectors_for(tmp_path, php)
    assert "/ucsc/v1/terms" in rows[0]["probe"]


def test_fixed_host_path_input_is_ranked_below_open_url(tmp_path):
    php = ("function a($request) { $url = 'https://api.test/x/' . $request->get_param('t'); return wp_remote_get($url); }\n"
           "function b($request) { $url = $request->get_param('u'); return wp_remote_get($url); }\n")
    _, rows = detectors_for(tmp_path, php)
    scores = sorted(r["score"] for r in rows if r["detector"] == "remote-url-from-input")
    assert scores == [2, 6]


def test_vendor_and_tests_are_excluded(tmp_path):
    for d in ("vendor", "tests"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "x.php").write_text("<?php\nunserialize($_COOKIE['c']);\n")
    rows, scanned = hunt.collect([str(tmp_path)])
    assert rows == [] and scanned == 0


def test_json_window_and_skip(tmp_path, capsys, monkeypatch):
    (tmp_path / "p.php").write_text("<?php\n" + CASES["unserialize-input"][0] + CASES["tls-verification-off"][0])
    monkeypatch.chdir(tmp_path)
    assert hunt.main(["--json", "--top", "1", "--skip", "1"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["total_candidates"] == 2 and len(out["candidates"]) == 1

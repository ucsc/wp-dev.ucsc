#!/usr/bin/env python3
"""Check or repair source-backed Claude marketplace registrations.

Default: inspect both plugins without changing settings. --repair installs a
missing/disabled registration only when its local marketplace points at the
expected parent; it refuses to overwrite a registration using another source.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def run_json(*args, cwd):
    result = subprocess.run(['claude', *args, '--json'], cwd=cwd, text=True,
                            capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return json.loads(result.stdout)


def inspect(plugins, markets, spec):
    source = spec['source'].resolve()
    market = next((x for x in markets if x.get('name') == spec['market']), None)
    if not source.is_dir():
        return 'blocked', f'source directory missing: {source}'
    if not market or market.get('source') != 'directory':
        return 'blocked', f'local marketplace {spec["market"]} is not registered'
    market_path = Path(market.get('path', '')).expanduser().resolve()
    if market_path != source.parent.parent:
        return 'blocked', f'marketplace points to {market_path}, expected {source.parent.parent}'
    try:
        manifest = json.loads((market_path / '.claude-plugin' / 'marketplace.json').read_text())
        name = spec['id'].split('@', 1)[0]
        entries = [entry for entry in manifest.get('plugins', []) if entry.get('name') == name]
        if len(entries) != 1 or not isinstance(entries[0].get('source'), str):
            return 'blocked', f'marketplace must contain one local source entry for {name}'
        relative = Path(entries[0]['source'])
        if relative.is_absolute() or '..' in relative.parts:
            return 'blocked', f'marketplace source for {name} is not a safe relative path'
        entry_source = (market_path / relative).resolve()
        if entry_source != source:
            return 'blocked', f'marketplace entry reads {entry_source}, expected {source}'
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        return 'blocked', f'cannot validate marketplace entry: {exc}'
    row = next((p for p in plugins if p.get('id') == spec['id']), None)
    if row and row.get('readFromFolder'):
        actual = Path(row['readFromFolder']).expanduser().resolve()
        if actual != source:
            return 'blocked', f'registration reads {actual}, expected {source}'
    if row and row.get('enabled') and row.get('readFromFolder') and row.get('scope') == spec['scope']:
        return 'ok', f'{spec["scope"]} scope reads {source}'
    if row and row.get('scope') != spec['scope']:
        return 'blocked', f'installed at {row.get("scope")} scope, expected {spec["scope"]}; inspect before changing scope'
    return 'missing', f'not enabled from {source} at {spec["scope"]} scope'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repair', action='store_true', help='install missing registrations with the Claude CLI')
    parser.add_argument('--wp-source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--laravel-source', type=Path, default=Path.home() / '_code/_laravel/common-skills/.claude/plugins/ucsc-laravel-vue-dev')
    args = parser.parse_args(argv)
    specs = [
        dict(id='ucsc-wp-block-dev@ucsc-wordpress', market='ucsc-wordpress', scope='local', source=args.wp_source),
        dict(id='ucsc-laravel-vue-dev@ucsc-its', market='ucsc-its', scope='user', source=args.laravel_source),
    ]
    # Local scope is tied to the working project, not the plugin directory.
    wp_root = args.wp_source.resolve().parents[2]
    try:
        plugins = run_json('plugin', 'list', cwd=wp_root)
        markets = run_json('plugin', 'marketplace', 'list', cwd=wp_root)
        for spec in specs:
            state, message = inspect(plugins, markets, spec)
            if state == 'missing' and args.repair:
                exists = any(p.get('id') == spec['id'] for p in plugins)
                action = 'enable' if exists else 'install'
                result = subprocess.run(['claude', 'plugin', action, spec['id'], '--scope', spec['scope']], cwd=wp_root, text=True, capture_output=True, timeout=60)
                if result.returncode:
                    print(f'FAIL {spec["id"]}: {result.stderr.strip() or result.stdout.strip()}')
                    continue
                plugins = run_json('plugin', 'list', cwd=wp_root)
                state, message = inspect(plugins, markets, spec)
            print(f'{state.upper()} {spec["id"]}: {message}')
        return int(any(inspect(plugins, markets, spec)[0] != 'ok' for spec in specs))
    except (OSError, subprocess.TimeoutExpired, ValueError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

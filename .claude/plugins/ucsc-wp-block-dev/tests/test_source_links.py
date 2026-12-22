"""Source registration checks must not silently replace another checkout."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/wp-maintainer/scripts/source-links.py'
spec = importlib.util.spec_from_file_location('source_links', SCRIPT)
source_links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source_links)


def setup(tmp_path):
    source = tmp_path / '.claude/plugins/example'
    source.mkdir(parents=True)
    item = {'source': source, 'market': 'local', 'id': 'example@local', 'scope': 'local'}
    market = source.parent.parent
    (market / '.claude-plugin').mkdir()
    (market / '.claude-plugin/marketplace.json').write_text(json.dumps({
        'plugins': [{'name': 'example', 'source': './plugins/example'}],
    }))
    markets = [{'name': 'local', 'source': 'directory', 'path': str(market)}]
    return item, markets


def test_valid_and_disabled_registration(tmp_path):
    item, markets = setup(tmp_path)
    registration = {'id': item['id'], 'scope': 'local', 'enabled': True,
                    'readFromFolder': str(item['source'])}
    assert source_links.inspect([registration], markets, item)[0] == 'ok'
    registration['enabled'] = False
    assert source_links.inspect([registration], markets, item)[0] == 'missing'


def test_never_repairs_unexpected_source_or_scope(tmp_path):
    item, markets = setup(tmp_path)
    registration = {'id': item['id'], 'scope': 'local', 'enabled': True,
                    'readFromFolder': str(tmp_path / 'other')}
    assert source_links.inspect([registration], markets, item)[0] == 'blocked'
    registration['readFromFolder'] = str(item['source'])
    registration['scope'] = 'user'
    assert source_links.inspect([registration], markets, item)[0] == 'blocked'
    markets[0]['path'] = str(tmp_path / 'another-market')
    assert source_links.inspect([], markets, item)[0] == 'blocked'


def test_wrong_marketplace_entry_blocks_missing_registration(tmp_path):
    item, markets = setup(tmp_path)
    manifest = item['source'].parent.parent / '.claude-plugin/marketplace.json'
    manifest.write_text(json.dumps({'plugins': [{'name': 'example', 'source': './plugins/other'}]}))
    state, reason = source_links.inspect([], markets, item)
    assert state == 'blocked'
    assert 'marketplace entry' in reason


def test_repair_does_not_install_unverified_entry(tmp_path, monkeypatch):
    item, markets = setup(tmp_path)
    manifest = item['source'].parent.parent / '.claude-plugin/marketplace.json'
    manifest.write_text(json.dumps({'plugins': [{'name': 'ucsc-wp-block-dev', 'source': './plugins/other'}]}))
    markets[0]['name'] = 'ucsc-wordpress'
    called = []
    monkeypatch.setattr(source_links, 'run_json', lambda *a, **k: markets if 'marketplace' in a else [])
    monkeypatch.setattr(source_links.subprocess, 'run', lambda *a, **k: called.append(a) or SimpleNamespace(returncode=0))
    assert source_links.main(['--repair', '--wp-source', str(item['source']), '--laravel-source', str(tmp_path / 'missing')]) == 1
    assert called == []


def test_repair_installs_only_the_verified_missing_plugin(tmp_path, monkeypatch):
    markets, sources, installed = [], [], []
    for directory, name, market_name in [
        ('wp', 'ucsc-wp-block-dev', 'ucsc-wordpress'),
        ('laravel', 'ucsc-laravel-vue-dev', 'ucsc-its'),
    ]:
        market = tmp_path / directory / '.claude'
        source = market / 'plugins' / name
        source.mkdir(parents=True)
        (market / '.claude-plugin').mkdir()
        (market / '.claude-plugin/marketplace.json').write_text(json.dumps({
            'plugins': [{'name': name, 'source': f'./plugins/{name}'}],
        }))
        markets.append({'name': market_name, 'source': 'directory', 'path': str(market)})
        sources.append(source)
    installed.append({'id': 'ucsc-laravel-vue-dev@ucsc-its', 'scope': 'user',
                      'enabled': True, 'readFromFolder': str(sources[1])})
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        installed.append({'id': command[3], 'scope': command[5],
                          'enabled': True, 'readFromFolder': str(sources[0])})
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(source_links, 'run_json', lambda *a, **k: markets if 'marketplace' in a else installed)
    monkeypatch.setattr(source_links.subprocess, 'run', run)
    assert source_links.main(['--repair', '--wp-source', str(sources[0]), '--laravel-source', str(sources[1])]) == 0
    assert calls == [['claude', 'plugin', 'install', 'ucsc-wp-block-dev@ucsc-wordpress', '--scope', 'local']]

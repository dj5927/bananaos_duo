#!/usr/bin/env python3
"""Duo OTA metadata checks using the production updater, with only curl mocked."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'build/source/system/rootfs/usr/libexec/banana'
UPDATER = Path(os.environ.get('DUOLITE_QA_UPDATER', SOURCE / 'update'))
HELPER = Path(os.environ.get('DUOLITE_QA_HELPER', SOURCE / 'update-duolite-boot'))
FEED = 'https://api.github.com/repos/dj5927/bananaos_duo/releases?per_page=20'
MOCK = '''#!/bin/sh
printf '%%s\\n' "$*" >> "$MOCK/calls"
while [ $# -gt 0 ]; do
    case "$1" in -D) hdr=$2; shift;; -o) out=$2; shift;; esac
    last=$1; shift
done
[ "$last" = '%s' ] || exit 95
read -r code < "$MOCK/http"
[ ! -f "$MOCK/hold" ] || /usr/bin/sleep 0.65
printf 'ETag: "fixture-duo"\\r\\n' > "$hdr"
[ ! -f "$MOCK/headers" ] || cat "$MOCK/headers" >> "$hdr"
if [ "$code" = dns ]; then printf 000; exit 6; fi
if [ "$code" = 200 ]; then cp "$MOCK/feed.json" "$out"; fi
printf '%%s' "$code"
''' % FEED


def release(version, board='duolite', *, pre=True, draft=False, checksum=True):
    base = f'https://github.com/dj5927/bananaos_duo/releases/download/v{version}/'
    return {'tag_name': f'v{version}', 'draft': draft, 'prerelease': pre, 'assets': [
        {'size': 100, 'browser_download_url': base + f'banana-{board}-{version}.update.tar'},
        *([{'size': 81, 'browser_download_url': base + f'SHA256SUMS-{board}.txt'}] if checksum else [])]}


def fields(out):
    return dict(line.split('=', 1) for line in out.splitlines() if '=' in line)


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='duolite-ota-refresh-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for d in ('bin', 'run', 'data'):
            (self.root / d).mkdir()
        for n, data in [('curl', MOCK), ('sleep', '#!/bin/sh\nexit 0\n')]:
            p = self.root / 'bin' / n
            p.write_text(data)
            p.chmod(0o755)
        self.env = dict(os.environ, BANANA_BOARD='duolite', BANANA_VERSION='0.8.0-alpha.1',
                        BANANA_DATA=str(self.root / 'data'), BANANA_RUN=str(self.root / 'run'),
                        BANANA_UPDATE_BOOT_HELPER=str(HELPER.resolve()), MOCK=str(self.root),
                        PATH=str(self.root / 'bin') + ':' + os.environ['PATH'])
        for name in ('BANANA_UPDATE_FEED', 'BANANA_UPDATE_BETA_FEED', 'BANANA_UPDATE_REUSE',
                     'BANANA_UPDATE_CURL'):
            self.env.pop(name, None)
        self.cache = self.root / 'data/updates/.check'
        self.cmd = ['sh', str(UPDATER.resolve()), 'check']
        self.answer('200', [release('0.8.0-alpha.2')])

    def answer(self, code, feed=None, headers=''):
        (self.root / 'http').write_text(code + '\n')
        (self.root / 'headers').write_text(headers)
        if feed is not None:
            (self.root / 'feed.json').write_text(json.dumps(feed))

    def call(self, *args, status=0, **env):
        run = subprocess.run([*self.cmd, *args], env={**self.env, **env}, text=True,
                             capture_output=True, timeout=8)
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return fields(run.stdout)

    def settings(self, text):
        (self.root / 'data/settings.conf').write_text(text)

    def calls(self):
        path = self.root / 'calls'
        return path.read_text().splitlines() if path.exists() else []

    def test_default_url_and_board_and_checksum_selection(self):
        self.answer('200', [release('10.0.0', 'rgds', pre=False), release('9.0.0', draft=True),
                            release('8.0.0', checksum=False), release('0.8.0-alpha.2')])
        r = self.call()
        self.assertEqual(('newer', '0.8.0-alpha.2', 'network', '200'),
                         (r['state'], r['latest'], r['check_source'], r['http_code']))
        self.assertEqual('banana-duolite-0.8.0-alpha.2.update.tar', r['file'])
        self.assertTrue(r['sums'].endswith('/v0.8.0-alpha.2/SHA256SUMS-duolite.txt'))
        self.assertTrue(self.calls()[0].endswith(FEED))
        self.assertFalse((self.cache.parent / '.check-ko512').exists())

    def test_manual_skips_fresh_and_expired_cache_including_after_daily(self):
        self.answer('200', [release('0.8.0-alpha.1')])
        self.assertEqual(self.call()['state'], 'current')
        self.settings('update_daily = on\n')
        self.answer('200', [release('0.8.0-alpha.2')])
        self.assertEqual(self.call('--daily'), {})
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(self.call()['latest'], '0.8.0-alpha.2')
        self.assertIn('Cache-Control: no-cache', self.calls()[-1])
        self.assertIn('If-None-Match: "fixture-duo"', self.calls()[-1])
        self.cache.write_text(self.cache.read_text().replace('fetched=' + fields(self.cache.read_text())['fetched'], 'fetched=1'))
        self.answer('200', [release('0.8.0-alpha.3')])
        self.assertEqual(self.call()['latest'], '0.8.0-alpha.3')

    def test_304_is_network_validation_only_with_cache(self):
        self.answer('304')
        self.assertIn('without a cached', self.call(status=1)['error'])
        self.answer('200')
        self.call()
        self.answer('304')
        r = self.call()
        self.assertEqual(('newer', '304', 'network'), (r['state'], r['http_code'], r['check_source']))

    def test_403_429_and_dns_keep_exact_last_result(self):
        first = self.call()
        for code, headers, reason in [
            ('403', 'x-RATELIMIT-Remaining: 36\n', 'refused'),
            ('403', 'x-RATELIMIT-Remaining: 0\n', 'limited'),
            ('429', 'rEtRy-AfTeR: 47\n', '47 seconds'),
            ('dns', '', "couldn't be looked up"),
        ]:
            with self.subTest(code=code, headers=headers):
                self.answer(code, headers=headers)
                r = self.call(status=1)
                self.assertEqual(('error', 'newer', '0.8.0-alpha.2', first['checked']),
                                 (r['state'], r['last_state'], r['latest'], r['checked']))
                self.assertIn(reason, r['error'])
                self.assertEqual('6' if code == 'dns' else '0', r['curl_code'])
                self.assertEqual('000' if code == 'dns' else code, r['http_code'])

    def test_context_rejects_prior_version_and_disabled_test_channel(self):
        self.call()
        self.answer('403')
        for changed in ({'BANANA_VERSION': '0.8.0-alpha.2'}, {}):
            if not changed:
                self.settings('update_prerelease = off\n')
            r = self.call(status=1, **changed)
            self.assertFalse({'last_state', 'latest', 'file', 'url', 'sums', 'checked'} & r.keys())
        self.answer('200')
        self.assertEqual(self.call()['state'], 'none')
        self.answer('200', [release('0.8.0-alpha.2'), release('0.8.0', pre=False)])
        stable = self.call()
        self.assertEqual(('newer', '0.8.0', '0'), (stable['state'], stable['latest'], stable['prerelease']))
        self.answer('200', [release('0.8.0-alpha.2')])
        self.settings('update_prerelease = on\n')
        self.assertEqual(self.call(BANANA_VERSION='0.8.0-alpha.2')['state'], 'current')

    def test_failure_to_save_does_not_echo_old_success(self):
        self.call()
        old = self.cache.read_bytes()
        self.cache.with_name('.check.new').mkdir()
        self.answer('403')
        r = subprocess.run(self.cmd, env=self.env, text=True, capture_output=True, timeout=8)
        self.assertEqual(1, r.returncode)
        self.assertEqual('', r.stdout)
        self.assertIn("couldn't save the failed check", r.stderr)
        self.assertEqual(old, self.cache.read_bytes())

    def test_non_feed_response_does_not_replace_last_feed(self):
        self.call()
        cache_body = (self.cache.parent / '.feed-duolite.json').read_bytes()
        (self.root / 'feed.json').write_text('<html>Gateway login</html>')
        r = self.call(status=1)
        self.assertEqual('newer', r['last_state'])
        self.assertIn('invalid release list', r['error'])
        self.assertEqual(cache_body, (self.cache.parent / '.feed-duolite.json').read_bytes())
        self.answer('200', [])
        self.assertEqual('none', self.call()['state'])

    def test_two_concurrent_manual_requests_share_one_result(self):
        for code, status in [('200', 0), ('429', 1)]:
            with self.subTest(code=code):
                self.answer(code)
                (self.root / 'hold').touch()
                n = len(self.calls())
                a = subprocess.Popen(self.cmd, env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                deadline = time.monotonic() + 5
                while len(self.calls()) == n and time.monotonic() < deadline:
                    time.sleep(.005)
                self.assertEqual(n + 1, len(self.calls()))
                other = self.call(status=status)
                out, err = a.communicate(timeout=5)
                self.assertEqual(status, a.returncode, err)
                self.assertEqual(fields(out), other)
                self.assertEqual(n + 1, len(self.calls()))

    @unittest.skipUnless(os.environ.get('DUOLITE_QA_ALPHA2_FEED'), 'no archived official alpha.2 fixture supplied')
    def test_archived_official_release_metadata(self):
        data = Path(os.environ['DUOLITE_QA_ALPHA2_FEED']).read_bytes()
        self.assertEqual('94041d6fc64907dd3522f345a30d6bf4b0a6db34ac8a5041a9e6a943feed0e1c', hashlib.sha256(data).hexdigest())
        self.answer('200')
        (self.root / 'feed.json').write_bytes(data)
        r = self.call()
        self.assertEqual(('newer', '0.8.0-alpha.2', '318218240'), (r['state'], r['latest'], r['size']))
        self.assertTrue(r['url'].endswith('/v0.8.0-alpha.2/banana-duolite-0.8.0-alpha.2.update.tar'))
        self.assertTrue(r['sums'].endswith('/v0.8.0-alpha.2/SHA256SUMS-duolite.txt'))


if __name__ == '__main__':
    unittest.main(verbosity=2)

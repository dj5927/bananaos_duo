#!/usr/bin/env python3
"""Derive/verify a Duo wrapper from an explicitly committed integration snapshot.

Never operates on the integration index or working tree. Run on a disposable
wrapper checkout with no unrelated overlay/patch changes. No build or upload.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

WRAPPER = Path(__file__).resolve().parents[1]
DONOR = '760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32'
STOCK = 'd43fbd2cb40ee735f633c79a0524eb5d3179ee7c'
PATCH = '0001-duolite-rebase-rgds-0.8.0.38.patch'
MENU_PATCH = '0002-original-menu-integration.patch'
REL = 'buildroot/board/duolite/RELEASE'
BOOT = 'buildroot/board/duolite/openabl/'
SHELL_UPDATER = 'system/rootfs/usr/libexec/banana/'
STOCK_UPDATERS = {
    'update': ('100755', '539d5a34710aa5840b16f944232127d330e1b5dc'),
    'update-duolite-boot': ('100755', '8f9f481acc3022d937f37bfec9949ee6f66d8f27'),
}
MENU_ROOT = 'ui/third_party/banana_menu/'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def listing(repo, tree, *paths):
    entries = {}
    for line in git(repo, 'ls-tree', '-r', '-z', tree, '--', *paths).split(b'\0'):
        if not line:
            continue
        meta, raw = line.split(b'\t', 1)
        mode, kind, oid = meta.decode('ascii').split()
        path = raw.decode('utf-8')
        p = Path(path)
        if (p.is_absolute() or any(part in {'..', '.', '.git'} for part in p.parts)
                or kind != 'blob' or mode not in {'100644', '100755', '120000'}):
            raise ValueError(f'unexpected tree entry: {line!r}')
        entries[path] = mode, oid
    return entries


def blob(repo, entry):
    return git(repo, 'cat-file', 'blob', entry[1])


def file_id(contents):
    return hashlib.sha1(b'blob ' + str(len(contents)).encode() + b'\0' + contents).hexdigest()


def protected_expected(wrapper):
    old = listing(wrapper, STOCK, "overlay/" + BOOT)
    return {
        path.removeprefix('overlay/'): entry
        for path, entry in old.items()
        if path.startswith('overlay/' + BOOT)
    } | {SHELL_UPDATER + path: entry for path, entry in STOCK_UPDATERS.items()}


def validate(repo, wrapper, expected):
    for path, entry in protected_expected(wrapper).items():
        if expected.get(path) != entry:
            raise ValueError(f'protected stock path differs: {path}')
    props = json.loads((wrapper/'sources.json').read_text())
    if props['BananaLinux'] != {'url':'https://github.com/dj5927/BananaLinux.git','commit':DONOR}:
        raise ValueError('Pin the exact fork donor in sources.json first')
    menu = props['BananaFront']
    menu_pins = menu['sha256'] | {'COPYING': menu['license_sha256']}
    for relative, sha in menu_pins.items():
        entry = expected.get(MENU_ROOT + relative)
        if entry is None or entry[0] != '100644':
            raise ValueError(f'missing pinned upstream menu file: {relative}')
        data = blob(repo, entry)
        if hashlib.sha256(data).hexdigest() == sha:
            continue
        # The old thin wrapper intentionally patches only menu.c after fetching
        # it. Reverse that exact reviewed patch and recheck the upstream pin.
        if relative != 'menu.c':
            raise ValueError(f'vendored menu is not the pinned upstream: {relative}')
        patch = git(wrapper, 'show', STOCK + ':patches/' + MENU_PATCH)
        with tempfile.TemporaryDirectory(prefix='duolite-menu-check.') as d:
            path = Path(d)/MENU_ROOT/'menu.c'
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            subprocess.run(['git', '-C', d, 'apply', '-R'], input=patch, check=True)
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise ValueError('Menu differs beyond the reviewed stock patch')
    return {MENU_ROOT + name for name in menu_pins}


def destination_version(wrapper):
    val = (wrapper/'VERSION').read_bytes()
    if not re.fullmatch(rb'0\.8\.[0-9]+-alpha\.[1-9][0-9]*\n', val):
        raise ValueError('Set exact Duo 0.8 prerelease VERSION first')
    return val


def derive(repo, wrapper, commit, expected):
    donor = listing(repo, DONOR)
    menu = validate(repo, wrapper, expected)
    if donor.keys() & menu:
        raise ValueError('Inspect tracked donor assets against menu loader')
    additions = sorted(expected.keys() - donor.keys() - menu)
    edits = sorted(p for p in donor if expected.get(p) != donor[p])
    # Use pathspec literal semantics even for filenames containing metacharacters.
    patch = git(repo, '--literal-pathspecs', 'diff', '--no-ext-diff', '--binary',
                '--full-index', '--no-renames', DONOR, commit, '--', *edits)
    for dirname in ('overlay', 'patches'):
        status = git(wrapper, 'status', '--porcelain=v1', '--', dirname)
        if status:
            raise ValueError(f'refuse to replace dirty {dirname}; use a fresh wrapper')
    if len(additions) == 0 or len(edits) == 0 or REL not in additions or not patch:
        raise ValueError('The snapshot is not a full Duo integration')
    release = destination_version(wrapper)
    with tempfile.TemporaryDirectory(prefix='duolite-source-stage.', dir=wrapper) as temp:
        staging = Path(temp)
        (staging/'overlay').mkdir()
        (staging/'patches').mkdir()
        for path in additions:
            entry = expected[path]
            out = staging/'overlay'/path
            out.parent.mkdir(parents=True, exist_ok=True)
            data = release if path == REL else blob(repo, entry)
            if entry[0] == '120000':
                out.symlink_to(data.decode('utf-8'))
            else:
                out.write_bytes(data)
                out.chmod(0o755 if entry[0] == '100755' else 0o644)
        (staging/'patches'/PATCH).write_bytes(patch)
        (staging/'patches'/MENU_PATCH).write_bytes(git(wrapper, 'show', STOCK + ':patches/' + MENU_PATCH))
        for dirname in ('overlay', 'patches'):
            shutil.rmtree(wrapper/dirname)
            shutil.move(staging/dirname, wrapper/dirname)
    return {'additions': len(additions), 'edits_or_deletions': len(edits),
            'patch_bytes': len(patch), 'patch_sha256': hashlib.sha256(patch).hexdigest()}


def verify(wrapper, source, expected):
    release = destination_version(wrapper)
    expected = expected | {REL: ('100644', file_id(release))}
    actual = {}
    for f in source.rglob('*'):
        rel = f.relative_to(source)
        if rel.parts[0] in {'.git', '.buildroot', '.duolite-prepared'}:
            continue
        if f.is_symlink():
            actual[rel.as_posix()] = ('120000', file_id(bytes(f.readlink())))
        elif f.is_file():
            actual[rel.as_posix()] = ('100755' if f.stat().st_mode & 0o111 else '100644',
                                     file_id(f.read_bytes()))
    mismatch = sorted(p for p in expected.keys() | actual.keys() if expected.get(p) != actual.get(p))
    if mismatch:
        raise ValueError(f'{len(mismatch)} missing/extra/changed source paths: {mismatch[:20]}')
    return {'identical_tracked_paths': len(expected), 'release_override': release.decode().strip()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--integration-repo', type=Path, required=True)
    p.add_argument('--snapshot', required=True)
    p.add_argument('--verify-prepared', type=Path)
    args = p.parse_args()
    repo = args.integration_repo.resolve()
    if not re.fullmatch('[0-9a-f]{40}', args.snapshot):
        p.error('--snapshot must be the full immutable commit ID')
    commit = git(repo, 'rev-parse', '--verify', args.snapshot+'^{commit}').decode().strip()
    if commit != args.snapshot:
        p.error('--snapshot does not name an immutable commit')
    expected = listing(repo, commit)
    if args.verify_prepared:
        info = verify(WRAPPER, args.verify_prepared.resolve(), expected)
    else:
        info = derive(repo, WRAPPER, commit, expected)
    tree = git(repo, 'rev-parse', commit+'^{tree}').decode().strip()
    print(json.dumps({'donor': DONOR, 'integrated_snapshot': commit, 'snapshot_tree': tree, **info}, indent=2))


if __name__ == '__main__':
    main()

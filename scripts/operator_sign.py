"""Offline operator trust for local VERITY application image IDs (Linux)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NS = 'verity-operator-v1'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def output(*args, data=None):
    return subprocess.check_output(args, input=data, timeout=90, cwd=ROOT)


def private(path):
    require(path.is_absolute() and path == path.resolve() and not path.is_relative_to(ROOT)
            and path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077,
            "Require private, owned, absolute Linux path outside repository")


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def enroll(store, name, pub):
    key = pub.read_text().split()
    require(key[0] == 'ssh-ed25519' and len(key) >= 2, "Expected Ed25519 public key")
    public = (' '.join(key[:2]) + '\n').encode()
    output('ssh-keygen', '-lf', '-', data=public)
    with (store / (name + '.allowed')).open('xb') as f:
        f.write(name.encode() + b' ' + public)


def archive(rev):
    cmd = ['git']
    dot = ROOT / '.git'
    if dot.is_file() and re.match('gitdir: [A-Za-z]:/', dot.read_text()):
        gitdir = output('wslpath', '-u', dot.read_text().split(': ', 1)[1].strip()).decode().strip()
        cmd.append('--git-dir=' + str(Path(gitdir).parents[1]))
    return output(*cmd, 'archive', '--format=tar', rev, 'Dockerfile', '.mvn', 'mvnw', 'pom.xml', 'src')


def claim(revision, image, bom, signer):
    meta, = json.loads(output('docker', 'image', 'inspect', image))
    require(meta['Id'] == image and meta['Config']['Labels']['org.opencontainers.image.revision']
            == revision, "Image identity mismatch")
    digest = hashlib.sha256(archive(revision)).hexdigest()
    inv = json.loads(bom)
    md = inv['metadata']
    require(inv['bomFormat'] == 'CycloneDX' and inv['components']
            and md['component']['version'] == revision
            and md['properties'] == [{'name': 'verity:image', 'value': image},
                                     {'name': 'verity:archive_sha256', 'value': digest}],
            "Inventory differs from requested build")
    return json.dumps(dict(revision=revision, image=image, archive_sha256=digest,
                           bom_sha256=hashlib.sha256(bom).hexdigest(),
                           signer=signer), sort_keys=True).encode()


def verify_signature(store, name, msg, sig):
    allowed = store / (name + '.allowed')
    private(allowed)
    require(not (store / (name + '.revoked')).exists(), "Signer revoked")
    output('ssh-keygen', '-Y', 'verify', '-f', allowed, '-I', name, '-n', NS, '-s', sig, data=msg)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('enroll', 'revoke', 'sign', 'verify'):
        p = commands.add_parser(action)
        if action != 'verify':
            p.add_argument('name')
        if action == 'enroll':
            p.add_argument('public', type=Path)
        if action == 'sign':
            p.add_argument('key', type=Path)
            p.add_argument('inventory', type=Path)
        if action in ('sign', 'verify'):
            p.add_argument('revision')
            p.add_argument('image')
    opts = parser.parse_args()
    store = Path(os.environ.get('VERITY_TRUST_STORE', Path.home() / '.local/share/verity-signers'))
    sites = Path.home()/'.local/share/verity-sites'
    require(not store.resolve().is_relative_to(sites.resolve()), "Separate trust from site data")
    if opts.action == 'enroll':
        store.mkdir(parents=True, exist_ok=True, mode=0o700)
    private(store)
    if opts.action in ('sign', 'verify'):
        require(re.fullmatch('[0-9a-f]{40}', opts.revision) and
                re.fullmatch('sha256:[0-9a-f]{64}', opts.image), "Full revision and image ID required")
        folder = store / (opts.revision + '-' + opts.image[7:])
    name = (folder / 'signer').read_text() if opts.action == 'verify' else opts.name
    require(re.fullmatch('[a-z][a-z0-9-]{0,62}', name), "Invalid principal")
    if opts.action == 'enroll':
        enroll(store, name, opts.public)
    elif opts.action == 'revoke':
        private(store / (name + '.allowed'))
        (store / (name + '.revoked')).touch()
    else:
        signing = opts.action == 'sign'
        bom = (opts.inventory if signing else folder / 'bom.json').read_bytes()
        message = claim(opts.revision, opts.image, bom, name)
        if signing:
            private(opts.key)
            require(not opts.key.is_relative_to(store) and not opts.key.is_relative_to(sites.resolve()),
                    "Separate signing key from site data and trust store")
            folder.mkdir(exist_ok=True)
            private(folder)
            signature = output('ssh-keygen', '-Y', 'sign', '-f', opts.key, '-n', NS, data=message)
            with tempfile.NamedTemporaryFile(dir=store) as candidate:
                candidate.write(signature)
                candidate.flush()
                verify_signature(store, name, message, candidate.name)
            write(folder / 'bom.json', bom)
            write(folder / 'signature', signature)
            write(folder / 'signer', name.encode())
        verify_signature(store, name, message, folder / 'signature')
        print(message.decode())
    print(opts.action, name, 'OK')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"Operator trust rejected: {exc}")

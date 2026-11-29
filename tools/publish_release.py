"""Publish one module version once; existing releases and assets stay untouched."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class GitHub:
    def __init__(self, repository):
        self.repository = repository

    def api(self, endpoint, *, payload=None, allow_missing=False):
        args = ['gh', 'api', '--include', endpoint]
        if payload is not None:
            args += ['--method', 'POST', '--input', '-']
        result = subprocess.run(args, input=json.dumps(payload) if payload is not None else None,
                                capture_output=True, text=True, encoding='utf-8')
        response = result.stdout.replace('\r\n', '\n')
        match = re.match(r'HTTP/\S+ (\d{3})\b', response)
        status = int(match[1]) if match else None
        if status == 404 and allow_missing:
            return None
        if result.returncode or status is None or not 200 <= status < 300:
            raise RuntimeError(f'GitHub API failed for {endpoint}: HTTP {status}\n{result.stderr.strip()}')
        _, separator, body = response.partition('\n\n')
        if not separator:
            raise RuntimeError('GitHub API response has no header/body separator')
        return json.loads(body)

    def create_release(self, tag, notes, assets):
        subprocess.run(['gh', 'release', 'create', tag, '--repo', self.repository,
                        '--verify-tag', '--prerelease', '--title', f'WearOS WebView {tag} (experimental)',
                        '--notes-file', str(notes), *[str(x) for x in assets]], check=True)


def version_tag(lock):
    version = lock['module_version']
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)?', version):
        raise ValueError('module_version must be a numeric three-part version with an optional prerelease suffix')
    return 'v' + version


def publish(lock, repository, commit, artifacts, notes, github):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Expected owner/repository')
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected a full commit SHA')
    tag = version_tag(lock)
    endpoint = f'repos/{repository}'
    existing = github.api(f'{endpoint}/releases/tags/{tag}', allow_missing=True)
    if existing is not None:
        print(f'Release {tag} already exists; skipped publishing. Existing tag and assets were not changed.')
        return 'skipped'

    version = lock['module_version']
    module = artifacts / f'WearOS-Webview-{version}-arm32.zip'
    if not module.is_file() or not notes.is_file():
        raise ValueError('Module ZIP or release notes missing')
    with zipfile.ZipFile(module) as archive:
        properties = dict(line.split('=', 1) for line in archive.read('module.prop').decode('utf-8').splitlines() if '=' in line)
    if properties.get('id') != 'gw7_webview_restore' or properties.get('version') != version:
        raise ValueError('Packaged module ID/version differs from build-lock.json')
    assets = sorted(x for x in artifacts.iterdir() if x.is_file())
    if not (artifacts / 'SHA256SUMS').is_file():
        raise ValueError('Release checksums missing')

    ref = github.api(f'{endpoint}/git/ref/tags/{tag}', allow_missing=True)
    if ref is None:
        github.api(f'{endpoint}/git/refs', payload={'ref': f'refs/tags/{tag}', 'sha': commit})
        print(f'Created tag {tag} at {commit}.')
    else:
        target = ref['object']
        # Accept an existing lightweight or annotated tag only at this build's commit.
        for _ in range(8):
            if target['type'] != 'tag':
                break
            target = github.api(f'{endpoint}/git/tags/{target["sha"]}')['object']
        if target['type'] != 'commit' or target['sha'] != commit:
            raise ValueError(f'Existing tag {tag} points to another commit. Bump module_version; existing tags are never moved.')

    # Global workflow concurrency serializes publishers. Recheck immediately
    # before creation in case a release was published outside this workflow.
    if github.api(f'{endpoint}/releases/tags/{tag}', allow_missing=True) is not None:
        print(f'Release {tag} now exists; skipped publishing.')
        return 'skipped'
    github.create_release(tag, notes, assets)
    print(f'Published {tag} with {module.name} and build reports.')
    return 'published'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repository', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--notes', type=Path, required=True)
    args = parser.parse_args()
    lock = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
    publish(lock, args.repository, args.commit, args.artifacts, args.notes, GitHub(args.repository))

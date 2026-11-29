import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from publish_release import GitHub, publish, version_tag

COMMIT = 'a' * 40
REPO = 'owner/repository'
VERSION = '0.3.1'
TAG = 'v' + VERSION
RELEASE = f'repos/{REPO}/releases/tags/{TAG}'
REF = f'repos/{REPO}/git/ref/tags/{TAG}'


class FakeGitHub:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def api(self, endpoint, *, payload=None, allow_missing=False):
        self.calls.append((endpoint, payload))
        if payload is not None:
            return {}
        return self.responses.get(endpoint)

    def create_release(self, tag, notes, assets):
        self.calls.append(('create-release', tag, [x.name for x in assets]))


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.artifacts = self.root / 'artifacts'
        self.artifacts.mkdir()
        self.module = self.artifacts / f'WearOS-Webview-{VERSION}.zip'
        self.write_module(VERSION)
        (self.artifacts / 'SHA256SUMS').write_text('test fixture\n')
        self.notes = self.root / 'notes.md'
        self.notes.write_text('test release')

    def write_module(self, version):
        with zipfile.ZipFile(self.module, 'w') as archive:
            archive.writestr('module.prop', f'id=wearos_webview\nversion={version}\n')

    def run_publish(self, github):
        return publish({'module_version': VERSION}, REPO, COMMIT, self.artifacts, self.notes, github)

    def test_existing_version_skips_all_mutations_even_without_local_artifacts(self):
        github = FakeGitHub({RELEASE: {'draft': False, 'tag_name': TAG}})
        self.module.unlink()
        self.assertEqual(self.run_publish(github), 'skipped')
        self.assertEqual(github.calls, [(RELEASE, None)])

    def test_missing_release_creates_version_tag_then_release_with_module(self):
        github = FakeGitHub({})
        self.assertEqual(self.run_publish(github), 'published')
        self.assertEqual(github.calls[2], (f'repos/{REPO}/git/refs', {'ref': 'refs/tags/' + TAG, 'sha': COMMIT}))
        self.assertEqual(github.calls[-1], ('create-release', TAG, ['SHA256SUMS', self.module.name]))

    def test_retry_reuses_matching_tag(self):
        github = FakeGitHub({REF: {'object': {'type': 'commit', 'sha': COMMIT}}})
        self.assertEqual(self.run_publish(github), 'published')
        self.assertFalse(any(payload is not None for _, payload, *rest in github.calls[:-1]))

    def test_tag_at_another_commit_is_never_moved_or_released(self):
        github = FakeGitHub({REF: {'object': {'type': 'commit', 'sha': 'b' * 40}}})
        with self.assertRaisesRegex(ValueError, 'another commit'):
            self.run_publish(github)
        self.assertEqual(github.calls, [(RELEASE, None), (REF, None)])

    def test_mismatched_packaged_version_cannot_create_tag(self):
        self.write_module('0.1.0')
        github = FakeGitHub({})
        with self.assertRaisesRegex(ValueError, 'ID/version differs'):
            self.run_publish(github)
        self.assertEqual(github.calls, [(RELEASE, None)])

    def test_mismatched_module_id_cannot_be_published(self):
        with zipfile.ZipFile(self.module, 'w') as archive:
            archive.writestr('module.prop', f'id=other_module\nversion={VERSION}\n')
        github = FakeGitHub({})
        with self.assertRaisesRegex(ValueError, 'ID/version differs'):
            self.run_publish(github)
        self.assertEqual(github.calls, [(RELEASE, None)])

    def test_annotated_tag_is_resolved_to_its_commit(self):
        tag_sha = 'c' * 40
        github = FakeGitHub({REF: {'object': {'type': 'tag', 'sha': tag_sha}},
                             f'repos/{REPO}/git/tags/{tag_sha}': {'object': {'type': 'commit', 'sha': COMMIT}}})
        self.assertEqual(self.run_publish(github), 'published')

    def test_invalid_version_cannot_be_used_as_tag(self):
        with self.assertRaises(ValueError):
            version_tag({'module_version': 'release/latest'})


class ApiTests(unittest.TestCase):
    @patch('publish_release.subprocess.run')
    def test_release_title_matches_project_without_prerelease_flag(self, run):
        GitHub(REPO).create_release(TAG, Path('notes.md'), [Path('module.zip')])
        args = run.call_args.args[0]
        self.assertEqual(args[args.index('--title') + 1], f'WearOS-Webview {TAG}')
        self.assertNotIn('--prerelease', args)

    @patch('publish_release.subprocess.run')
    def test_only_404_is_treated_as_absent(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, 'HTTP/2.0 404 Not Found\n\n{}', 'not found')
        self.assertIsNone(GitHub(REPO).api(RELEASE, allow_missing=True))

    @patch('publish_release.subprocess.run')
    def test_authorization_network_and_server_failures_stop_publication(self, run):
        for status in [403, 429, 500, None]:
            with self.subTest(status=status):
                stdout = f'HTTP/2.0 {status} Error\n\n{{}}' if status else ''
                run.return_value = subprocess.CompletedProcess([], 1, stdout, 'request failed')
                with self.assertRaises(RuntimeError):
                    GitHub(REPO).api(RELEASE, allow_missing=True)

    @patch('publish_release.subprocess.run')
    def test_successful_response_parses_json_after_headers(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'HTTP/2.0 200 OK\nContent-Type: application/json\r\n\r\n{"tag_name":"v1"}', '')
        self.assertEqual(GitHub(REPO).api(RELEASE), {'tag_name': 'v1'})


if __name__ == '__main__':
    unittest.main()

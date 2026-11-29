import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MinimalBuildConfigTests(unittest.TestCase):
    def test_all_minimal_repositories_are_locked_to_android_16_tag(self):
        lock = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
        self.assertTrue(lock['minimal_build'])
        self.assertEqual(lock['aosp_ref'], 'android-16.0.0_r1')
        self.assertEqual(lock['minimal_ndk'], '28.2.13676358')
        self.assertEqual(len(lock['minimal_source_repos']), 8)

    def test_workflow_uses_github_hosted_runner_and_no_full_platform_tools(self):
        workflow = (ROOT / '.github' / 'workflows' / 'build-release.yml').read_text(encoding='utf-8')
        build = (ROOT / 'ci' / 'build-platform.sh').read_text(encoding='utf-8')
        native = (ROOT / 'tools' / 'build_native.py').read_text(encoding='utf-8')
        self.assertIn('runs-on: ubuntu-24.04', workflow)
        self.assertNotIn('runs-on: aosp', workflow)
        self.assertNotIn('repo init', build)
        self.assertNotIn('lunch ', build)
        self.assertNotIn('m -j', build)
        self.assertIn('armv7a-linux-androideabi', native)
        self.assertIn('aarch64-linux-android', native)
        self.assertIn('libwebviewchromium_loader.so', native)
        self.assertIn('libwebviewchromium_plat_support.so', native)

    def test_sparse_source_script_has_no_full_repo_sync(self):
        script = (ROOT / 'tools' / 'fetch_minimal_sources.py').read_text(encoding='utf-8')
        self.assertIn('sparse-checkout', script)
        self.assertNotIn('repo sync', script)


if __name__ == '__main__':
    unittest.main()

"""Record the exact source tree and outputs used by the release build."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--aosp', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    base = args.aosp / 'frameworks' / 'base'
    revision = subprocess.check_output(['git', '-C', str(base), 'rev-parse', 'HEAD'], text=True).strip()
    lock = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
    out = args.output.parent
    names = ['libwebviewchromium_loader.so', 'libwebviewchromium_plat_support.so', 'resolved-manifest.xml', 'elf-audit.json']
    facts = {'build_lock': lock, 'frameworks_base_commit': revision,
             'files': {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in names},
             'runtime_compatibility': 'UNTESTED on Samsung. ELF export checks cannot prove private struct layouts.'}
    args.output.write_text(json.dumps(facts, indent=2, sort_keys=True), encoding='utf-8')

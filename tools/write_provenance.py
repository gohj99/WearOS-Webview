"""Record the exact source tree and outputs used by the release build."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--aosp', type=Path)
    parser.add_argument('--minimal-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if bool(args.aosp) == bool(args.minimal_root):
        raise SystemExit('Provide exactly one of --aosp or --minimal-root')
    lock = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
    out = args.output.parent
    names = ['libwebviewchromium_loader.so', 'libwebviewchromium_plat_support.so', 'elf-audit.json']
    facts = {'build_lock': lock,
             'files': {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in names},
             'runtime_compatibility': 'UNTESTED on Samsung. ELF export checks cannot prove private struct layouts.'}
    if args.minimal_root:
        manifest = args.minimal_root / 'minimal-source-manifest.json'
        facts['minimal_source_manifest'] = json.loads(manifest.read_text(encoding='utf-8'))
        facts['files']['minimal-source-manifest.json'] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    else:
        base = args.aosp / 'frameworks' / 'base'
        facts['frameworks_base_commit'] = subprocess.check_output(['git', '-C', str(base), 'rev-parse', 'HEAD'], text=True).strip()
        facts['files']['resolved-manifest.xml'] = hashlib.sha256((out / 'resolved-manifest.xml').read_bytes()).hexdigest()
    args.output.write_text(json.dumps(facts, indent=2, sort_keys=True), encoding='utf-8')

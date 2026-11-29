"""Download the inspected AOSP ARM32 development prebuilt; never install it."""
import base64
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
URL = LOCK['apk_url']
GIT_BLOB = LOCK['apk_git_blob_sha1']
OUT = ROOT / 'downloads' / ('aosp-webview-' + LOCK['apk_version'] + '-arm-TEST-ONLY.apk')

if __name__ == '__main__':
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        data = OUT.read_bytes()
    else:
        print('Downloading AOSP ARM32 test prebuilt', flush=True)
        req = urllib.request.Request(URL, headers={'User-Agent': 'gw7-webview-research/0.1'})
        with urllib.request.urlopen(req, timeout=180) as response:
            raw = response.read(250 * 1024 * 1024)
        data = base64.b64decode(raw, validate=True)
    blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    if blob != GIT_BLOB:
        raise SystemExit('AOSP Git blob mismatch; file was not accepted')
    if hashlib.sha256(data).hexdigest() != LOCK['apk_sha256']:
        raise SystemExit('Pinned APK SHA-256 mismatch; file was not accepted')
    OUT.write_bytes(data)
    facts = {'url': URL, 'file': OUT.name, 'bytes': len(data),
             'sha256': hashlib.sha256(data).hexdigest(), 'git_blob_sha1': blob,
             'status': 'development test prebuilt; device compatibility NOT established'}
    OUT.with_suffix('.source.json').write_text(json.dumps(facts, indent=2), encoding='utf-8')
    print(json.dumps(facts, indent=2))

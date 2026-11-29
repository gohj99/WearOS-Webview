"""Download/hash locked ARM and ARM64 standalone AOSP development APKs."""
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT/'config/build-lock.json').read_text(encoding='utf-8'))

def candidate_path(variant):
    return ROOT/'downloads'/f'aosp-webview-{LOCK["apk_version"]}-{variant}-TEST-ONLY.apk'

def download(variant, pin):
    out = candidate_path(variant)
    out.parent.mkdir(exist_ok=True)
    url = f'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/{LOCK["apk_version"]}/{variant}/webview.apk?format=TEXT'
    if out.is_file(): data=out.read_bytes()
    else:
        print('Downloading pinned '+variant+' test APK',flush=True)
        with urllib.request.urlopen(url,timeout=240) as r:
            data=base64.b64decode(r.read(400*1024*1024),validate=True)
    blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    sha=hashlib.sha256(data).hexdigest()
    if blob!=pin['git_blob_sha1'] or sha!=pin['sha256']:
        raise ValueError('Pinned APK hash mismatch: '+variant)
    out.write_bytes(data)
    with zipfile.ZipFile(out) as z:
        abis=sorted({n.split('/')[1] for n in z.namelist() if n.startswith('lib/') and n.endswith('.so')})
    if abis!=sorted(pin['abis']): raise ValueError('APK ABI inventory mismatch')
    facts={'url':url,'sha256':sha,'git_blob_sha1':blob,'abis':abis,'status':LOCK['apk_status']}
    out.with_suffix('.source.json').write_text(json.dumps(facts,indent=2),encoding='utf-8')
    print(json.dumps(facts,indent=2))

if __name__=='__main__':
    for variant,pin in LOCK['apk_variants'].items(): download(variant,pin)

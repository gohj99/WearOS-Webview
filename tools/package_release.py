"""Package both ABI candidates; installation preflight selects per-device files."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from build_modules import package
from download_candidate import candidate_path

ROOT=Path(__file__).resolve().parents[1]
RELEASES_URL='https://github.com/gohj99/WearOS-Webview/releases'
UPDATE_JSON_URL=RELEASES_URL+'/latest/download/update.json'

def release_entries(native):
    lock=json.loads((ROOT/'config/build-lock.json').read_text(encoding='utf-8'))
    audit=json.loads((native/'elf-audit.json').read_text(encoding='utf-8'))
    provenance=json.loads((native/'provenance.json').read_text(encoding='utf-8'))
    if not audit['passed'] or provenance['build_lock']!=lock: raise ValueError('Build configuration/audit mismatch')
    required={f'{abi}/{name}' for abi in ['armeabi-v7a','arm64-v8a'] for name in
              ['libwebviewchromium_loader.so','libwebviewchromium_plat_support.so','link-probe']}
    required.update(['minimal-source-manifest.json','elf-audit.json'])
    if set(provenance['files'])!=required: raise ValueError('Incomplete build provenance')
    entries={}
    for name,expected in provenance['files'].items():
        if name not in required or hashlib.sha256((native/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('Provenance checksum mismatch: '+name)
        if '/' in name:
            data=(native/name).read_bytes()
            abi,filename=name.split('/')
            bits,machine=(1,40) if abi=='armeabi-v7a' else (2,183)
            if data[:6]!=b'\x7fELF'+bytes([bits,1]) or int.from_bytes(data[18:20],'little')!=machine:
                raise ValueError('Incorrect native ABI: '+name)
            if filename.endswith('.so') and hashlib.sha256(data).hexdigest()!=audit['abis'][abi][filename]['sha256']:
                raise ValueError('ELF report hash mismatch')
            entries['payload/'+name]=data
    for variant,pin in lock['apk_variants'].items():
        data=candidate_path(variant).read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin['sha256']: raise ValueError('APK checksum mismatch')
        entries[f'payload/webview-{variant}.apk']=data
    entries['preflight.jar']=(native/'preflight.jar').read_bytes()
    with zipfile.ZipFile(native/'preflight.jar') as z:
        if 'classes.dex' not in z.namelist(): raise ValueError('Missing preflight DEX')
    for name,path in {'customize.sh':'release/customize.sh','merge-public-libraries.sh':'release/merge-public-libraries.sh',
                      'control.sh':'release/control.sh', 'post-fs-data.sh':'release/post-fs-data.sh',
                      'service.sh':'release/service.sh', 'install-provider.sh':'release/install-provider.sh',
                      'verify.sh':'scripts/verify-after-boot.sh',
                      'system/etc/permissions/android.software.webview.xml':'module/system/etc/permissions/android.software.webview.xml',
                      'RELEASE_NOTES.md':'docs/RELEASE_NOTES.md'}.items(): entries[name]=(ROOT/path).read_bytes()
    entries['module.prop']=(f'id=wearos_webview\nname=WearOS-Webview\n'
        f'version={lock["module_version"]}\nversionCode={lock["module_version_code"]}\n'
        'author=gohj99\ndescription=Add WebView to Wear OS.\nwebviewProtocol=1\n'
        f'updateJson={UPDATE_JSON_URL}\n').encode()
    for name in ['elf-audit.json','provenance.json','minimal-source-manifest.json']: entries[name]=(native/name).read_bytes()
    for f in (native/'licenses').glob('*'):
        if f.is_file(): entries['licenses/'+f.name]=f.read_bytes()
    if len([x for x in entries if x.startswith('licenses/')])<2: raise ValueError('Missing upstream licenses')
    entries['licenses/project-LICENSE']=(ROOT/'LICENSE').read_bytes()
    for name in list(entries):
        if name.endswith(('.sh','.prop','.xml','.txt')): entries[name]=entries[name].replace(b'\r\n',b'\n')
    checks=sorted(n for n in entries if n not in ['payload.sha256'])
    entries['payload.sha256']=''.join(hashlib.sha256(entries[n]).hexdigest()+'  '+n+'\n' for n in checks).encode()
    return lock,entries

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--native-dir',type=Path,required=True);a=p.parse_args()
    lock,entries=release_entries(a.native_dir)
    out=ROOT/'dist/release';out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()): raise SystemExit('dist/release must be empty')
    empty=a.native_dir/'package-empty';empty.mkdir(exist_ok=True)
    if any(empty.iterdir()): raise SystemExit('Packaging source must be empty')
    package(empty,out/f'WearOS-Webview-{lock["module_version"]}.zip',entries)
    # Resolve the update feed only through a published Release. A source push
    # or failed build must not advertise a ZIP that is not available yet.
    release_url=f'{RELEASES_URL}/download/v{lock["module_version"]}'
    update={
        'version': lock['module_version'],
        'versionCode': lock['module_version_code'],
        'zipUrl': f'{release_url}/WearOS-Webview-{lock["module_version"]}.zip',
        'changelog': f'{release_url}/changelog.md',
    }
    (out/'update.json').write_text(json.dumps(update,indent=2)+'\n',encoding='utf-8')
    (out/'changelog.md').write_text((ROOT/'docs/RELEASE_NOTES.md').read_text(encoding='utf-8'),encoding='utf-8')
    for name in ['provenance.json','elf-audit.json','minimal-source-manifest.json']: shutil.copy2(a.native_dir/name,out/name)
    (out/'SHA256SUMS').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n'
                                       for f in sorted(out.iterdir()) if f.is_file()),encoding='utf-8')

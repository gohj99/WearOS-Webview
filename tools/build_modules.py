"""Build inert staging payload and harmless mount probe. Never activate a device."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
APK = ROOT / 'downloads' / 'aosp-webview-134.0.6998.39-arm-TEST-ONLY.apk'
EXPECTED_APK = 'e5ced414d865541f03d7944f00cf5c4fa8acb1992009f48f595f50200bda2e1f'

def package(source, target, extras=None):
    entries = {x.relative_to(source).as_posix(): x.read_bytes() for x in source.rglob('*') if x.is_file()}
    entries.update(extras or {})
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, content in sorted(entries.items()):
            if name.endswith(('.sh', '.prop', '.xml', '.txt')):
                content = content.replace(b'\r\n', b'\n')
            info = zipfile.ZipInfo(name, (2026, 11, 29, 0, 0, 0))
            info.create_system = 3
            executable = name.endswith('.sh') or Path(name).name.startswith('link-probe')
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert 'module.prop' in archive.namelist()
        assert not any(x.startswith('/') or '..' in x.split('/') for x in archive.namelist())
    print(target.name, target.stat().st_size, hashlib.sha256(target.read_bytes()).hexdigest())

if __name__ == '__main__':
    DIST.mkdir(exist_ok=True)
    data = APK.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED_APK
    package(ROOT / 'probe', DIST / 'gw7-webview-probe-0.1.0.zip')
    assert (ROOT / 'module' / 'skip_mount').is_file()
    package(ROOT / 'module', DIST / 'gw7-webview-restore-0.1.0-STAGED.zip', {
        'system/app/GW7WebView/GW7WebView.apk': data,
        'candidate-source.json': APK.with_suffix('.source.json').read_bytes(),
    })
    manifest = {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in DIST.iterdir() if p.suffix in ('.zip', '.apk')}
    (DIST / 'SHA256SUMS.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')

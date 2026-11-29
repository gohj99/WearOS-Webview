"""Fetch primary research sources; preserve exact responses for review."""
import base64
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research' / 'upstream'
SOURCES = {
    'integration.md': 'https://chromium.googlesource.com/chromium/src/+/main/android_webview/docs/aosp-system-integration.md?format=TEXT',
    'build-instructions.md': 'https://chromium.googlesource.com/chromium/src/+/main/android_webview/docs/build-instructions.md?format=TEXT',
    'aosp-tree.json': 'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/?format=JSON',
    'aosp-Android.bp': 'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/Android.bp?format=TEXT',
    'SystemServer.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/java/com/android/server/SystemServer.java?format=TEXT',
    'WebViewFactory.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/core/java/android/webkit/WebViewFactory.java?format=TEXT',
    'WebViewLibraryLoader.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/core/java/android/webkit/WebViewLibraryLoader.java?format=TEXT',
    'WebViewUpdateService.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/WebViewUpdateService.java?format=TEXT',
    'WebViewUpdateServiceImpl.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/WebViewUpdateServiceImpl.java?format=TEXT',
    'webview-Android.bp': 'https://android.googlesource.com/platform/frameworks/webview/+/refs/heads/android16-release/Android.bp?format=TEXT',
    'ksu-module.md': 'https://raw.githubusercontent.com/tiann/KernelSU/main/website/docs/guide/module.md',
    'ksu-metamodule.md': 'https://raw.githubusercontent.com/tiann/KernelSU/main/website/docs/guide/metamodule.md',
    'ksu-rescue.md': 'https://raw.githubusercontent.com/tiann/KernelSU/main/website/docs/guide/rescue-from-bootloop.md',
    'github-search.json': 'https://api.github.com/search/repositories?q=webview+magisk&sort=updated&per_page=12',
    'github-watch-search.json': 'https://api.github.com/search/repositories?q=webview+wear+os&sort=updated&per_page=10',
    'thorium-releases.json': 'https://api.github.com/repos/Alex313031/Thorium-Android/releases?per_page=3',
    'bromite-repo.json': 'https://api.github.com/repos/bromite/bromite',
    'openwebview-repo.json': 'https://api.github.com/repos/Magisk-Modules-Alt-Repo/open_webview',
    'mulch-releases.json': 'https://api.github.com/repos/Divested-Mobile/Mulch/releases?per_page=2',
    'cromite-module.md': 'https://raw.githubusercontent.com/hddq/magisk-cromite-webview/main/README.md',
    'cromite-module-install.sh': 'https://raw.githubusercontent.com/hddq/magisk-cromite-webview/main/customize.sh',
    'vanadium-module.md': 'https://raw.githubusercontent.com/hddq/magisk-vanadium-webview/main/README.md',
    'cromite-releases.html': 'https://github.com/uazo/cromite/releases',
    'cromite-latest.json': 'https://api.github.com/repos/uazo/cromite/releases/latest?gw7=1',
    'aosp-README.md': 'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/README.md?format=TEXT',
    'aosp-version-tree.json': 'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/134.0.6998.39/?format=JSON',
    'webkit-tree.json': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/?format=JSON',
    'native-tree.json': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/?format=JSON',
    'SystemConfig.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/SystemConfig.java?format=TEXT',
    'WebViewUpdateServiceImpl2.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/WebViewUpdateServiceImpl2.java?format=TEXT',
    'SystemImpl.java': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/SystemImpl.java?format=TEXT',
    'loader-Android.bp': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/loader/Android.bp?format=TEXT',
    'plat-Android.bp': 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/plat_support/Android.bp?format=TEXT',
    'aosp-arm-tree.json': 'https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/134.0.6998.39/arm/?format=JSON',
    'cromite-assets.html': 'https://github.com/uazo/cromite/releases/expanded_assets/v153.0.8010.37-11507ac1061b5ea227806f5e84db5a57df6ccf6a',
    'AwBrowserProcess.java': 'https://chromium.googlesource.com/chromium/src/+/134.0.6998.39/android_webview/java/src/org/chromium/android_webview/AwBrowserProcess.java?format=TEXT',
    'WebViewChromiumFactoryProvider.java': 'https://chromium.googlesource.com/chromium/src/+/134.0.6998.39/android_webview/glue/java/src/com/android/webview/chromium/WebViewChromiumFactoryProvider.java?format=TEXT',
}
for filename in ['draw_functor.cpp', 'draw_gl_functor.cpp', 'functor_utils.cpp', 'jni_entry_point.cpp', 'graphics_utils.cpp', 'graphic_buffer_impl.cpp']:
    SOURCES[filename] = 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/plat_support/' + filename + '?format=TEXT'
SOURCES['loader.cpp'] = 'https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/loader/loader.cpp?format=TEXT'
SOURCES['aosp_arm.mk'] = 'https://android.googlesource.com/platform/build/+/refs/heads/android16-release/target/product/aosp_arm.mk?format=TEXT'
SOURCES['aosp-AndroidProducts.mk'] = 'https://android.googlesource.com/platform/build/+/refs/heads/android16-release/target/product/AndroidProducts.mk?format=TEXT'
SOURCES['aosp-arm-board.mk'] = 'https://android.googlesource.com/platform/build/+/refs/heads/android16-release/target/board/generic/BoardConfig.mk?format=TEXT'

def fetch(item):
    name, url = item
    try:
        if (OUT / name).exists():
            data = (OUT / name).read_bytes()
            return {'file': name, 'url': url, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
        req = urllib.request.Request(url, headers={'User-Agent': 'gw7-webview-research/0.1'})
        with urllib.request.urlopen(req, timeout=45) as response:
            raw = response.read()
        data = base64.b64decode(raw) if 'format=TEXT' in url else raw
        (OUT / name).write_bytes(data)
        return {'file': name, 'url': url, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    except Exception as exc:
        return {'file': name, 'url': url, 'error': str(exc)}

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(fetch, SOURCES.items()))
    (OUT.parent / 'sources.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    for result in results:
        print(result['file'], result.get('bytes', result.get('error')))

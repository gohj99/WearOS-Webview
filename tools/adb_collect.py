"""Execute one reviewed diagnostic script on the sole connected ADB device."""
import argparse
from pathlib import Path
import shlex
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parents[1]
ADB = r'D:\Android\Sdk\platform-tools\adb.exe'

def device():
    result = subprocess.run([ADB, 'devices'], capture_output=True, text=True, check=True)
    rows = [x.split()[0] for x in result.stdout.splitlines()[1:] if x.strip().endswith('\tdevice')]
    if len(rows) != 1:
        raise SystemExit('Need exactly one online device:\n' + result.stdout)
    return rows[0]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('script', choices=['collect-next', 'inspect-ksu', 'inspect-ksu-layout', 'inspect-metamodule', 'inspect-runtime', 'inspect-linker-webview', 'check-platform-prereqs', 'verify-after-boot', 'test-logs'])
    args = parser.parse_args()
    script = ROOT / 'scripts' / (args.script + '.sh')
    command = script.read_text(encoding='utf-8')
    result = subprocess.run([ADB, '-s', device(), 'shell', 'su -c ' + shlex.quote(command)],
                            capture_output=True, timeout=45)
    out = ROOT / 'research' / 'device'
    out.mkdir(parents=True, exist_ok=True)
    (out / (args.script + '.stdout.txt')).write_bytes(result.stdout)
    (out / (args.script + '.stderr.txt')).write_bytes(result.stderr)
    print(result.stdout.decode('utf-8', errors='replace'))
    print(result.stderr.decode('utf-8', errors='replace'))
    raise SystemExit(result.returncode)

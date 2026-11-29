"""The bounded launcher must terminate a hung checker and propagate failures."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(os.name!='nt' and shutil.which('g++'),'Linux host compiler required')
class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.bin=Path(cls.tmp.name)/'probe'
        subprocess.run(['g++',str(ROOT/'native/link_probe.cpp'),'-ldl','-o',str(cls.bin)],check=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_child_exit_code_is_preserved(self):
        result=subprocess.run([str(self.bin),'--run','5','/bin/sh','-c','exit 17'],timeout=8)
        self.assertEqual(result.returncode,17)
    def test_timeout_terminates_hung_child(self):
        result=subprocess.run([str(self.bin),'--run','1','/bin/sleep','10'],capture_output=True,text=True,timeout=4)
        self.assertEqual(result.returncode,124);self.assertIn('timed out',result.stderr)
    def test_missing_library_is_rejected(self):
        result=subprocess.run([str(self.bin),'/missing-bridge.so','/missing-other.so'],capture_output=True,text=True,timeout=4)
        self.assertNotEqual(result.returncode,0);self.assertIn('FAIL dlopen',result.stderr)

if __name__=='__main__':unittest.main()

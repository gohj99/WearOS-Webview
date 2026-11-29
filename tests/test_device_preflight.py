"""Execute DEX checks on fixtures with definitions vs string-only false positives."""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
JDK=Path(os.environ.get('JAVA_HOME','C:/Program Files/Android/Android Studio/jbr'))/'bin'
JAVAC=str(JDK/('javac.exe' if os.name=='nt' else 'javac')) if JDK.is_dir() else shutil.which('javac')
JAVA=str(JDK/('java.exe' if os.name=='nt' else 'java')) if JDK.is_dir() else shutil.which('java')

def leb(value):
    b=bytearray()
    while True:
        n=value&127;value>>=7;b.append(n|(128 if value else 0))
        if not value:return b

def dex_fixture(string_only=False, corrupt_signature=False, no_startup=False, no_binder=False):
    factory='Landroid/webkit/WebViewFactory;';loader='Landroid/webkit/WebViewLibraryLoader;'
    server='Lcom/android/server/SystemServer;';service='Lcom/android/server/webkit/WebViewUpdateService;'
    impl='Lcom/android/server/webkit/WebViewUpdateServiceImpl2;'
    manager='Lcom/android/server/SystemServiceManager;';pm='Landroid/content/pm/PackageManager;'
    types=[factory,loader,server,service,impl,manager,pm,'V','J','Z','I','Ljava/lang/String;','Ljava/lang/ClassLoader;']
    # each entry: owner/name/return/args/native/code kind
    defs=[(factory,'getProvider','V',[],False,''),(factory,'prepareWebViewInZygote','V',[],False,''),
          (loader,'reserveAddressSpaceInZygote','V',[],False,''),
          (loader,'nativeReserveAddressSpace','I' if corrupt_signature else 'Z',['J'],True,''),
          (loader,'nativeCreateRelroFile','Z',['Ljava/lang/String;','Ljava/lang/String;','Ljava/lang/ClassLoader;'],True,''),
          (loader,'nativeLoadWithRelroFile','I',['Ljava/lang/String;','Ljava/lang/String;','Ljava/lang/ClassLoader;'],True,''),
          (server,'startOtherServices','V',[],False,'startup'),(service,'onStart','V',[],False,'binder')]
    defs += [(impl,n,'V',[],False,'') for n in ['a','b','c']]
    refs=[(manager,'startService','V',[],False,''),(pm,'hasSystemFeature','V',[],False,''),
          (service,'publishBinderService','V',[],False,'')]
    all_methods=defs+refs
    strings=list(dict.fromkeys(types+[m[1] for m in all_methods]+['android.software.webview','webviewupdate']))
    # Header and fixed-width sections, then variable data. Parser deliberately
    # reads real class_defs/code items, not these test strings as evidence.
    b=bytearray(112)
    string_off=len(b);b.extend(bytes(4*len(strings)))
    type_off=len(b);b.extend(b''.join(struct.pack('<I',strings.index(t)) for t in types))
    proto_off=len(b);b.extend(bytes(12*len(all_methods)))
    method_off=len(b);b.extend(bytes(8*len(all_methods)))
    owners=list(dict.fromkeys(m[0] for m in defs)) if not string_only else []
    class_off=len(b);b.extend(bytes(32*len(owners)))
    for i,s in enumerate(strings):
        struct.pack_into('<I',b,string_off+4*i,len(b));b.extend(leb(len(s))+s.encode()+b'\0')
    for i,(owner,name,ret,args,native,kind) in enumerate(all_methods):
        args_off=0
        if args:
            while len(b)%4:b.append(0)
            args_off=len(b);b.extend(struct.pack('<I',len(args)))
            b.extend(b''.join(struct.pack('<H',types.index(a)) for a in args))
        struct.pack_into('<III',b,proto_off+12*i,0,types.index(ret),args_off)
        struct.pack_into('<HHI',b,method_off+8*i,types.index(owner),i,strings.index(name))
    codes={}
    for i,(owner,name,ret,args,native,kind) in enumerate(defs):
        if native:continue
        words=[0x000e]
        if kind=='startup' and not no_startup:
            words=[0x001a,strings.index('android.software.webview'),0x001c,types.index(service),
                   0x006e,len(defs),0,0x006e,len(defs)+1,0,0x000e]
        if kind=='binder' and not no_binder:
            words=[0x001a,strings.index('webviewupdate'),0x006e,len(defs)+2,0,0x000e]
        while len(b)%4:b.append(0)
        codes[i]=len(b);b.extend(struct.pack('<HHHHII',4,0,0,0,0,len(words)))
        b.extend(struct.pack('<'+'H'*len(words),*words))
    for j,owner in enumerate(owners):
        indexes=[i for i,m in enumerate(defs) if m[0]==owner]
        data=len(b);b.extend(leb(0)+leb(0)+leb(len(indexes))+leb(0));last=0
        for i in indexes:
            b.extend(leb(i-last)+leb(0x100 if defs[i][4] else 0)+leb(codes.get(i,0)));last=i
        struct.pack_into('<I',b,class_off+j*32,types.index(owner))
        struct.pack_into('<I',b,class_off+j*32+24,data)
    b[:8]=b'dex\n039\0'
    for off,value in [(32,len(b)),(36,112),(40,0x12345678),(56,len(strings)),(60,string_off),
                      (64,len(types)),(68,type_off),(72,len(all_methods)),(76,proto_off),
                      (88,len(all_methods)),(92,method_off),(96,len(owners)),(100,class_off)]:
        struct.pack_into('<I',b,off,value)
    return bytes(b)

@unittest.skipUnless(JAVA and JAVAC,'JDK unavailable')
class DexChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.classes=Path(cls.temp.name)
        subprocess.run([JAVAC,'--release','8','-d',str(cls.classes),str(ROOT/'preflight/WearPreflight.java')],check=True,capture_output=True)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def check(self,**kwargs):
        jar=self.classes/'fixture.jar'
        with zipfile.ZipFile(jar,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('classes.dex',dex_fixture(**kwargs))
        return subprocess.run([JAVA,'-cp',str(self.classes),'org.wearos.webview.WearPreflight','--dex',str(jar)],capture_output=True,text=True)
    def test_definitions_and_code_are_accepted(self):
        result=self.check();self.assertEqual(result.returncode,0,result.stderr)
    def test_class_reference_strings_are_not_definitions(self):
        result=self.check(string_only=True);self.assertNotEqual(result.returncode,0)
        self.assertIn('definition/code missing',result.stderr)
    def test_wrong_native_signature_rejected(self):
        result=self.check(corrupt_signature=True);self.assertNotEqual(result.returncode,0)
        self.assertIn('nativeReserveAddressSpace',result.stderr)
    def test_service_class_without_startup_rejected(self):
        result=self.check(no_startup=True);self.assertNotEqual(result.returncode,0)
        self.assertIn('startup code',result.stderr)
    def test_missing_binder_publication_rejected(self):
        result=self.check(no_binder=True);self.assertNotEqual(result.returncode,0)
        self.assertIn('Binder publication',result.stderr)
    def test_malformed_dex_rejected(self):
        jar=self.classes/'bad.jar'
        with zipfile.ZipFile(jar,'w') as z:z.writestr('classes.dex',b'dex\n039\0'+bytes(104))
        result=subprocess.run([JAVA,'-cp',str(self.classes),'org.wearos.webview.WearPreflight','--dex',str(jar)],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0);self.assertIn('Malformed DEX',result.stderr)
    def test_long_oem_classpath_stops_after_complete_framework(self):
        jar=self.classes/'priority.jar'
        bad=self.classes/'unrelated.jar'
        with zipfile.ZipFile(jar,'w') as z:z.writestr('classes.dex',dex_fixture())
        bad.write_bytes(b'Unrelated JAR must not be opened after evidence is complete')
        result=subprocess.run([JAVA,'-cp',str(self.classes),'org.wearos.webview.WearPreflight','--dex',str(jar),
                               *[str(bad)]*100],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('framework scan: 1 JARs',result.stdout)

if __name__=='__main__':unittest.main()

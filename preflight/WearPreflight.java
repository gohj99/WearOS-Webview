// SPDX-License-Identifier: GPL-3.0-only
package org.wearos.webview;

import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.*;
import java.util.zip.*;

/** Bounded read-only checks. Never initializes WebView or starts a service. */
public final class WearPreflight {
    static final String FACTORY = "Landroid/webkit/WebViewFactory;";
    static final String LOADER = "Landroid/webkit/WebViewLibraryLoader;";
    static final String SERVICE = "Lcom/android/server/webkit/WebViewUpdateService;";
    static final String SERVER = "Lcom/android/server/SystemServer;";
    static final int MAX_DEX = 64 * 1024 * 1024;
    static final Map<String, Set<String>> methods = new HashMap<>();
    static boolean startup, publishes;
    static String providerAction;

    static void require(boolean value, String message) throws IOException {
        if (!value) throw new IOException(message);
    }
    static void ok(String message) { System.out.println("PASS " + message); }

    static final class Dex {
        final byte[] b;
        final int strings, types, protos, mids;
        Dex(byte[] data) throws IOException {
            b = data;
            require(b.length >= 112 && b[0]=='d' && b[1]=='e' && b[2]=='x' && b[3]=='\n',
                    "Not a standard DEX; deodex this firmware before retrying");
            require(u32(32) == b.length && u32(40) == 0x12345678, "Malformed DEX header");
            strings=u32(60); types=u32(68); protos=u32(76); mids=u32(92);
        }
        int u16(int off) throws IOException {
            require(off >= 0 && off <= b.length-2, "DEX offset out of bounds");
            return (b[off]&255) | ((b[off+1]&255)<<8);
        }
        int u32(int off) throws IOException {
            return u16(off) | (u16(off+2)<<16);
        }
        int leb(int[] pos) throws IOException {
            int value=0;
            for(int i=0;i<5;i++) {
                require(pos[0]>=0 && pos[0]<b.length, "Truncated ULEB128");
                int v=b[pos[0]++]&255;
                value |= (v&127)<<(i*7);
                if((v&128)==0) return value;
            }
            throw new IOException("Invalid ULEB128");
        }
        String str(int idx) throws IOException {
            require(idx>=0 && idx<u32(56), "Invalid string index");
            int[] p={u32(strings+4*idx)}; leb(p);
            int start=p[0], end=start;
            while(end<b.length && b[end]!=0) end++;
            require(end<b.length, "Unterminated string");
            return new String(b,start,end-start,StandardCharsets.UTF_8);
        }
        String type(int idx) throws IOException {
            require(idx>=0 && idx<u32(64), "Invalid type index");
            return str(u32(types+4*idx));
        }
        String method(int idx) throws IOException {
            require(idx>=0 && idx<u32(88), "Invalid method index");
            return type(u16(mids+8*idx))+"->"+str(u32(mids+8*idx+4));
        }
        String signature(int idx) throws IOException {
            int proto=u16(mids+8*idx+2), off=protos+12*proto;
            require(proto<u32(72), "Invalid proto index");
            StringBuilder s=new StringBuilder("(");
            int args=u32(off+8);
            if(args!=0) {
                int n=u32(args); require(n>=0 && n<256,"Invalid parameter count");
                for(int i=0;i<n;i++) s.append(type(u16(args+4+2*i)));
            }
            return s.append(')').append(type(u32(off+4))).toString();
        }
        int width(int at, int end) throws IOException {
            int word=u16(at), op=word&255;
            if(op==0 && word!=0) {
                if(word==0x100) return 4+2*u16(at+2);
                if(word==0x200) return 2+4*u16(at+2);
                if(word==0x300) {
                    long count=Integer.toUnsignedLong(u32(at+4));
                    long size=4+(count*u16(at+2)+1)/2;
                    require(size<MAX_DEX,"Oversized array payload"); return (int)size;
                }
                throw new IOException("Unknown DEX payload");
            }
            if(op==0x18) return 5;
            if(op==0xfa || op==0xfb) return 4;
            if(op==0x03 || op==0x06 || op==0x09 || op==0x14 || op==0x17 ||
               op==0x1b || op==0x24 || op==0x25 || op==0x26 || op==0x2a ||
               op==0x2b || op==0x2c || (op>=0x6e&&op<=0x72) ||
               (op>=0x74&&op<=0x78) || op==0xfc || op==0xfd) return 3;
            if(op==0x02 || op==0x05 || op==0x08 || op==0x13 || op==0x15 ||
               op==0x16 || op==0x19 || op==0x1a || op==0x1c || op==0x1f ||
               op==0x20 || op==0x22 || op==0x23 || op==0x29 ||
               (op>=0x2d&&op<=0x3d) || (op>=0x44&&op<=0x6d) ||
               (op>=0x90&&op<=0xaf) || (op>=0xd0&&op<=0xe2) || op==0xfe || op==0xff) return 2;
            return 1;
        }
        void code(String cls, String name, int off) throws IOException {
            int n=u32(off+12); long finish=(long)off+16+2L*n;
            require(n>=0 && finish<=b.length,"Truncated code item");
            boolean serviceType=false, startCall=false, feature=false, hasFeature=false;
            boolean binderCall=false, binderName=false;
            for(int p=off+16;p<finish;) {
                int op=u16(p)&255, w=width(p,(int)finish);
                require(w>0 && (long)p+2L*w<=finish,"Invalid instruction width");
                if(op==0x1a || op==0x1b) {
                    String value=str(op==0x1a?u16(p+2):u32(p+2));
                    feature |= value.equals("android.software.webview");
                    binderName |= value.equals("webviewupdate");
                }
                if(op==0x1c) serviceType |= type(u16(p+2)).equals(SERVICE);
                if((op>=0x6e&&op<=0x72)||(op>=0x74&&op<=0x78)) {
                    String call=method(u16(p+2));
                    startCall |= call.equals("Lcom/android/server/SystemServiceManager;->startService");
                    hasFeature |= call.endsWith(";->hasSystemFeature");
                    binderCall |= call.endsWith(";->publishBinderService");
                }
                p+=2*w;
            }
            if(cls.equals(SERVER) && serviceType && startCall && feature && hasFeature) startup=true;
            if(cls.equals(SERVICE) && name.equals("onStart") && binderCall && binderName) publishes=true;
        }
        void scan() throws IOException {
            int count=u32(96), off=u32(100);
            require(count>=0 && (long)off+32L*count<=b.length,"Invalid class table");
            for(int i=0;i<count;i++) {
                int item=off+32*i; String cls=type(u32(item));
                if(!cls.equals(FACTORY)&&!cls.equals(LOADER)&&!cls.equals(SERVER)&&
                   !cls.startsWith("Lcom/android/server/webkit/")&&
                   !cls.equals("Landroid/webkit/WebViewZygote;")) continue;
                Set<String> found=methods.computeIfAbsent(cls,k->new HashSet<>());
                int data=u32(item+24); if(data==0) continue;
                int[] pos={data}; int sf=leb(pos), inf=leb(pos), direct=leb(pos), virt=leb(pos);
                require(sf>=0&&inf>=0&&direct>=0&&virt>=0 && (long)sf+inf+direct+virt<100000,"Invalid class data");
                for(int f=0;f<sf+inf;f++) { leb(pos);leb(pos); }
                for(int group=0;group<2;group++) {
                    int idx=0, total=group==0?direct:virt;
                    for(int m=0;m<total;m++) {
                        idx+=leb(pos); int flags=leb(pos), code=leb(pos);
                        String full=method(idx), name=full.substring(full.indexOf("->")+2);
                        if(code!=0) { found.add(name); if(cls.equals(SERVER)||cls.equals(SERVICE)) code(cls,name,code); }
                        if((flags&0x100)!=0) found.add(name+signature(idx));
                    }
                }
            }
        }
    }
    static boolean frameworkComplete() {
        Set<String> factory=methods.getOrDefault(FACTORY,Collections.emptySet());
        Set<String> loader=methods.getOrDefault(LOADER,Collections.emptySet());
        return startup && publishes &&
            factory.containsAll(Arrays.asList("getProvider","prepareWebViewInZygote")) &&
            loader.containsAll(Arrays.asList("reserveAddressSpaceInZygote", "nativeReserveAddressSpace(J)Z",
                "nativeCreateRelroFile(Ljava/lang/String;Ljava/lang/String;Ljava/lang/ClassLoader;)Z",
                "nativeLoadWithRelroFile(Ljava/lang/String;Ljava/lang/String;Ljava/lang/ClassLoader;)I")) &&
            methods.entrySet().stream().anyMatch(e->e.getKey().startsWith("Lcom/android/server/webkit/WebViewUpdateServiceImpl")&&e.getValue().size()>=3);
    }
    static void jars(List<String> paths) throws IOException {
        // OEM classpaths can contain more than 64 entries. Bound the supplied
        // list separately from files actually scanned, and stop once all the
        // required definitions/code were found in the priority framework JARs.
        require(paths.size()<=256,"Too many classpath entries");
        int total=0, scanned=0;
        for(String path:paths) {
            if(frameworkComplete()) break;
            File f=new File(path); if(!f.isFile()) continue;
            require(++scanned<=64,"Framework definitions not found within 64 scanned JARs");
            try(ZipFile zip=new ZipFile(f)) {
                Enumeration<? extends ZipEntry> list=zip.entries();
                while(list.hasMoreElements()) {
                    if(frameworkComplete()) break;
                    ZipEntry e=list.nextElement();
                    if(!e.getName().matches("classes[0-9]*\\.dex")) continue;
                    require(e.getSize()>0 && e.getSize()<=MAX_DEX,"DEX too large: "+path);
                    total+=e.getSize(); require(total<=256*1024*1024,"DEX scan budget exceeded");
                    byte[] data=new byte[(int)e.getSize()];
                    try(DataInputStream in=new DataInputStream(zip.getInputStream(e))) { in.readFully(data); }
                    new Dex(data).scan();
                }
            }
        }
        require(methods.getOrDefault(FACTORY,Collections.emptySet()).contains("getProvider"),"WebViewFactory.getProvider definition/code missing");
        Set<String> loader=methods.getOrDefault(LOADER,Collections.emptySet());
        require(loader.contains("reserveAddressSpaceInZygote"),"WebViewLibraryLoader reservation code missing");
        require(methods.get(FACTORY).contains("prepareWebViewInZygote"),"WebViewFactory preparation code missing");
        for(String sig:new String[]{"nativeReserveAddressSpace(J)Z",
            "nativeCreateRelroFile(Ljava/lang/String;Ljava/lang/String;Ljava/lang/ClassLoader;)Z",
            "nativeLoadWithRelroFile(Ljava/lang/String;Ljava/lang/String;Ljava/lang/ClassLoader;)I"})
            require(loader.contains(sig),"Missing native contract: "+sig);
        require(publishes,"WebViewUpdateService.onStart Binder publication code missing");
        require(startup,"SystemServer feature check + WebView service startup code not recognized");
        boolean impl=methods.entrySet().stream().anyMatch(e->e.getKey().startsWith("Lcom/android/server/webkit/WebViewUpdateServiceImpl")&&e.getValue().size()>=3);
        require(impl,"WebView update implementation class/code missing");
        ok("framework scan: "+scanned+" JARs, "+total+" decompressed DEX bytes");
        ok("DEX class definitions, native signatures, Binder publication and startup references");
    }
    static Object call(Object o, Class<?> base, String method, Class<?>[] types, Object... args) throws Exception {
        Method m=base.getDeclaredMethod(method,types); m.setAccessible(true); return m.invoke(o,args);
    }
    static void prepareLooper() throws Exception {
        // app_process does not perform ActivityThread.main() preparation.
        // ActivityThread.systemMain() immediately constructs Handler objects.
        Class<?> looper=Class.forName("android.os.Looper");
        if(call(null,looper,"getMainLooper",new Class<?>[0])==null) {
            require(call(null,looper,"myLooper",new Class<?>[0])==null,
                    "Unexpected existing Looper without a main Looper");
            call(null,looper,"prepareMainLooper",new Class<?>[0]);
        }
    }
    static String provider(Object pm, boolean forceSupply) throws Exception {
        // Only NameNotFoundException means absent. Remote/Binder, permission and
        // reflection errors must propagate, never fall back to overwriting APKs.
        Object info;
        try {
            info=call(pm,Class.forName("android.content.pm.PackageManager"),"getApplicationInfo",
                    new Class<?>[]{String.class,int.class},"com.android.webview",128);
        } catch(InvocationTargetException e) {
            Throwable cause=e.getCause();
            if(cause!=null && Class.forName("android.content.pm.PackageManager$NameNotFoundException").isInstance(cause)) {
                ok("provider absent (PackageManager API confirmed)");
                return "supply";
            }
            throw e;
        }
        require(info!=null,"PackageManager returned no ApplicationInfo; package state unknown");
        Class<?> appInfo=Class.forName("android.content.pm.ApplicationInfo");
        require((appInfo.getField("flags").getInt(info)&1)!=0,"Existing com.android.webview is data-only; review/remove it first");
        Object metadata=appInfo.getField("metaData").get(info);
        require(metadata!=null,"Existing provider has no WebView metadata");
        Object library=call(metadata,Class.forName("android.os.BaseBundle"),"getString",
                new Class<?>[]{String.class},"com.android.webview.WebViewLibrary");
        require("libwebviewchromium.so".equals(library),"Existing provider uses an unreviewed native library contract");
        String action=forceSupply?"supply":"reuse";
        ok("existing system provider confirmed; action="+action);
        return action;
    }
    static void writeProviderState(String path, String action) throws IOException {
        require(path!=null && !path.isEmpty(),"Missing provider result path");
        require("supply".equals(action)||"reuse".equals(action),"Invalid provider result");
        try(FileOutputStream out=new FileOutputStream(path)) {
            out.write((action+"\n").getBytes(StandardCharsets.US_ASCII));
            out.getFD().sync();
        }
    }
    static void candidate(Object pm) throws Exception {
        String path=System.getenv("WEAR_WEBVIEW_APK");
        require(path!=null && !path.isEmpty(),"Missing bundled APK path for supply action");
        Object pkg=call(pm,Class.forName("android.content.pm.PackageManager"),"getPackageArchiveInfo",
                new Class<?>[]{String.class,int.class},path,128);
        require(pkg!=null,"Bundled APK cannot be parsed by this firmware");
        Class<?> packageInfo=Class.forName("android.content.pm.PackageInfo");
        require("com.android.webview".equals(packageInfo.getField("packageName").get(pkg)),"Unexpected bundled package name");
        Object app=packageInfo.getField("applicationInfo").get(pkg);
        Class<?> appInfo=Class.forName("android.content.pm.ApplicationInfo");
        int deviceSdk=Class.forName("android.os.Build$VERSION").getField("SDK_INT").getInt(null);
        int minSdk=appInfo.getField("minSdkVersion").getInt(app);
        require(minSdk<=deviceSdk,"Bundled APK minSdk "+minSdk+" exceeds device SDK "+deviceSdk);
        require(appInfo.getField("targetSdkVersion").getInt(app)>=33,"Bundled WebView targetSdk too low");
        Object metadata=appInfo.getField("metaData").get(app);
        require(metadata!=null,"Bundled WebView metadata missing");
        require("libwebviewchromium.so".equals(call(metadata,Class.forName("android.os.BaseBundle"),"getString",
                new Class<?>[]{String.class},"com.android.webview.WebViewLibrary")),"Bundled native contract differs");
        int pageKey=Class.forName("android.system.OsConstants").getField("_SC_PAGESIZE").getInt(null);
        long page=(Long)call(null,Class.forName("android.system.Os"),"sysconf",new Class<?>[]{int.class},pageKey);
        String abis=System.getenv("WEAR_WEBVIEW_ABIS");
        require(abis!=null&&!abis.isEmpty(),"Missing selected APK ABIs");
        try(ZipFile zip=new ZipFile(path)) {
            for(String abi:abis.split(" ")) {
                ZipEntry entry=zip.getEntry("lib/"+abi+"/libwebviewchromium.so");
                require(entry!=null,"Bundled APK lacks "+abi);
                byte[] head=new byte[4096];
                try(DataInputStream in=new DataInputStream(zip.getInputStream(entry))) { in.readFully(head); }
                ByteBuffer elf=ByteBuffer.wrap(head).order(ByteOrder.LITTLE_ENDIAN);
                require(elf.getInt(0)==0x464c457f && elf.get(5)==1,"Invalid APK ELF header");
                boolean is64=abi.equals("arm64-v8a");
                require(elf.get(4)==(is64?2:1) && elf.getShort(18)==(is64?183:40),"Wrong APK native ABI");
                long offset=is64?elf.getLong(32):Integer.toUnsignedLong(elf.getInt(28));
                int size=Short.toUnsignedInt(elf.getShort(is64?54:42));
                int count=Short.toUnsignedInt(elf.getShort(is64?56:44));
                require(offset>=0 && count>0 && count<=64 && size>0 && offset+(long)size*count<=head.length,"APK ELF program table outside bounded header");
                for(int i=0;i<count;i++) {
                    int ph=(int)offset+i*size;
                    if(elf.getInt(ph)!=1) continue;
                    long align=is64?elf.getLong(ph+48):Integer.toUnsignedLong(elf.getInt(ph+28));
                    require(align>=page,"Bundled "+abi+" ELF is not aligned for page size "+page);
                }
            }
        }
        ok("bundled APK metadata, ABIs and native ELF page alignment");
    }
    static void androidResources() throws Exception {
        prepareLooper();
        Class<?> thread=Class.forName("android.app.ActivityThread");
        Object main=call(null,thread,"systemMain",new Class<?>[0]);
        Object context=call(main,thread,"getSystemContext",new Class<?>[0]);
        Class<?> ctx=Class.forName("android.content.Context");
        Object pm=call(context,ctx,"getPackageManager",new Class<?>[0]);
        require((Boolean)call(pm,Class.forName("android.content.pm.PackageManager"),"hasSystemFeature",
                new Class<?>[]{String.class},"android.hardware.type.watch"),"Device does not declare watch feature");
        Object res=call(context,ctx,"getResources",new Class<?>[0]);
        Class<?> resources=Class.forName("android.content.res.Resources");
        int id=(Integer)call(res,resources,"getIdentifier",new Class<?>[]{String.class,String.class,String.class},
                            "config_webview_packages","xml","android");
        require(id!=0,"Effective framework WebView provider resource missing");
        Object xml=call(res,resources,"getXml",new Class<?>[]{int.class},id);
        Class<?> parser=Class.forName("org.xmlpull.v1.XmlPullParser");
        boolean provider=false;
        try {
            for(int i=0;i<2048;i++) {
                int event=(Integer)call(xml,parser,"next",new Class<?>[0]);
                if(event==1) break;
                if(event==2 && "webviewprovider".equals(call(xml,parser,"getName",new Class<?>[0]))) {
                    Object pkg=call(xml,parser,"getAttributeValue",new Class<?>[]{String.class,String.class},null,"packageName");
                    Object available=call(xml,parser,"getAttributeValue",new Class<?>[]{String.class,String.class},null,"availableByDefault");
                    if("com.android.webview".equals(pkg)&&"true".equals(available)) provider=true;
                }
            }
        } finally { call(xml,Class.forName("android.content.res.XmlResourceParser"),"close",new Class<?>[0]); }
        require(provider,"Effective OEM provider list does not allow com.android.webview by default");
        providerAction=provider(pm,"true".equals(System.getenv("WEAR_WEBVIEW_FORCE_PROVIDER")));
        if("supply".equals(providerAction)) candidate(pm);
        ok("watch feature and effective provider configuration");
    }
    public static void main(String[] args) {
        try {
            if(args.length==0) throw new IOException("Expected --device or --dex <JAR...>");
            if(args[0].equals("--device")) androidResources();
            else require(args[0].equals("--dex"),"Unknown mode");
            jars(Arrays.asList(args).subList(1,args.length));
            if(args[0].equals("--device")) {
                writeProviderState(System.getenv("WEAR_WEBVIEW_PROVIDER_STATE"),providerAction);
            }
            System.out.println("PREFLIGHT_JAVA_PASS (rendering and OEM control flow still require boot testing)");
            System.exit(0);
        } catch(Throwable e) {
            while(e instanceof InvocationTargetException && e.getCause()!=null) e=e.getCause();
            System.err.println("FAIL "+e.getClass().getSimpleName()+": "+e.getMessage());
            e.printStackTrace(System.err);
            System.exit(1);
        }
    }
}

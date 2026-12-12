// SPDX-License-Identifier: GPL-3.0-only
package org.wearos.webview;

import java.lang.reflect.*;
import java.security.MessageDigest;

/** PackageManager inspection only; APK installation remains in the module shell script. */
public final class ProviderRuntime {
    private static final String PACKAGE = "com.android.webview";
    private static final int FLAGS = 128 | 64; // metadata + signatures

    private static Object packageManager() throws Exception {
        WearPreflight.prepareLooper();
        Class<?> thread = Class.forName("android.app.ActivityThread");
        Object main = WearPreflight.call(null, thread, "systemMain", new Class<?>[0]);
        Object context = WearPreflight.call(main, thread, "getSystemContext", new Class<?>[0]);
        return WearPreflight.call(context, Class.forName("android.content.Context"),
                "getPackageManager", new Class<?>[0]);
    }

    private static Object info(Object pm, String archive) throws Exception {
        Class<?> api = Class.forName("android.content.pm.PackageManager");
        Object result = WearPreflight.call(pm, api, archive == null ? "getPackageInfo" : "getPackageArchiveInfo",
                new Class<?>[]{String.class, int.class}, archive == null ? PACKAGE : archive, FLAGS);
        WearPreflight.require(result != null, "Package could not be parsed");
        WearPreflight.require(PACKAGE.equals(result.getClass().getField("packageName").get(result)), "Unexpected package");
        return result;
    }

    static String signer(Object pkg) throws Exception {
        Object[] signatures = (Object[]) pkg.getClass().getField("signatures").get(pkg);
        WearPreflight.require(signatures != null && signatures.length == 1, "Expected one provider signer");
        byte[] certificate = (byte[]) signatures[0].getClass().getMethod("toByteArray").invoke(signatures[0]);
        StringBuilder result = new StringBuilder();
        for (byte value : MessageDigest.getInstance("SHA-256").digest(certificate)) result.append(String.format("%02x", value & 255));
        return result.toString();
    }

    private static long version(Object pkg) throws Exception {
        return (Long) pkg.getClass().getMethod("getLongVersionCode").invoke(pkg);
    }

    public static void main(String[] args) {
        try {
            WearPreflight.require(args.length >= 1, "Missing operation");
            String operation = args[0];
            WearPreflight.require(operation.equals("plan") || operation.equals("verify") || operation.equals("inspect"), "Unknown operation");
            Object pm = packageManager();
            Object installed = info(pm, null);
            Object app = installed.getClass().getField("applicationInfo").get(installed);
            String path = (String) app.getClass().getField("sourceDir").get(app);
            int flags = app.getClass().getField("flags").getInt(app);
            Object metadata = app.getClass().getField("metaData").get(app);
            WearPreflight.require(metadata != null && "libwebviewchromium.so".equals(
                    WearPreflight.call(metadata, Class.forName("android.os.BaseBundle"), "getString",
                            new Class<?>[]{String.class}, "com.android.webview.WebViewLibrary")),
                    "Provider WebView metadata is missing or incompatible");
            boolean data = path != null && path.startsWith("/data/app/");
            System.out.println("PROVIDER_PATH=" + path);
            System.out.println("PROVIDER_VERSION=" + version(installed));
            System.out.println("PROVIDER_SYSTEM=" + ((flags & 1) != 0 ? "1" : "0"));
            System.out.println("PROVIDER_DATA=" + (data ? "1" : "0"));
            if (!operation.equals("inspect")) {
                WearPreflight.require(args.length == 2, "Missing base APK");
                Object candidate = info(pm, args[1]);
                WearPreflight.require(signer(candidate).equals(signer(installed)), "Provider signer differs from module base");
                WearPreflight.require((flags & 1) != 0, "System base has not been scanned; reboot first");
                WearPreflight.require(version(installed) >= version(candidate), "Unexpected provider version");
                if (operation.equals("plan") && !data) {
                    String[] splits = (String[]) app.getClass().getField("splitSourceDirs").get(app);
                    WearPreflight.require(splits == null || splits.length == 0,
                            "Existing provider uses split APKs; preserving it without a partial update");
                }
                if (operation.equals("verify")) WearPreflight.require(data, "Provider is not installed in /data/app");
                else System.out.println("ACTION=" + (data ? "ready" : "install"));
            }
            // systemMain() may have started non-daemon Android threads.
            System.out.flush();
            System.exit(0);
        } catch (Throwable error) {
            while (error instanceof InvocationTargetException && error.getCause() != null) error = error.getCause();
            System.err.println("PROVIDER_ERROR=" + error);
            System.exit(1);
        }
    }
}

# 调研和证据边界（2026-11-29）

## 已有方案检索

本次按 GitHub 仓库搜索 `webview magisk`、`webview wear os` 并读取相关项目 README、归档状态及 release assets，未找到可直接满足 SM-L315F / SDK36 / ARM32 / 缺系统桥接库 的维护中完整方案。该结论限于本次检索范围，不代表不存在任何其他项目。

- [Open WebView](https://github.com/Magisk-Modules-Alt-Repo/open_webview)：GitHub 报告已归档。
- [Bromite](https://github.com/bromite/bromite)：本次读取的最后 push 时间为 2024-01-24，不能作为当前维护中的安全更新来源。
- [hddq Vanadium 模块](https://github.com/hddq/magisk-vanadium-webview)：README 要求 ARM64，使用配置包/overlay，并非本机直接替换方案。
- [hddq Cromite 模块](https://github.com/hddq/magisk-cromite-webview)：README 要求 ARM64，并声明 Cromite 不再活跃维护。
- [Cromite release](https://github.com/uazo/cromite/releases)：本次 latest `153.0.8010.37` 有 ARM32 浏览器，但只有 ARM64 SystemWebView。不能把 ARM32 浏览器资产视为独立 WebView APK。
- [Thorium Android](https://github.com/Alex313031/Thorium-Android/releases)：本次读取的近期 release 无 assets，未取得符合条件的独立 ARM32 包。

## 三星固件实际代码

2026-11-27 保存在原工作区的实机 JAR，在本次 ADB 中重新计算哈希完全一致：

| 文件 | SHA-256 |
| --- | --- |
| services.jar | `30d5efae122d3bbbf6779fa522b2fdd3c7539d7e7131d805501e2dc165353ef9` |
| framework.jar | `4a193bf78b75a29d19fda1b6038759f0e4ec92f08e5dd923686199037d8dd5d5` |

按 DEX class_defs 确认存在 `SystemServer`、`WebViewUpdateService`、`WebViewUpdateServiceImpl2`、`SystemImpl`、`WebViewFactory`、`WebViewLibraryLoader`、`WebViewFactoryProvider`。用 JADX 1.5.6 定向反编译，发现：

- `SystemServer` 保留按 `android.software.webview` feature 启动服务的判断；后续也有 provider/RELRO 准备调用。
- `WebViewUpdateService.onStart()` 发布 `webviewupdate` 服务。
- `WebViewUpdateServiceImpl2.validityResult()` 检查框架兼容性、版本和 provider 元数据；system app 可跳过配置签名白名单要求。故不能把普通 `pm install` 与开机扫描到 system app 视为等效。
- `WebViewFactoryProvider` 的 B 入口路径要求 versionCode 至少 `661308800`，T 路径要求 targetSdk 至少 33。候选静态满足这两个范围，且两个入口均有类定义；这仍不是完整运行验证。
- `WebViewLibraryLoader` 明确加载 `webviewchromium_loader`。候选实际 DEX 反编译结果明确加载 `webviewchromium_plat_support`。

大型 SystemServer、WebViewUpdateServiceImpl2 的 JADX 输出含若干方法反编译错误；以上结论只基于明确恢复的相关路径，并以 class_defs 和 AOSP 对照支持，不声称所有方法都已正确还原。REA 的签名静态工具也用于 APK 结构核对；REA Java 反编译后端缺少 headless JADX provider，因此使用本地已有的 JADX CLI。没有修改 REA 配置。

## 平台库

实机限定路径检查未找到两个平台库；`libhwui`、ART `libnativeloader` 和已检查的其它依赖路径存在。已从实机读取 14 个依赖库的 ELF 导出符号、版本及哈希，保存 `config/device-abi.json`。固件二进制不进 Git。

[AOSP loader 构建配置](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/loader/Android.bp) 依赖 `libdl`、`liblog`、`libnativeloader`；[plat_support 配置](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/native/webview/plat_support/Android.bp) 依赖 `libandroidfw`、`libcutils`、`libhwui`、`liblog`、`libnativehelper`、`libui`、`libutils`、`libvulkan`（构建器还可能加入 libc++/bionic）。后者使用私有 hwui 头文件和 C++ 回调结构。

系统 `libhwui` 实际导出 `WebViewFunctor_create/release/queryPlatformRenderMode/reportRenderingThreads` 等平台符号，ART 也导出 native loader API。**存在同名符号只是候选构建可行性的证据，不能证明结构布局一致。** 使用 AOSP16 源码、精确导入符号版本审计及实机渲染测试逐步验证；不拼接其他 Android 版本的预编译系统库。

[AOSP 默认原生公共库列表](https://android.googlesource.com/platform/system/core/+/refs/heads/android16-release/rootdir/etc/public.libraries.android.txt) 声明 `libwebviewchromium_plat_support.so`；[ART 的列表解析](https://android.googlesource.com/platform/art/+/refs/heads/android16-release/libnativeloader/public_libraries.cpp) 支持 `nopreload`。本项目安装时合并本机列表并为此库添加 `nopreload`，不提前假定三星保留该条目。本次后续 ADB 连接已离线，未取得本机列表的新读数；这个合并逻辑经过本地保留/去重测试，实机按需加载仍待验证。

## KSU 挂载

实测用户空间 `ksud 02ed0893 (uapi: 6)`，管理器 ReSukiSU `v4.2.0-rc3`；此信息不等于已完整识别内核 KSU commit。`/data/adb/metamodule` 指向已启用的 `magic_mount_rs`，v4.2.0-980。PID1 与 system_server 都能看到权限目录上的 KSU 挂载。两个进程的挂载命名空间 ID 不同，因此不把 root shell 可见性当成所有应用可见性。

当前 metamodule 的 `metamount.sh` 调用 ARM32 `meta-mm`，成功后执行 `ksud kernel notify-module-mounted`。这支持已有挂载能力，但尚未为本项目新文件实测早于 zygote 的时序；探针用于这一阶段验证。

## 尚待完成

1. 在普通 GitHub-hosted runner 上完成首次最小源码 Actions 编译，处理真实编译或 ABI 审计错误；本地 Windows 未执行 Android NDK 交叉编译。
2. 确认开机早期挂载、实际 SELinux 标签以及目标 app 的可见性。
3. 在明确的恢复入口下验证库/JNI加载、提供程序有效性、RELRO 和真实页面。
4. 验证后更新到近期稳定 ARM32 WebView；旧版固定预编译包仅用于恢复链路测试。
5. 确认系统无法启动时可用的离线恢复方式。当前只验证正常开机后的无线 ADB/root。

## 主要来源

- [Chromium AOSP 系统集成指南](https://chromium.googlesource.com/chromium/src/+/main/android_webview/docs/aosp-system-integration.md)
- [WebView 编译说明](https://chromium.googlesource.com/chromium/src/+/main/android_webview/docs/build-instructions.md)
- [AOSP Android16 WebView 预编译包](https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/)
- [AOSP SystemServer](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/java/com/android/server/SystemServer.java)
- [AOSP WebViewUpdateServiceImpl2](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android16-release/services/core/java/com/android/server/webkit/WebViewUpdateServiceImpl2.java)
- [KSU 模块指南](https://kernelsu.org/guide/module.html)、[metamodule](https://kernelsu.org/guide/metamodule.html)、[恢复说明](https://kernelsu.org/guide/rescue-from-bootloop.html)

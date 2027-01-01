# WearOS-Webview

## 0.4.2：Android 17 实验支持

KernelSU / ReSukiSU 安装程序接受 Android 16（SDK 36）和 Android 17（SDK 37）。
预检记录实际 SDK，并按设备的 SDK 判断自带 APK 的最低版本要求。继续使用 Android 16
的 AOSP 桥接库和固定版本的 WebView APK，保留系统服务、provider、ABI 和原生链接检查。

三星 SM-L315F 的 Android 17 固件 `L315FXXU3CZK2`（`zygote32`）已通过真机 Java 预检、
两个 ARM32 桥接库的 root 进程链接检查和临时目录安装脚本测试。尚未验证重启后的挂载、
普通应用加载和页面渲染。首次测试建议使用管理器直接安装的默认 `basic` 模式，
先确认可用的模块禁用或恢复方式，再按下方“安装、验证与回退”操作。

## KernelSU 管理器更新

从 0.4.1 起，发布模块的 `module.prop` 包含：

```properties
updateJson=https://github.com/gohj99/WearOS-Webview/releases/latest/download/update.json
```

兼容的 KSU 管理器通过此地址检查版本、下载 ZIP 和读取更新日志。`update.json` 与
`changelog.md` 在打包时自动生成，随 GitHub Release 发布；版本号和 versionCode 来自
`config/build-lock.json`，下载链接固定到对应版本。地址始终跟随最新已发布 Release，
不会提前指向尚未完成的构建。旧模块需要先安装一次 0.4.1 或更新版本，之后即可在管理器中检查更新。

## 0.4.0：data provider 与 GWH 增强模式

模块仍保留系统底包和两个桥接库。首次开机完成后，`service.sh` 自动调用
`install-provider.sh`，通过包管理器将同签名 APK 安装成 `/data/app` 下的系统应用更新。
脚本检查签名、版本、系统身份及实际 `sourceDir`；已有同签名的较新 data 版本会保留，
不降级、不清除应用数据。APK 安装失败保留系统底包，记录在模块目录的
`provider-install.log`，可用 `sh /data/adb/modules/wearos_webview/control.sh install-provider` 重试。
不直接复制文件到 `/data/app`，不在 post-fs-data 阶段调用 PackageManager。
已有 OEM 的独立 provider 使用它自己的 APK 做 data 更新，保持原签名；split provider
暂不自动重装，避免漏掉拆分包，保留原包并明确报告。

- 独立安装默认 `basic`：平台支持库仍带 `nopreload`，沿用原有成功加载方式；使用 WebView
  的应用及相关渲染进程仍需关闭 KernelSU 的“撤销模块修改”。不需要安装 GWH。
- GWH 安装：从 `gohj99/WearOS-Webview` GitHub Release 下载 ZIP 和 `SHA256SUMS`，检查
  `webviewProtocol=1`，安装后直接在待生效模块中运行 `control.sh enhanced`。
  第一次正常重启就使用增强配置，无需先重启到基础模式再重启切换。GWH 不内置此模块、
  WebView APK、桥接库或预检 JAR。
- 已安装模块可用 `control.sh basic` / `control.sh enhanced` 切换；下一次重启生效。
  `control.sh status` 区分请求模式、本次启动准备的模式和当前 provider 路径，
  准备了 enhanced 配置本身不代表已确认渲染成功。

增强模式在公共库配置中去掉 `libwebviewchromium_plat_support.so` 的 `nopreload`，
利用平台 native-loader 在 zygote 阶段的 `RTLD_NOW | RTLD_NODELETE` 预加载及 fork 继承。
原 loader 继续走框架的地址空间预留流程。预加载不主动调用 provider 的 JNI_OnLoad、
不创建 WebView、不把其他模块重新挂回应用。GWH 的 Xposed 部分只观察现有 WebView 服务
及 provider 准备过程；系统底包保留后无需放宽 provider 签名校验。

新链路尚未经手表实测。必须确认 Android 实际预加载时序、撤销后的 namespace 链接和
JNI 注册，以及普通应用、WebView 子 zygote 和隔离渲染进程的页面渲染。预加载失败可能
影响 zygote 启动，须保留设备既有的模块恢复入口；可在可用 root 环境下恢复 basic 或
禁用模块并重启。关闭增强模式不热卸载已加载库，也不自动删除 data provider。

源码实现日期：2026-12-12。以下 0.3 系列说明保留为原有实现依据，安装后行为以上述内容为准。

为基于 Android 16 或 17 的 Wear OS 恢复系统 WebView 的实验性 KernelSU 模块。**从 0.3 起取消型号、固件指纹、framework/services JAR 和系统库哈希白名单，改为安装时检查本机能力。** 一个 ZIP 包含 ARM32 和 ARM64 候选，适配 `zygote32`、`zygote64`、`zygote64_32`、`zygote32_64`。

不同厂商、型号及固件保留的 WebView 基础代码可能不同。**安装预检通过只表示允许实验安装，不表示系统启动、应用命名空间、JNI 或实际渲染已经验证。** 0.3.2 已在 SM-L315F 的实际 KSU root 环境中通过 Java 预检、两个桥接库的原生链接检查，以及 KSU BusyBox 下的临时目录安装脚本测试（`STAGING_SCRIPT_PASS`）。该测试未启用模块，重启后的服务/provider 和页面渲染尚未验证。

> 0.2.0 的兼容头含有不完整的 GraphicBuffer/Canvas 实现，符号检查无法识别这些问题，不建议使用。0.3 移除了这些占位实现：使用完整的 AOSP Canvas 声明，并用 AHardwareBuffer 实现旧图形缓冲回调，不再伪造 `sp`、`std::string` 或分配私有 GraphicBuffer 对象。

## 安装时检查什么

| 检查 | 处理 |
| --- | --- |
| KernelSU/ReSukiSU、开机安装、非 late-load、SDK 36 或 37 | 不符合则停止；不支持 Recovery ZIP 刷入 |
| ARM 用户空间与 zygote | 自动选择 ARM32、ARM64 或两套库；x86 暂不支持 |
| 实际 `android.hardware.type.watch` feature | 在独立 `app_process` 中查询 PackageManager，不猜测品牌 |
| 有效 `config_webview_packages`（包括本机生效的资源覆盖） | 允许 `com.android.webview` 且 `availableByDefault=true` 才继续；不强行改 OEM provider 白名单 |
| framework/system_server classpath 内嵌 DEX | 读取 `class_defs`、`class_data`、方法签名、代码项；不把字符串命中当作实现存在 |
| `WebViewFactory`、`WebViewLibraryLoader` | 要求提供程序/zygote 准备代码和三个准确 JNI native 方法签名 |
| `WebViewUpdateService`、Impl/Impl2、`SystemServer` | 要求服务类、实现方法、onStart 发布 `webviewupdate` 的调用，以及 SystemServer 中 feature 查询 + 服务类引用 + startService 调用 |
| 两个桥接库 | 优先复用设备现有文件；缺少的才补入。每个用户空间 ABI 用独立进程 `dlopen(RTLD_NOW)` 检查实际依赖和符号，确认 `JNI_OnLoad` 导出；不会调用 JNI_OnLoad |
| 已有 `com.android.webview` | 保留 OEM/已更新系统 provider，核对其 WebView 元数据；不降级替换。仅有 data APK 时拒绝并要求先核实该包 |
| 新装 APK | 由本机包解析器检查包名、minSdk/targetSdk 和 WebView 元数据，并核对所需 ABI、ELF 页面对齐 |
| 模块输入 | 执行辅助程序前校验整个发布输入的 SHA-256 |

最多接收 256 个 classpath 路径，优先检查 framework/services JAR；找到全部所需证据后停止，不要求扫描整条 classpath。实际读取最多 64 个文件、每个 DEX 64 MiB、总计 256 MiB；Java 预检最多 60 秒、每次原生链接预检最多 20 秒。只有代码引用但无类定义、DEX 已从 JAR 剥离、方法签名不匹配、厂商裁掉服务，都会给出具体失败原因。**代码引用检查不等同于控制流分析：厂商可能还有额外条件，须重启后核实实际服务启动。**

预检不加载 WebView、不启动/修改 system_server、不安装辅助 APK。它通过单独的 `app_process` 读取系统资源；隐藏 API/SELinux/命名空间限制导致无法确认时会停止，不尝试放宽策略。原生链接检查只验证 root 进程可见的依赖；普通应用的 linker namespace 和 SELinux 必须由重启后的测试验证。

0.3.2 修正管理器安装时 `pm path` 的 Binder ShellCommand 事务失败：安装阶段不再调用 `pm/cmd package`，而是由检查器直接调用 PackageManager API，只有明确的 `NameNotFoundException` 才视为未安装。查询或权限错误保留原因并停止，不误判为空包列表。检查器先准备主 Looper，全部检查通过后才写入 `provider-state.txt`（`supply` 或 `reuse`），安装脚本验证该结果再决定是否放入 APK。

不再绑定 Magic Mount-rs 的包名或版本号。支持当前 KSU 已选择的挂载 metamodule；如果没有 metamodule，则要求该 KSU 分支自身提供早期系统挂载。选中的 metamodule 禁用/待卸载时停止。安装脚本无法证明下一次开机的挂载时序，因此会记录 backend，并要求重启后验证。**feature XML 和系统应用必须在 PackageManager 扫描和 SystemServer 启动前挂载。**

## AOSP 依据与实现

- [Android 16 SystemServer](https://android.googlesource.com/platform/frameworks/base/+/android-16.0.0_r1/services/java/com/android/server/SystemServer.java)：`hasSystemFeature(FEATURE_WEBVIEW)` 条件下启动 WebViewUpdateService。三星 SM-L315F 提取的真实 JAR 中也保留了该路径；其它固件由预检识别引用，仍须验证实际启动。
- [WebViewLibraryLoader](https://android.googlesource.com/platform/frameworks/base/+/android-16.0.0_r1/core/java/android/webkit/WebViewLibraryLoader.java)、[native loader](https://android.googlesource.com/platform/frameworks/base/+/android-16.0.0_r1/native/webview/loader/)：zygote 地址空间预留、RELRO 与三个 JNI 接口。
- [plat_support](https://android.googlesource.com/platform/frameworks/base/+/android-16.0.0_r1/native/webview/plat_support/) 与 [完整 Canvas 声明](https://android.googlesource.com/platform/frameworks/base/+/android-16.0.0_r1/libs/hwui/hwui/Canvas.h)：保留 AOSP draw functor、GL、软件绘制表和 JNI 注册。Canvas 只将一个未使用资源解析器头换成类型前向声明，类主体/vtable 不变。
- 旧 GraphicBuffer 回调改用 NDK `AHardwareBuffer_allocate/lock/unlock/describe/release`。只保留 AOSP `AHardwareBuffer_to_ANativeWindowBuffer` 转换这一私有函数导入，由安装时链接检查验证，不假定私有对象大小、引用计数或 libc++ string 布局。

依赖由设备的 ART、libhwui、libnativewindow、libutils、libc++/bionic 等提供，模块不替换这些系统库。使用同一 Android 16 AOSP tag 可以减少差异，但无法消除 OEM 对私有 C++ 布局/回调语义的修改。

## APK

固定来源为 [AOSP chromium-webview android16-release / 134.0.6998.39](https://android.googlesource.com/platform/external/chromium-webview/+/refs/heads/android16-release/134.0.6998.39/)。已实际下载检查：

| 变体 | 包名、版本 | ABI |
| --- | --- | --- |
| arm | `com.android.webview` / `134.0.6998.39` / `699803900` | `armeabi-v7a` |
| arm64 | `com.android.webview` / `134.0.6998.39` / `699803901` | `arm64-v8a` + `armeabi-v7a` |

两者 minSdk 26、targetSdk 35，APK v2 签名验证通过；都是独立版，无 Trichrome 静态库依赖，可选 Java 库是 `androidx.window.extensions`、`android.ext.adservices`。下载与打包均核对 `config/build-lock.json` 固定的 Git blob ID、SHA-256 和 ABI 清单。64/32 混合用户空间使用双 ABI 的 arm64 APK。

**这是旧版 AOSP 开发测试预编译包，不是持续更新的生产 WebView；不适合作为长期联网方案。** 有现成系统 provider 时会优先保留，不降级。以后可替换为独立审核、签名和固定版本的较新 provider；本 Actions 只构建平台桥接库，不构建 Chromium。

## 构建与自动发布

普通 GitHub-hosted `ubuntu-24.04`，NDK `28.2.13676358`。只稀疏检出八个固定 Android 16 tag 的必要源码/头文件，Clang 交叉编译两种 ABI 的两个 `.so` 与只读检查器；**不使用 repo、Soong，也不完整编译 AOSP**。

构建阶段验证 ELF 架构、SONAME、JNI 导出、依赖名单和来源哈希，安装阶段在实际设备验证依赖。原来的 `config/device-abi.json` 仅保留为 SM-L315F 历史参考，不再限制安装或作为通用兼容性的证明。链接期 SONAME 存根不会进入模块。

每次推送 `master` 自动编译、上传 Actions artifact，再根据 `module_version` 发布 Release。标题为 `WearOS-Webview v<版本号>`，不附加 experimental 标签，也不自动标记为 prerelease。相同版本的 Release 已存在则跳过且不覆盖；不存在则创建本次提交的 tag、Release 并上传 ZIP/报告/SHA256SUMS。升级须同时更新 `module_version` 和 `module_version_code`。`workflow_dispatch` 可以关闭发布。

产物：`WearOS-Webview-0.4.2.zip`。模块显示名称为 `WearOS-Webview`，内部 ID 为 `wearos_webview`。GPLv3 许可证随模块发布；上游许可证与最小源码 manifest 同时保留。

```text
customize.sh / preflight.jar         # 安装时能力检查
payload/armeabi-v7a/                 # ARM32 候选库与 linker probe
payload/arm64-v8a/                   # ARM64 候选库与 linker probe
payload/webview-{arm,arm64}.apk       # 按用户空间选择，已有 provider 则保留
system/etc/permissions/android.software.webview.xml
system/etc/public.libraries.txt      # 从本机列表复制、合并，保留 OEM 其它条目
system/lib[64]/*.so                  # 安装时仅写入缺少的桥接库
system/app/WearOSWebview/WearOSWebview.apk # 只在没有现成 provider 时生成
bin/link-probe-* / preflight.log / provider-state.txt / verify.sh
module.prop                         # id=wearos_webview; name=WearOS-Webview
```

`payload/` 的未选内容在成功预检和 staging 后删除，避免保留两份大 APK。输入 SHA-256 是安装前校验记录，不用于对安装后的裁剪目录再次校验。目录/脚本权限 `0755`、普通文件/APK/库 `0644`、owner root:root，新增库标签 `system_lib_file`。没有 `sepolicy.rule`、permissive、Xposed、直接写系统分区或自动重启。

## 安装、验证与回退

通过 KSU 管理器安装 Release ZIP，查看 `WV_PREFLIGHT_BEGIN/END` 和失败项。成功后手动重启。以下每次均是一条可直接粘贴的手表命令：

```sh
su -c 'echo WV_BEGIN; sh /data/adb/modules/wearos_webview/verify.sh; echo WV_END'
```

确认 feature 为 true、`webviewupdate` 为 found、dumpsys 中 provider 有效、ABI 匹配、库/RELRO 加载正常。RELRO 文件存在本身不证明成功；缺失也需结合 fallback 日志解释。

仓库测试应用以普通应用 UID 加载离线 HTML，测试 CSS/JavaScript/Canvas，显示 `OFFLINE_JS_CANVAS PASS`。本地执行 `python tools/build_test_app.py` 构建并安装测试 APK 后：

```sh
su -c 'echo WV_BEGIN; am start -W -n local.gw7.webviewtest/.MainActivity; echo WV_END'
```

还需实际测试触摸、输入、滚动和 HTTPS 内容/错误回调。测试页打开时检查普通应用真实库映射：

```sh
su -c 'echo WV_BEGIN; p=$(pidof local.gw7.webviewtest); if [ -n "$p" ]; then grep -E "webviewchromium|WearOSWebview|shared_relro" /proc/$p/maps | head -n 14; else echo TEST_APP_NOT_RUNNING; fi; echo WV_END'
```

限定日志：

```sh
su -c 'echo WV_BEGIN; logcat -d -t 1200 -v brief WVTEST:I WebViewFactory:I WebViewLibraryLoader:I WebViewUpdateService:I chromium:W linker:W AndroidRuntime:E auditd:W "*:S" | tail -n 90; echo WV_END'
```

需要回退且已授权 ADB/root 仍能连接时（无线 ADB 或设备实际可用的 USB ADB）：

```sh
su -c 'echo WV_BEGIN; for base in /data/adb/modules /data/adb/modules_update; do d=$base/wearos_webview; if [ -d "$d" ]; then touch "$d/disable" "$d/skip_mount"; echo DISABLED_$d; fi; done; echo WV_END'
```

随后手动重启。不要热卸载正在使用的框架库。设备启动失败且 ADB 尚未启动时，上述命令不可达；须事先确认该设备自身可用的 KSU 安全模式或能解密/挂载 `/data` 的 root Recovery。没有音量键的手表不能套用手机的音量键安全模式；恢复方法需按设备实测，模块不承诺通用离线恢复。

历史三星只读证据、来源及未完成事项见 [docs/RESEARCH.md](docs/RESEARCH.md)。本地惯用检查：`python -m unittest discover -s tests -v`。旧 `module/` STAGED 模板和 `probe/` 仅用于历史探针，不是通用 Release。

这是用于三星 SM-L315F / L315FXXS3BZF4 / SDK 36 / zygote32 的实验模块。

包含从固定 AOSP Android 16 源码构建的两个 ARM32 桥接库，以及固定 SHA-256 的 AOSP WebView 134.0.6998.39 独立测试预编译 APK。该 APK 是旧版开发测试包，不能作为长期联网使用的安全更新方案。

CI 会核对 ELF32/ARM、SONAME、JNI_OnLoad、DT_NEEDED 和导入符号版本，并对照本机固件导出的 ABI 快照。安装器还会核对设备指纹、framework/services JAR 和系统依赖库哈希。静态检查通过不代表三星私有结构布局、JNI、SELinux 或页面渲染已经实测兼容。

通过当前 KernelSU/ReSukiSU 管理器安装；要求已经启用被核对过的 Magic Mount-rs v4.2.0-980。安装后由用户手动重启。模块 ID 为 `gw7_webview_restore`。模块不自动重启、不写系统分区、不添加 SELinux allow 规则、不添加 Hook。

只有系统启动后仍能使用的 ADB/root 入口目前得到确认。尚未确认手表无法进入系统时可用的恢复入口，不能保证无线 ADB 在启动故障中可用。安装前先阅读仓库 README 的回退部分。

重启后核对功能声明、webviewupdate 服务和有效提供程序，再用仓库测试 APK 验证离线 JS/Canvas、触摸输入与 HTTPS。详细步骤、回退命令和本次源码调查见 README 与 docs/RESEARCH.md。

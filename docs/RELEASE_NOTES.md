Android 16 / SDK 36 Wear OS 通用实验版，支持 ARM32、ARM64 和混合用户空间；取消固定型号、固件指纹和系统文件哈希白名单。

安装时动态检查手表 feature、有效 OEM provider 配置、framework/services classpath 中真实 DEX 类定义/方法代码、JNI 签名、SystemServer 启动引用与 Binder 发布；对每种 ABI 在独立进程中做原生依赖链接测试。已有系统桥接库和系统 WebView provider 优先保留，仅补缺失文件。挂载后端不再绑定某一 Magic Mount-rs 版本，仍须支持早期系统挂载。

修正 0.2.0 的占位 C++ 实现：保留完整 AOSP Canvas 声明，以 AHardwareBuffer API 实现旧图形缓冲回调，移除伪造的 GraphicBuffer/sp/std::string 布局。请停止使用 0.2.0；历史 Release 的 tag/附件不会被覆盖。

APK 仍是固定 SHA-256 的 AOSP WebView 134.0.6998.39 独立开发测试包（ARM 或 ARM64+ARM），不适合作为长期联网使用的安全更新方案。模块不替换已存在的系统 provider。

普通 GitHub Actions runner 只编译两个桥接库及检查器，不完整编译 AOSP。GPLv3 和上游许可证随包提供。模块 ID 保持 `gw7_webview_restore`。

预检通过表示允许实验安装；不能证明 OEM 的全部启动条件、私有 C++ 布局、应用 linker namespace、SELinux 和实际渲染兼容。原生 root 链接检查不调用 JNI_OnLoad。尚未完成本版本的上表运行测试；请按 README 进行手动重启、服务/provider 验证和普通应用离线 JS/Canvas、触摸、HTTPS 测试。

不写系统分区、不添加 SELinux allow/permissive、不引入 Hook，不自动重启。遇问题通过设备实际可用的已授权 ADB/root 停用 `gw7_webview_restore` 后手动重启；离线恢复入口依设备而异，请参阅 README。

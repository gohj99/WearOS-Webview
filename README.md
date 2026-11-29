# WearOS-Webview

为三星 SM-L315F（Galaxy Watch）恢复系统 WebView 的实验性 KernelSU 模块工程。

当前已完成实机只读调查、APK 静态核对、ARM32 系统 ABI 快照、模块安装检查和 GitHub Actions 构建流程。**尚未完成两个库的 CI 编译或上表运行验证；不能据此称为兼容可用。** 本地 `STAGED` 包保持 `skip_mount`，不恢复功能；CI 正式产物会包含源码编译的两个 `.so`、APK 和功能声明，可用于后续实验。

## 已核对的设备

| 项目 | 结果 |
| --- | --- |
| 型号、系统 | SM-L315F，Android 16 / SDK 36，L315FXXS3BZF4 |
| ABI | `armeabi-v7a,armeabi`，`zygote32`，4 KiB 页 |
| 用户空间 | `ksud 02ed0893 (uapi: 6)`；ReSukiSU Manager `v4.2.0-rc3` |
| 挂载 | 已启用 Magic Mount-rs `v4.2.0-980 / 402000`；PID 1 和 system_server 的权限目录均有 KSU 挂载 |
| WebView | 无 feature、服务和已安装 provider；系统配置仅允许 `com.android.webview`，无签名白名单 |
| 平台缺口 | 检查的系统、扩展、产品、供应商、ODM 和相关 APEX 路径均未找到两个桥接库 |

实机 JAR 哈希与反编译样本一致。三星 `SystemServer` **实际保留** `hasSystemFeature("android.software.webview")` → 启动 `WebViewUpdateService` 的路径，服务类具有定义并发布 `webviewupdate` Binder 服务。功能声明必须在 PackageManager 扫描前挂载；`service.sh` 中晚挂载不足以让这条开机路径重新执行。

## GitHub Actions 构建与 Release

工作流：[.github/workflows/build-release.yml](.github/workflows/build-release.yml)。每次提交并推送到 `master` 后自动编译；`workflow_dispatch` 也可手动运行。编译成功后按照模块版本发布 **prerelease**，手动运行时可关闭发布，仅保留 Actions artifacts。

流水线依次执行：

1. 读取 `config/build-lock.json`，同步固定 AOSP tag `android-16.0.0_r1`，保存所有项目解析后的提交 manifest。
2. `lunch aosp_arm-trunk_staging-user`，用 AOSP Soong 编译 `libwebviewchromium_loader` 与 `libwebviewchromium_plat_support`。
3. 检查 ELF32/ARM、SONAME、JNI_OnLoad、DT_NEEDED、强导入符号及版本是否存在于这台手表的系统库导出快照。未通过即停止。
4. 下载固定 AOSP ARM32 独立 APK，核验 SHA-256 和 Git blob ID。不会取名称为 latest 的可变 APK。
5. 打包 KSU ZIP、源码 manifest、构建来源、ABI 报告和 SHA256SUMS，上传 Actions artifact。
6. 从 `config/build-lock.json` 的 `module_version` 取得模块版本，使用 `v<模块版本>` 作为 tag。例如当前版本对应 `v0.2.0-experimental`。
7. 发布前查询该 tag 的 Release：已存在则成功跳过发布，保留已有 tag 和附件；不存在则在本次构建的提交上自动创建 tag，再创建 Release 并上传模块 ZIP、构建报告和校验文件。版本与 ZIP 内 `module.prop` 必须一致。

无需手动打 tag。要发布下一版，更新 `module_version` 和 `module_version_code` 后提交到 `master`；同版本的新提交仍编译并保留 Actions artifact，但不会替换同版本 Release。API 认证、限流或网络错误会导致发布失败，不会当成“没有 Release”。如果只有 tag 而没有 Release，重试时仅接受指向本次构建提交的 tag，指向其它提交则停止，避免覆盖版本历史。标签推送不触发此工作流，自动创建 tag 不会递归构建。

### Runner

平台库使用 Android 私有图形/ART 接口，不能用普通 NDK 加几个头文件就宣称构建结果匹配系统。这里选择完整 AOSP 编译环境，**普通小型 `ubuntu-latest` runner 的磁盘/内存不足**。

默认匹配标签为 **`aosp`** 的 Linux x64 runner；可在运行工作流时输入已有的大型 runner 标签。建议 Ubuntu 22.04/24.04、64 GiB RAM、700 GiB SSD；脚本至少要求 32 GiB 额定 RAM、首次同步前 400 GiB 可用磁盘，已有树上重建时至少 120 GiB 可用。

在 GitHub 仓库 Settings → Actions → Runners 中添加 runner，附加 `aosp` 标签，并按 [AOSP 主机准备文档](https://source.android.com/docs/setup/start/requirements) 安装依赖。至少需要 `git`、`repo`、`python3`、`make`、`ninja`、`flock`、`curl`、`unzip`、`zip`、`gh`，以及 AOSP 要求的宿主构建库。CI 不修改 runner 的全局 Git 配置，不自动删除已有目录。

`GW7_AOSP_DIR` 可指向专用 AOSP 目录以保留源码和增量输出；默认位于 runner 临时目录。此目录须专供本项目，脚本通过文件锁防止并发使用，并拒绝带本地修改的源码树。不要在此放自己的开发改动。

构建结束的模块名为 `WearOS-Webview-0.2.0-experimental-arm32.zip`。**Release 的出现只代表源码编译和静态检查通过，并不等于实机验证通过。** 失败时可查看构建日志；有 ABI 报告时也会上传诊断 artifact。

## APK 与平台库的边界

已实际检查的 APK：

- `com.android.webview`，`134.0.6998.39` / versionCode `699803900`。
- minSdk `26`、targetSdk `35`，只有 `armeabi-v7a` 原生库。
- 独立版；没有 `uses-static-library`、Trichrome 配套依赖或必需的外部 Java 库。`androidx.window.extensions`、`android.ext.adservices` 为可选库。
- 有 `WebViewChromiumFactoryProviderForB` 与 `ForT` **类定义**，不是只有字符串。
- 元数据声明 `libwebviewchromium.so`；实际代码会调用 `System.loadLibrary("webviewchromium_plat_support")`。
- APK v2 签名经 Android SDK `apksigner` 验证通过；SHA-256 为 `e5ced414d865541f03d7944f00cf5c4fa8acb1992009f48f595f50200bda2e1f`。

这是 AOSP 旧版开发测试预编译包。Chromium 官方文档明确说明这类包不定期更新，可能有已知安全问题。适合作为恢复链路的固定测试输入，**不作为长期联网使用的更新方案**。下一步应构建和审核近期稳定版 ARM32 `system_webview_apk`，独立维护来源、签名和兼容测试；本工作流只构建两个平台桥接库，不构建 Chromium APK。

两个 `.so` 并不是 APK 内的 Chromium 引擎，而是系统桥接层。CI 从同一 Android 16 tag 构建，避免拼接其他 Android 版本的系统库。它们仍是 AOSP 构建，**不是三星同源构建**；即使符号和版本全部一致，私有 C++ 结构布局和行为也可能不同。不会替换 `libhwui`、ART、`libui` 等三星系统依赖。

## 模块结构和安装行为

```text
WearOS-Webview/
├── .github/workflows/build-release.yml
├── ci/build-platform.sh
├── config/build-lock.json
├── config/device-abi.json           # 导出符号/版本和哈希，无固件二进制
├── release/customize.sh             # CI 产物的安装脚本
├── module/                         # 本地 STAGED 模板，包含 skip_mount
├── probe/                          # 独立的无害挂载探针
├── scripts/                        # 验证、日志、禁用脚本
├── test-app/                       # 普通应用 UID 的离线 WebView 测试
├── tests/
└── tools/
```

CI 模块 ZIP 根目录：

```text
module.prop                         # id=gw7_webview_restore
customize.sh
merge-public-libraries.sh
verify.sh
firmware-fingerprint.txt
device-dependencies.sha256
payload.sha256
provenance.json
elf-audit.json
licenses/
system/etc/permissions/android.software.webview.xml
system/etc/public.libraries.txt      # 安装时从本机列表生成
system/app/GW7WebView/GW7WebView.apk
system/lib/libwebviewchromium_loader.so
system/lib/libwebviewchromium_plat_support.so
```

在 **KernelSU/ReSukiSU 管理器中**安装 CI ZIP。安装器核对型号、SDK、zygote32、固件指纹、framework/services JAR 与依赖库哈希，以及当前已审核的 Magic Mount-rs 版本。任一条件不同会中止。它不支持 Recovery ZIP 刷入、热启用或 KSU late-load 模式。安装成功后由用户决定手动重启；脚本不自动重启。

所有目录 root:root `0755`；普通文件/APK root:root `0644`；脚本 `0755`；两个库 `0644`、`u:object_r:system_lib_file:s0`，其余默认 `system_file` 标签。通过 metamodule 在开机早期挂载，不直接覆写系统分区。

没有 `sepolicy.rule`，没有 permissive 切换，也没有 Xposed/框架 Hook。出现 AVC 时先取得具体主体、客体、类与操作，再判断是否需要最小策略。挂载文件可见但 app 看不见时，核对应用/root 隐藏配置的挂载命名空间；不要用放宽 SELinux 代替排查。

安装器读取本机 `public.libraries.txt`，保留其它条目，在模块副本中确保存在唯一的 `libwebviewchromium_plat_support.so nopreload`。这是应用原生加载命名空间的可见性配置；`nopreload` 允许按需加载而不提前 preload。源列表不可读取会中止，不会拿 AOSP 列表覆盖三星列表。AOSP16 的默认 public libraries 列表也声明此桥接库；本机列表最终内容仍需安装/重启验证。

## 分阶段验证

挂载时序未通过新安装模块实测前，可先安装 `gw7-webview-probe-0.1.0.zip`：它只挂载文本哨兵，不声明功能、不装 provider。手动重启后，在手表执行一行：

```sh
su -c 'echo WV_BEGIN; sh /data/adb/modules/gw7_webview_probe/status.sh; echo WV_END'
```

检查本次 BOOT_ID、`post-mount` 阶段哨兵是否已在 PID 1 可见，`ZYGOTE`/`SYSTEM_SERVER_PID` 是否表明挂载早于 framework 启动。旧分支没有 post-mount hook 时须结合该分支启动代码或开机日志判断，不能凭 service 阶段看到文件就认定时序合格。

恢复模块手动重启后：

```sh
su -c 'echo WV_BEGIN; sh /data/adb/modules/gw7_webview_restore/verify.sh; echo WV_END'
```

预期 `pm has-feature` 为 true、`service check webviewupdate` 为 found、dumpsys 中 `com.android.webview` 是有效且已安装/启用的当前 provider。还要检查 SYSTEM 标记、ARM32 ABI、RELRO 及 provider 的原生加载日志。RELRO 文件存在本身不证明渲染成功；RELRO 缺失也应结合回退加载日志解释。

构建测试 APK（Windows 已装 SDK 的环境）：`python tools/build_test_app.py`。安装 `dist/gw7-webview-test-0.1.apk` 后，从手表图标启动，或用这一行命令：

```sh
su -c 'echo WV_BEGIN; am start -W -n local.gw7.webviewtest/.MainActivity; echo WV_END'
```

测试应用以普通应用 UID 创建 WebView，默认加载本地 HTML，检查 CSS、JavaScript、Canvas，显示 `OFFLINE_JS_CANVAS PASS`。继续测试触摸按钮、输入框/键盘、滚动，再手动点击 HTTPS 验证 `https://example.com/` 的实际页面与证书。HTTPS `onPageFinished` 不是单独的网络成功判据，必须观察内容并排除错误回调。

提取限定日志：

```sh
su -c 'echo WV_BEGIN; logcat -d -t 1200 -v brief WVTEST:I WebViewFactory:I WebViewLibraryLoader:I WebViewUpdateService:I WebViewUpdateServiceImpl2:I chromium:W linker:W AndroidRuntime:E auditd:W "*:S" | tail -n 90; echo WV_END'
```

测试页保持打开时检查普通应用进程中的真实映射：

```sh
su -c 'echo WV_BEGIN; p=$(pidof local.gw7.webviewtest); if [ -n "$p" ]; then grep -E "webviewchromium|GW7WebView|shared_relro" /proc/$p/maps | head -n 14; else echo TEST_APP_NOT_RUNNING; fi; echo WV_END'
```

真实页面、JS/Canvas 和原生映射均通过后，才能说此组合已在这台手表上通过基本测试；并不代表长期稳定性或新版 APK 兼容性已验证。

## 停用与恢复

当前已验证的是系统正常启动后可用的无线 ADB（已授权、root 可用）。`adb devices -l` 可看到 SM-L315F；以下命令在手表 shell 中执行，电脑端使用 `adb shell` 进入后同样可用：

```sh
su -c 'echo WV_BEGIN; /data/adb/ksud module disable gw7_webview_restore; for d in /data/adb/modules/gw7_webview_restore /data/adb/modules_update/gw7_webview_restore; do if [ -d "$d" ]; then touch "$d/disable" "$d/skip_mount"; fi; done; echo WV_END'
```

之后手动重启，系统镜像本身没有被修改。仅写 disable 不会安全撤销已经被进程使用的库，所以不要在运行时强行卸载框架挂载。

要同时禁用探针，可用：

```sh
su -c 'echo WV_BEGIN; for id in gw7_webview_restore gw7_webview_probe; do for base in /data/adb/modules /data/adb/modules_update; do d=$base/$id; if [ -d "$d" ]; then touch "$d/disable" "$d/skip_mount"; echo DISABLED_$id; fi; done; done; echo WV_END'
```

若启动故障期间仍能连上已授权 ADB 并获得 su，上面命令仍适用。如果无线 ADB 尚未启动或无法取得 root，则**该入口不可用**。手表没有音量减键，不能把 KSU 手机音量键安全模式当作已经可用的恢复法。

只有事先验证可挂载、解密 `/data` 且支持 root shell 的 Recovery 才能使用 `/data/adb/modules/gw7_webview_restore/disable` 这个停用标记；本机这一条件尚未验证，因此不提供假定能用的 Recovery 命令。也不把重新刷 boot 当作可靠的模块清理法：模块保存在 `/data`，同样的 root 环境可能再次挂载它。功能恢复模块安装前应先落实设备可用的离线恢复路径。

## 本地检查

```text
python -m unittest discover -s tests -v
python tools/download_candidate.py
python tools/build_modules.py
```

第二、第三条生成测试预编译 APK、本地保持关闭的 STAGED ZIP 和探针 ZIP；不会生成缺少平台库却假装完整的恢复 Release。正式 Release 必须经 `ci/build-platform.sh` 和 `tools/package_release.py`，打包器验证库哈希、审计记录及构建来源。

调研结论、来源和未解决事项见 [docs/RESEARCH.md](docs/RESEARCH.md)。

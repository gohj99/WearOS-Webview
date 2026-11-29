#!/system/bin/sh
echo WV_BEGIN
# Filter in logcat before tail so unrelated logs are not copied.
logcat -d -t 1200 -v brief WVTEST:I WebViewFactory:I WebViewLibraryLoader:I WebViewUpdateService:I WebViewUpdateServiceImpl2:I chromium:W linker:W AndroidRuntime:E auditd:W '*:S' | tail -n 90
echo WV_END

Add WebView to Wear OS.

Fix package detection during installation: use the PackageManager API instead of `pm path` / Binder ShellCommand, which failed in the manager installation environment. Prepare the checker's main Looper before creating its system context. Preserve query errors and require a successful preflight result before selecting a provider payload. Accept longer OEM classpaths and stop scanning once the required framework code is found, retaining bounded file/DEX budgets.

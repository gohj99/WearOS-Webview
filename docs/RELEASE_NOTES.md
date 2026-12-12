WearOS-Webview 0.4.0

Keep the system base provider and install the same signed APK as a system-app update in /data/app after boot. Verify the active path and system identity, retain newer same-signature updates, and preserve the working base on installation failure. Provider installation can be retried from GWH or control.sh.

Add protocol 1 for GWH: basic standalone mode retains demand loading; enhanced mode prepares native-loader preloading of the platform bridge before zygote startup. GWH can configure the staged module before its first reboot, avoiding a second reboot just to select enhanced mode. Existing mode choices survive module upgrades. No automatic reboot or change to KernelSU app unmount policies.

The enhanced path still needs watch validation with app module unmount enabled, including namespace access, JNI registration, and isolated renderer startup. A prepared enhanced boot is not reported as verified rendering.

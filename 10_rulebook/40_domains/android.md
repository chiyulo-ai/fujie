---
type: Rule
title: Android
volume: domains
status: draft
verified: {by: none, at: none}
---
# Android

## Brief
Deliver release builds with R8 on. Mirror Chinese paths to an ASCII path for building; ask the user before `subst`. A new App uses a new applicationId and coexists with the old one. Deliver only when all required tests pass; include a 1-page install guide and a fallback.

## Core
- **ad-01** Delivered APKs use release builds: R8 and shrinkResources on, debuggable off.
- **ad-02** The JDK is the jbr bundled with Android Studio; `JAVA_HOME` points to it.
- **ad-03** Gradle runs only in all-ASCII paths; if the project path has non-ASCII characters, mirror or `subst` it to an ASCII path before building.
- **ad-04** Ask the user before taking a drive letter with `subst`; release it with `subst /d` right after the build.
- **ad-05** Builds always include unit tests; produce delivery files only with 0 errors.
- **ad-06** Sign with the local debug keystore; a project with `audience: store` follows domains/public-product pb-12 instead.
- **ad-07** A new App uses a new applicationId and coexists with the old version; a released applicationId does not change.
- **ad-08** Target device model, screen, and Android version per setting `tools.android.target_device`; minSdk and targetSdk follow the project's `build.gradle.kts`.
- **ad-09** Before testing on the emulator, calibrate it to the target device's values with `adb shell wm size` and `wm density`.
- **ad-10** Screenshots of required tests go in the card's Result or the project's `docs\`.
- **ad-11** Delivery files go in the project's `output\`; file names are ASCII, without version or date.
- **ad-14** Default install method is USB debugging plus `adb install -r`; follow the project definition if it says otherwise; a project with `audience: store` follows domains/public-product pb-12.
- **ad-15** Every delivery includes a 1-page install guide `output\install-guide.md` that the user can follow on the phone to install.
- **ad-16** The install guide must cover 4 items: the path to turn off the security setting that blocks external installs, the steps to grant install permission, how coexistence with the old version looks, the fallback.
- **ad-17** Changing computers or signing keys forces the phone to uninstall and wipe App data: tell the user before installing.

## Reference
### Scope and division
- Deliver only when all required tests pass per engineering/delivery dl-13; versions are recorded in git tags and existing tags are not moved per dl-11; ask before installing on the user's phone per delivery.
- APKs, `build\`, `.gradle\`, `local.properties` stay out of git: per data/lifecycle lc-10, patterns merged into setting `common.git.untracked_patterns`.
- Rule IDs ad-12 and ad-13 are retired (merged into dl-11 and lc-10); do not reuse them.

### ad-01
- In the `release` block of `build.gradle.kts`: `isMinifyEnabled = true`, `isShrinkResources = true`; do not set `isDebuggable = true`.
- Advanced R8 settings (`android.r8.optimizedResourceShrinking`, full mode) follow the project definition.

### ad-02
- The jbr location is a machine value; write it in that machine's machine rules or settings, not in project files.

### ad-03
- Reason: the JVM decodes the classpath with the system code page (MS950); non-ASCII paths cause ClassNotFound in Gradle tests.
- Option 1: mirror the project (copy or junction) to an ASCII path and build there; copy the outputs back to the project's `output\`.
- Option 2: `subst <free drive letter>: <project path>`, build on that drive, then `subst <letter>: /d`. Ask the user first (ad-04).
- Build commands used by only 1 project go in that project's `spec.json` (per engineering/delivery).

### ad-06、ad-17
- The debug keystore is at `%USERPROFILE%\.android\debug.keystore`; a new computer means a new signature.
- If the phone already has a version signed by another computer, install fails with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`: run `adb uninstall <applicationId>` first, which wipes App data such as reading position and settings. When telling the user, state what will be lost and how to note it down first.
- For formal signing (release keystore), open a separate card; key storage follows data/secrets.

### ad-08
- The target device's current values live only in settings, not copied into the rulebook, so 2 places cannot drift. Old values <舊型號>, 450dpi, Android 14 are outdated.
- minSdk and targetSdk follow each project's `build.gradle.kts`; not written in the rulebook.

### ad-09
- The new AVD's name and parameters are registered in setting `tools.android.avd`.
- When the real device and emulator differ in density, calibrate to the real device.

### ad-10
- Required tests cover at least: each screen opens once without crashing; status bar, punch hole, and gesture bar do not cover content; the back gesture lands correctly once per level; closing and reopening returns to the same position.
- The full list of required tests goes in the project definition's Done, not in the rulebook.
- Screenshots do not go in scratch: scratch is cleared after the work and the evidence would disappear. The card's Result states the result in 1–3 lines and links to the screenshots.

### ad-11
- If an old project already has a Chinese output folder (e.g. `30_產出`), keep using it as-is until renamed.

### ad-14
- adb location: `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`.
- If the APK path contains Chinese, copy it to `%TEMP%` first, then `adb install -r`.
- `adb devices` must list 1 device with status `device`; `unauthorized` = Allow not yet tapped on the phone.

### ad-16
- Samsung One UI: Settings → Security and privacy → Auto Blocker → off (設定 → 安全性與隱私 → 自動封鎖程式 → 關閉). While on, it blocks USB commands and external APKs. It can be turned back on after install.
- Install permission: via adb it is "Developer options → USB debugging" (開發人員選項 → USB 偵錯); tapping the APK directly it is "tap APK → Settings → Allow from this source" (點 APK → 設定 → 允許此來源).
- Coexistence: describe how the old and new icons differ (e.g. 2 icons on the home screen).
- Fallback: switch back to the old version, or long-press the new icon to uninstall.

### Optional program checks
- `android-release` (ad-01): read the `release` block in the project's `app\build.gradle.kts`; missing `isMinifyEnabled = true`, missing `isShrinkResources = true`, or `isDebuggable = true` present is FAIL.
- `android-apk-name` (ad-11): `output\*.apk` file names contain only ASCII letters, digits, `-`, `_`, `.`, and match none of the patterns `v\d`, `_\d+\.\d+`, `\d{8}`, `\d{4}-\d{2}-\d{2}`; otherwise FAIL.
- `android-install-guide` (ad-15, ad-16): `output\install-guide.md` exists and contains all of 「自動封鎖程式」 or 「安全設定」, 「允許」, 「並存」, 「退路」; any missing is FAIL.
- No implementation yet; the rules are reviewed by AI.

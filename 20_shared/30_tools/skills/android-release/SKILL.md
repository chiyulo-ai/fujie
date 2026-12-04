---
type: Skill
title: Android Release
name: android-release
description: Android app 出版：ASCII 路徑建置、release 與 R8、版號遞增、必測項、aapt2 核對、SHA-256、問過才 adb 裝機、dumpsys 核版本、退路與安裝說明。
when: Android app 改版後，交付 APK 或裝到使用者手機之前。
status: draft
source: 內部卡；收斂內部卡 的建置指令與 內部卡、內部卡 的 adb 做法（盤點見 scratch 內部卡 report.md 第 13 行）；規則 `10_rulebook\40_domains\android.md`
---
# Android 出版

## 何時用
- 專案 `spec.json` 有 `android` 段，要出新版 APK 或裝機。
## 何時不用
- 只改程式還沒要交付：跑 `spec.json` 的 `commands.test` 即可。
- 要正式簽章（release keystore）：另開卡（ad-06 Reference）。

## 步驟
變數：`<P>`＝專案夾，`<G>`＝`<P>\<spec.android.gradle_root>`，`<id>`＝`spec.android.application_id`，`<name>`＝`output\` 的 APK 檔名（ASCII、不含版本與日期，ad-11）。
SDK：`$sdk="$env:LOCALAPPDATA\Android\Sdk"`；adb＝`$sdk\platform-tools\adb.exe`；aapt2＝`$sdk\build-tools\<最新版>\aapt2.exe`。
1. JDK：`$env:JAVA_HOME='C:\Program Files\Android\Android Studio\jbr'`（ad-02）。
   驗：`& "$env:JAVA_HOME\bin\java.exe" -version` 印出版本，結束碼 0。
2. ASCII 路徑（ad-03）：`<P>` 全 ASCII 就跳過。否則鏡像：`robocopy <P> 20_shared\20_work\scratch\<卡號>\build /MIR /XD build .gradle .git`，在鏡像夾建置。`subst` 要先問使用者，建完立刻 `subst <代號>: /d`（ad-04）。
   驗：robocopy 結束碼 <8；`(Get-Location).Path -match '^[\x00-\x7F]+$'` 為 True。
3. release 區塊（ad-01）：`<G>\app\build.gradle.kts` 的 `release` 有 `isMinifyEnabled = true`、`isShrinkResources = true`，沒有 `isDebuggable = true`。
   驗：`rg -n "isMinifyEnabled|isShrinkResources|isDebuggable" <G>\app\build.gradle.kts` 前 2 個為 true、第 3 個不出現或為 false。
4. 版號：`versionCode` +1；`versionName` 照專案定義。鏡像建置時改原夾再重鏡像。版本記 git tag，已有的 tag 不移（dl-11）。
   驗：`rg -n "versionCode|versionName" <G>\app\build.gradle.kts` 比上一版 versionCode 大 1。
5. 測試加建置（ad-05）：在 `<G>` 跑 `.\gradlew.bat --no-daemon test assembleRelease`；另跑 `spec.json` 的 `commands.test`。
   驗：`BUILD SUCCESSFUL`；testDebugUnitTest、testReleaseUnitTest 失敗數 0；pytest 0 failed。
6. 必測項（ad-09、ad-10）：清單在專案定義的 Done。模擬器先 `adb shell wm size 1080x2340`、`wm density <實機值>`（`tools.android.target_device`）。截圖放專案 `docs\`，不放 scratch。
   驗：`adb shell wm size` 印 `Override size: 1080x2340`；Done 每項有截圖路徑。
7. 留舊版：`output\<name>` 已存在就先複製到 `output\prev\<name>`（只留 1 份），再把 `<G>\app\build\outputs\apk\release\app-release.apk` 複製成 `output\<name>`。
   驗：`Test-Path <P>\output\prev\<name>` 為 True（首版除外）。
8. 核 APK：`& $aapt2 dump badging <P>\output\<name>`。
   驗：首行 `package: name='<id>' versionCode='<新值>' versionName='<新值>'`；沒有 `application-debuggable`。
9. 雜湊：`Get-FileHash <P>\output\<name> -Algorithm SHA256`；Hash 與大小寫進卡的 Result。
10. 安裝說明（ad-15、ad-16）：更新 `spec.android.install_guide`，寫版本與 4 項：安全設定路徑、開權限、並存、退路。
   驗：`rg -o "自動封鎖程式|允許|並存|退路" <檔> | Sort-Object -Unique` 印 4 行（`spec.android.install_guide_terms`）。
11. 確認裝置：`& $adb devices`。
   驗：恰 1 台，狀態欄 `device`；`unauthorized`＝手機上還沒按允許。
12. 裝機前先問（紅線 au-04，當次同意）：寫明版本、SHA-256、是否覆蓋資料。換電腦或換簽章會清 App 資料，先告知（ad-17）。不在場就記進 Open，改做別的。
13. 裝：路徑含中文先複製到 `$env:TEMP\<name>`；`& $adb install -r <apk>`。
   驗：印 `Success`；`& $adb shell dumpsys package <id> | Select-String versionName` 印 `versionName=<新值>`。
14. 退路：`output\prev\<name>`。裝回：`& $adb install -r -d output\prev\<name>`；不准降版（`INSTALL_FAILED_VERSION_DOWNGRADE`）時 `adb uninstall <id>` 後再 `adb install`，App 資料會清掉，先問。
   驗：dumpsys 的 versionName 等於舊版。

## 常見錯誤
- 中文路徑跑 Gradle：測試 ClassNotFound（JVM 用 MS950 解 classpath）。
- 手機上是別台電腦簽的版本：`INSTALL_FAILED_UPDATE_INCOMPATIBLE`，要先 uninstall，資料會清掉。
- 自動封鎖程式開著：擋 USB 指令與外部 APK。
- 鏡像夾建好忘了把 APK 複製回 `output\`，或改了鏡像夾的程式沒改回原夾。

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$androidSdk = "C:\Users\DELL\AppData\Local\Android\Sdk"
$apkPath = Join-Path $projectRoot "android\app\build\outputs\apk\debug\app-debug.apk"
$avdName = "Medium_Phone"
$packageName = "com.ainew.mobile"

if (-not (Test-Path $androidSdk)) {
  throw "Android SDK not found at $androidSdk"
}

if (-not (Test-Path $apkPath)) {
  throw "APK not found. Build it first with npm run build:apk"
}

$env:ANDROID_HOME = $androidSdk
$env:ANDROID_SDK_ROOT = $androidSdk
$env:Path = "$androidSdk\platform-tools;$androidSdk\emulator;$env:Path"

$devices = adb devices
if ($devices -notmatch "emulator-.*device") {
  Start-Process -FilePath (Join-Path $androidSdk "emulator\emulator.exe") -ArgumentList "-avd $avdName"

  $booted = $false
  for ($i = 0; $i -lt 120; $i++) {
    Start-Sleep -Seconds 5
    $bootState = adb shell getprop sys.boot_completed 2>$null
    if ($bootState -and $bootState.ToString().Trim() -eq "1") {
      $booted = $true
      break
    }
  }

  if (-not $booted) {
    throw "Emulator boot timeout"
  }
}

adb install -r $apkPath
adb shell monkey -p $packageName -c android.intent.category.LAUNCHER 1

Write-Host ""
Write-Host "Installed and launched:"
Write-Host $apkPath

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$androidSdk = "C:\Users\DELL\AppData\Local\Android\Sdk"
$javaHome = "C:\Program Files\Microsoft\jdk-17.0.18.8-hotspot"

if (-not (Test-Path $androidSdk)) {
  throw "Android SDK not found at $androidSdk"
}

if (-not (Test-Path $javaHome)) {
  throw "JDK 17 not found at $javaHome"
}

$env:ANDROID_HOME = $androidSdk
$env:ANDROID_SDK_ROOT = $androidSdk
$env:JAVA_HOME = $javaHome
$env:NODE_ENV = "production"
$env:Path = "$javaHome\bin;$androidSdk\platform-tools;$androidSdk\emulator;$env:Path"

Push-Location $projectRoot
try {
  npx expo prebuild -p android --no-install
  Push-Location (Join-Path $projectRoot "android")
  try {
    .\gradlew.bat assembleRelease
  } finally {
    Pop-Location
  }

  $apkPath = Join-Path $projectRoot "android\app\build\outputs\apk\release\app-release.apk"
  if (-not (Test-Path $apkPath)) {
    throw "Release APK was not generated at $apkPath"
  }

  Write-Host ""
  Write-Host "Release APK ready:"
  Write-Host $apkPath
} finally {
  Pop-Location
}

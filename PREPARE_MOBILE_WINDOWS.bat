@echo off
setlocal
cd /d "%~dp0mobile"
where flutter >nul 2>nul
if errorlevel 1 (
  echo Flutter is not installed or not available in PATH.
  echo Install Flutter SDK and reopen this window.
  pause
  exit /b 1
)
if not exist android\app\build.gradle if not exist android\app\build.gradle.kts (
  flutter create --platforms=android,ios --org com.dhamani.app .
  if errorlevel 1 goto failed
)
flutter pub get
if errorlevel 1 goto failed
echo.
echo Platform folders generated and dependencies installed.
echo Android can be built on Windows after setting the production API URL.
echo iOS archive and signing must be completed on macOS with Xcode.
pause
exit /b 0
:failed
echo Mobile preparation failed. Review the error above.
pause
exit /b 1

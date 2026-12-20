# Windows installation

## What the installer does

- Installs two executables: the printing agent and the desktop configuration app.
- Registers `GalleyOpsPrinter` as an automatic service that depends on the Windows print spooler (`Spooler`).
- Creates a printer configuration shortcut under **Galley Ops Printer** in the Start menu.
- Stores printer selections in `%PROGRAMDATA%\GalleyOpsPrinter\printer-config.json`. The service reads this file before every print job; saving changes does not require a restart.
- Lets the user choose a bill logo. Saving converts it to `%PROGRAMDATA%\GalleyOpsPrinter\bill-logo.png`; the service loads it for the next bill without a restart. Kitchen, bar, and dashboard printouts do not use this logo.
- Sends test pages through the service, so tests use the same account that handles actual orders. The test endpoint accepts connections only from the same PC.
- Provides a log viewer in the desktop app for service output, service errors, and service manager messages.

The dashboard report uses the bill printer unless `REPORT_PRINTER` is set in the service environment. Uninstalling preserves printer selections to simplify reinstallation.

## Building the installer

Run this on **Windows x64** with Python 3.12, the Python Launcher (`py`), and Inno Setup 6.3 or later installed:

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\build.ps1
```

The script installs dependencies in `build\windows\venv`, packages both programs with PyInstaller, downloads WinSW 2.13.0 with SHA-256 verification, and generates `build\windows\output\GalleyOpsPrinterSetup.exe`. To build without downloading WinSW, pass `-WinSWBinary C:\path\WinSW-x64.exe_Release`. Use `-ISCCPath` if `ISCC.exe` is neither on PATH nor in its default location.

## Installing and configuring

1. Install the thermal printers and their manufacturer-provided Windows drivers. Confirm that each printer appears in **Printers & scanners** and accepts ESC/POS commands in RAW mode.
2. Run `GalleyOpsPrinterSetup.exe` as administrator. The installer registers and starts the service.
3. In the configuration window, select the kitchen, bar, and bill printer queues. Optionally choose an image for the bill logo, then click the save button.
4. Use the test button for each role. Testing saves the current selections and asks the service to print a short text page. It does not print the logo; check the logo with a real bill. If the service account cannot access a queue, the test reports the failure.
5. Check `http://127.0.0.1:8000/health` on the PC, then send a real print request from the server over the VPN.

The service starts with Windows, including before login. The desktop window opens after installation or through its shortcut; it does not need to remain open to receive jobs. The service runs as `LocalSystem` by default. For network printers installed only in a user's profile, install the queue for the computer or configure the service to use an account with access to it.

The API listens on `0.0.0.0:8000` by default, matching manual installations. If the VPN or Windows Firewall blocks traffic from the server, allow the port only for the server's VPN IP address. The installer does not create a broad firewall rule.

Logs are stored in the `logs` directory inside the installation folder. Installer updates stop the service, replace executables, and restart it. Uninstalling stops and removes the service while preserving printer selections in `%PROGRAMDATA%`.

## Viewing logs in the desktop app

Open the configuration app and click **Ver logs** (View logs). Select service output, service errors, or service manager logs. The window refreshes every second; uncheck automatic refresh to pause it, or use the refresh button for a manual update. Scrolling up preserves your position while new messages arrive.

The viewer reads at most the last 128 KiB and displays up to 500 lines per file. It handles log rotation and reports missing files or permission errors without closing the app. It only reads local files and does not modify or clear service logs. When running from source, it looks in `driver/logs`; a manually started Uvicorn process writes to its terminal unless you redirect its output to those files.

After changing the desktop app, rebuild and install the Windows package to make the viewer available on the printer PC.

## Troubleshooting

In an administrator PowerShell terminal:

```powershell
Get-Service GalleyOpsPrinter
Get-Content 'C:\Program Files\Galley Ops Printer\logs\GalleyPrinterService.out.log' -Tail 50
```

If local printing tests work but the server cannot reach the API, check the VPN, the address configured in the backend, and the firewall rule. If a local test fails, check the queue name, paper, spooler, and the service account's printer access.

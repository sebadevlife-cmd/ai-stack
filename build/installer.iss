; ===========================================================================
;  AI-Stack - master installer (Inno Setup 6)
;  ---------------------------------------------------------------------------
;  * Requires admin (firewall rules + Program Files deployment).
;  * Deploys the PyInstaller one-dir output into C:\Program Files\AI-Stack.
;  * Creates Desktop + Start Menu shortcuts.
;  * Pre-creates the Tailscale-scoped firewall rules (as admin, idempotent)
;    BEFORE launching the app, so the dashboard never needs elevation for them.
;  * Runs the orchestrator (dashboard) as the ORIGINAL user at the end.
; ===========================================================================

#define MyAppName "AI-Stack"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "AI-Stack DevOps"
#define MyAppExeName "AI-Stack-Dashboard.exe"
; AppId: literal GUID - the doubled "{{" escapes the brace for the ISPP preprocessor.

[Setup]
AppId={{7B4A2C9E-5F18-4A6D-9E2B-3C1D8F5A0B47}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; The orchestrator configures machine-level things (winget, firewall):
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=AI-Stack-Setup-{#MyAppVersion}
#if FileExists("..\assets\icon.ico")
SetupIconFile=..\assets\icon.ico
#endif
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
CloseApplications=force

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el &Escritorio"; \
    GroupDescription: "Iconos adicionales:"
Name: "autostart"; Description: "Arrancar &AI-Stack al iniciar Windows (oculto)"; \
    GroupDescription: "Iconos adicionales:"; Flags: checkedonce

[Files]
; The PyInstaller one-dir bundle produced by build.bat / CI.
Source: "..\dist\AI-Stack-Dashboard\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; \
    Tasks: desktopicon

[Run]
; --- firewall (admin context, guarded so re-installs never duplicate rules) ---
Filename: "powershell.exe"; \
    Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""$n='AI-Stack DeepSeek Harness 3080 (Tailscale only)'; if (-not (Get-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue)) { New-NetFirewallRule -DisplayName $n -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3080 -RemoteAddress 100.64.0.0/10 -Profile Any | Out-Null }"""; \
    Flags: runhidden
Filename: "powershell.exe"; \
    Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""$n='AI-Stack Hermes 8000 (Tailscale only)'; if (-not (Get-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue)) { New-NetFirewallRule -DisplayName $n -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -RemoteAddress 100.64.0.0/10 -Profile Any | Out-Null }"""; \
    Flags: runhidden

; --- autostart at login (per-user, hidden .vbs in shell:startup) -------------
; Writes the startup scripts instantly (no full install pipeline here).
Filename: "{app}\{#MyAppExeName}"; Parameters: "--ensure-autostart"; \
    Flags: runhidden; Tasks: autostart

; --- launch the dashboard as the ORIGINAL user (not elevated) -----------------
Filename: "{app}\{#MyAppExeName}"; \
    Description: "Abrir {#MyAppName} (instala y levanta el stack local)"; \
    Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
; Remove our firewall rules on uninstall (guarded - shared names only).
Filename: "powershell.exe"; \
    Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""'AI-Stack DeepSeek Harness 3080 (Tailscale only)','AI-Stack Hermes 8000 (Tailscale only)' | ForEach-Object { Get-NetFirewallRule -DisplayName $_ -ErrorAction SilentlyContinue | Remove-NetFirewallRule }"""; \
    Flags: runhidden
; Remove the per-user autostart scripts.
Filename: "{cmd}"; \
    Parameters: "/C del /q ""%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ai-stack-startup.bat"" ""%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ai-stack-startup.vbs"""; \
    Flags: runhidden

[UninstallDelete]
; Build artifacts inside the app folder (none expected, but be thorough).
Type: filesandordirs; Name: "{app}"

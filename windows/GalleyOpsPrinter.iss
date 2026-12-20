#ifndef PackageDir
  #error Compile com /DPackageDir=<caminho da pasta package>.
#endif

[Setup]
AppId={{A29F4028-B5FB-4F4C-91AD-E2085F90F4C0}
AppName=Galley Ops - Impressoras
AppVersion=1.0.0
AppPublisher=Galley Ops
DefaultDirName={autopf}\Galley Ops Printer
DefaultGroupName=Galley Ops Printer
OutputDir={#PackageDir}\..\output
OutputBaseFilename=GalleyOpsPrinterSetup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\GalleyPrinterConfig\GalleyPrinterConfig.exe

[Dirs]
Name: "{commonappdata}\GalleyOpsPrinter"; Permissions: users-modify
Name: "{app}\logs"

[Files]
Source: "{#PackageDir}\GalleyPrinterAgent\*"; DestDir: "{app}\GalleyPrinterAgent"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackageDir}\GalleyPrinterConfig\*"; DestDir: "{app}\GalleyPrinterConfig"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackageDir}\GalleyPrinterService.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackageDir}\GalleyPrinterService.xml"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackageDir}\service-control.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackageDir}\WinSW-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\GalleyOps - Impressoras"; Filename: "{app}\GalleyPrinterConfig\GalleyPrinterConfig.exe"

[Run]
Filename: "{app}\GalleyPrinterConfig\GalleyPrinterConfig.exe"; Description: "Selecionar as impressoras agora"; Flags: postinstall nowait runasoriginaluser skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  ScriptPath: String;
begin
  if CurStep = ssInstall then begin
    ScriptPath := ExpandConstant('{app}\service-control.ps1');
    if FileExists(ScriptPath) then begin
      if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
        '-NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" stop',
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
        RaiseException('Não foi possível parar o serviço de impressão para atualizar.');
    end;
  end;
  if CurStep = ssPostInstall then begin
    ScriptPath := ExpandConstant('{app}\service-control.ps1');
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" install',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
      RaiseException('Não foi possível registrar e iniciar o serviço de impressão.');
  end;
end;

function InitializeUninstall: Boolean;
var
  ResultCode: Integer;
  ScriptPath: String;
begin
  Result := True;
  ScriptPath := ExpandConstant('{app}\service-control.ps1');
  if FileExists(ScriptPath) then begin
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" uninstall',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then begin
      MsgBox('Não foi possível remover o serviço de impressão. A desinstalação foi cancelada.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

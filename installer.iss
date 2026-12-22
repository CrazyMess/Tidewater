
#define MyAppName "Tidewater"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Tidewater"
#define MyAppExeName "tidewater.exe"

[Setup]
AppId={{A72C1F80-51E9-4D62-9A31-82C15F8B49A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}

; Install for the current Windows user
PrivilegesRequired=lowest

; Install in the user's Local AppData directory
DefaultDirName={localappdata}\Programs\Tidewater
DefaultGroupName=Tidewater

; Installer output
OutputDir=installer
OutputBaseFilename=Tidewater-Setup-{#MyAppVersion}

; General installer settings
Compression=lzma
SolidCompression=yes
WizardStyle=modern

; Notify Windows when environment variables change
ChangesEnvironment=yes

; Uninstaller settings
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
; Copy the entire PyInstaller distribution
Source: "dist\tidewater\*"; \
    DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Code]

function PathContainsEntry(PathValue, Entry: string): Boolean;
var
  Remaining, Part: string;
  P: Integer;
begin
  Result := False;
  Remaining := PathValue;

  while Remaining <> '' do
  begin
    P := Pos(';', Remaining);

    if P = 0 then
    begin
      Part := Trim(Remaining);
      Remaining := '';
    end
    else
    begin
      Part := Trim(Copy(Remaining, 1, P - 1));
      Delete(Remaining, 1, P);
    end;

    if CompareText(Part, Entry) = 0 then
    begin
      Result := True;
      Exit;
    end;
  end;
end;


procedure AddToUserPath;
var
  ExistingPath, AppPath: string;
begin
  AppPath := ExpandConstant('{app}');

  if not RegQueryStringValue(
    HKEY_CURRENT_USER,
    'Environment',
    'Path',
    ExistingPath
  ) then
    ExistingPath := '';

  if not PathContainsEntry(ExistingPath, AppPath) then
  begin
    if ExistingPath <> '' then
      ExistingPath := ExistingPath + ';';

    ExistingPath := ExistingPath + AppPath;

    RegWriteExpandStringValue(
      HKEY_CURRENT_USER,
      'Environment',
      'Path',
      ExistingPath
    );
  end;
end;


procedure RemoveFromUserPath;
var
  ExistingPath, NewPath, AppPath: string;
  Remaining, Part: string;
  P: Integer;
  Changed: Boolean;
begin
  AppPath := ExpandConstant('{app}');

  if not RegQueryStringValue(
    HKEY_CURRENT_USER,
    'Environment',
    'Path',
    ExistingPath
  ) then
    Exit;

  Remaining := ExistingPath;
  NewPath := '';
  Changed := False;

  while Remaining <> '' do
  begin
    P := Pos(';', Remaining);

    if P = 0 then
    begin
      Part := Trim(Remaining);
      Remaining := '';
    end
    else
    begin
      Part := Trim(Copy(Remaining, 1, P - 1));
      Delete(Remaining, 1, P);
    end;

    if CompareText(Part, AppPath) = 0 then
      Changed := True
    else
    begin
      if NewPath <> '' then
        NewPath := NewPath + ';';

      NewPath := NewPath + Part;
    end;
  end;

  if Changed then
  begin
    if NewPath = '' then
      RegDeleteValue(HKEY_CURRENT_USER, 'Environment', 'Path')
    else
      RegWriteExpandStringValue(
        HKEY_CURRENT_USER,
        'Environment',
        'Path',
        NewPath
      );
  end;
end;


procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    AddToUserPath;
end;


procedure CurUninstallStepChanged(
  CurUninstallStep: TUninstallStep
);
begin
  if CurUninstallStep = usUninstall then
    RemoveFromUserPath;
end;

; Bộ cài PDF-HT cho Windows (Inno Setup 6). GitHub chạy:  iscc /DVERSION=1.2 /DWORK=<thư mục dựng> /DLANG=<tệp ngôn ngữ> PDF-HT.iss
#ifndef VERSION
  #define VERSION "0.0"
#endif
#ifndef WORK
  #define WORK "..\build"
#endif

[Setup]
AppId={{14210305-A4EE-4D94-BDA6-0430E7FEDD5D}
AppName=PDF-HT
AppVersion={#VERSION}
AppVerName=PDF-HT {#VERSION}
AppPublisher=PDF-HT
DefaultDirName={autopf}\PDF-HT
DefaultGroupName=PDF-HT
DisableProgramGroupPage=yes
DisableDirPage=auto
; cài cho riêng người dùng, không cần quyền quản trị → tự cập nhật êm
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir={#WORK}
OutputBaseFilename=PDF-HT-{#VERSION}-Windows
SetupIconFile={#WORK}\PDF-HT.ico
UninstallDisplayIcon={app}\PDF-HT.exe
UninstallDisplayName=PDF-HT
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no
LicenseFile={#WORK}\giay-phep.txt

[Languages]
#ifdef LANG
Name: "vi"; MessagesFile: "{#LANG}"
#else
Name: "en"; MessagesFile: "compiler:Default.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng ngoài màn hình nền"; GroupDescription: "Thêm:"

[Files]
Source: "{#WORK}\dist\PDF-HT\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "CÁCH CÀI.txt"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; xoá thư viện của bản cũ trước khi chép bản mới (tránh lẫn tệp cũ)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\PDF-HT"; Filename: "{app}\PDF-HT.exe"
Name: "{autodesktop}\PDF-HT"; Filename: "{app}\PDF-HT.exe"; Tasks: desktopicon

[Registry]
; loại tệp PDF của PDF-HT (biểu tượng riêng + lệnh mở)
Root: HKA; Subkey: "Software\Classes\PDFHT.pdf"; ValueType: string; ValueData: "Tài liệu PDF"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\PDFHT.pdf\DefaultIcon"; ValueType: string; ValueData: "{app}\_internal\PDF-HT-tep.ico"
Root: HKA; Subkey: "Software\Classes\PDFHT.pdf\shell\open\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "PDFHT.pdf"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\Applications\PDF-HT.exe\SupportedTypes"; ValueType: string; ValueName: ".pdf"; ValueData: ""; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\PDF-HT.exe\shell\open\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" ""%1"""
; để PDF-HT hiện trong Cài đặt → Ứng dụng mặc định
Root: HKA; Subkey: "Software\PDF-HT\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "PDF-HT"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\PDF-HT\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Đọc, sửa, ghép và in PDF"
Root: HKA; Subkey: "Software\PDF-HT\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pdf"; ValueData: "PDFHT.pdf"
Root: HKA; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "PDF-HT"; ValueData: "Software\PDF-HT\Capabilities"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\PDF-HT.exe"; Description: "Mở PDF-HT"; Flags: nowait postinstall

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
Name: "chuotphai"; Description: "Thêm mục chuột phải: Ghép thành 1 PDF, Chuyển sang PDF"; GroupDescription: "Thêm:"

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

; menu chuột phải trong File Explorer (Windows 11: nằm trong "Show more options")
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Ghép thành 1 PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.ghep"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.ghep"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.ghep\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --merge ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gif\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tif\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tiff\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.heic\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.doc\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docm\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xls\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsx\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xlsm\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.csv\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ppt\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptx\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pptm\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Chuyển sang PDF bằng PDF-HT"; Tasks: chuotphai; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\PDF-HT.exe,0"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.sangpdf"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: chuotphai
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\PDFHT.sangpdf\command"; ValueType: string; ValueData: """{app}\PDF-HT.exe"" --topdf ""%1"""; Tasks: chuotphai

[Run]
Filename: "{app}\PDF-HT.exe"; Description: "Mở PDF-HT"; Flags: nowait postinstall

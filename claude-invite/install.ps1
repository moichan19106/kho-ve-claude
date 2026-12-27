param([string]$ExtensionId, [switch]$ShortcutOnly)
$ErrorActionPreference = 'Stop'
$python = (Get-Command python.exe).Source
if (-not $ShortcutOnly) {
  if (-not $ExtensionId) { $ExtensionId=Read-Host 'Chrome extension ID' }
  if ($ExtensionId -cnotmatch '^[a-p]{32}$') { throw "Invalid extension ID" }
  & $python -m pip install --target "$PSScriptRoot\.desktop-libs" --upgrade 'pywebview==6.2.1'
  if ($LASTEXITCODE -ne 0) { throw 'pywebview' }
  & $python -m pip install playwright
  if ($LASTEXITCODE -ne 0) { throw 'playwright' }
  & $python -B "$PSScriptRoot\native\setup.py" $ExtensionId
  if ($LASTEXITCODE -ne 0) { throw 'setup' }
}
$path = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Kho vé Claude.lnk'
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($path)
$link.TargetPath = Join-Path (Split-Path $python) 'pythonw.exe'
$link.Arguments = '-B "' + (Join-Path $PSScriptRoot 'native\desktop.py') + '"'
$link.WorkingDirectory = $PSScriptRoot
$link.Description = 'Kho vé Claude V3'
$icon = Join-Path $PSScriptRoot 'native\claude-pass.ico'
if (-not (Test-Path -LiteralPath $icon -PathType Leaf)) { throw "Missing icon file $icon" }
$link.IconLocation = "$icon,0"
$link.Save()
if (-not ('KhoVe.DesktopShell' -as [type])) {
  Add-Type -Namespace KhoVe -Name DesktopShell -MemberDefinition @'
    [System.Runtime.InteropServices.DllImport("shell32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
    public static extern void SHChangeNotify(int eventId, uint flags, string item, System.IntPtr unused);
'@
}
[KhoVe.DesktopShell]::SHChangeNotify(0x2000, 0x5, $path, [IntPtr]::Zero)
Write-Output $path

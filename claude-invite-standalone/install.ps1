param([switch]$WithTests, [switch]$Shortcut = $true, [switch]$ShortcutsOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath "$env:ProgramFiles\Google\Chrome\Application\chrome.exe")) {
    throw 'Google Chrome is required under Program Files.'
}
function Invoke-SetupStep {
    param([string]$Program,[string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Setup failed ($LASTEXITCODE)." }
}
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not $ShortcutsOnly -and -not (Test-Path -LiteralPath $py)) {
    Invoke-SetupStep 'python' @('-c','import sys; sys.exit(sys.version_info < (3,12))')
    Invoke-SetupStep 'python' @('-m','venv','.venv')
}
if (-not $ShortcutsOnly) {
    $packages = @('playwright==1.60.0','psutil==7.2.2','pywebview==6.2.1')
    if ($WithTests) { $packages += 'cryptography==50.0.2' }
    Invoke-SetupStep $py (@('-m','pip','install') + $packages)
    Invoke-SetupStep $py @('-m','playwright','install','chromium')
}
Invoke-SetupStep $py @('-B','-c','import sys; sys.path.insert(0,sys.argv[1]); import desktop,worker,webview; assert desktop.html()','native')
if ($Shortcut -or $ShortcutsOnly) {
    $name = 'Kho vé Claude - Trình duyệt riêng'
    $exe = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe')).FullName
    $entry = (Get-Item -LiteralPath (Join-Path $PSScriptRoot 'Kho-ve-rieng.pyw')).FullName
    $icon = (Get-Item -LiteralPath (Join-Path $PSScriptRoot 'native\claude-pass.ico')).FullName
    $command = '-B "' + $entry + '"'
    $shell = New-Object -ComObject WScript.Shell
    $explorer = New-Object -ComObject Shell.Application
    foreach ($location in 'Desktop','Programs') {
        $dir = [Environment]::GetFolderPath($location, 'Create')
        $link = Join-Path $dir ($name + '.lnk')
        if (-not (Test-Path -LiteralPath $link)) {
            # WScript converts the filename to ANSI. Let Windows move it to the Unicode name.
            $temp = Join-Path $dir ('KhoVe-' + [guid]::NewGuid().ToString('N') + '.lnk')
            $sc = $shell.CreateShortcut($temp)
            $sc.TargetPath = $exe
            $sc.Arguments = $command
            $sc.WorkingDirectory = $PSScriptRoot
            $sc.Description = 'Kho ve Claude - Trinh duyet rieng'
            $sc.IconLocation = $icon + ',0'
            $sc.Save()
            Move-Item -LiteralPath $temp -Destination $link
        }
        $check = $explorer.NameSpace($dir).ParseName($name + '.lnk').GetLink
        if ($check.Path -ne $exe -or $check.Arguments -ne $command -or $check.WorkingDirectory -ne $PSScriptRoot) {
            throw "Shortcut cannot be verified or belongs to another installation: $link"
        }
        Write-Output $link
    }
}
Write-Output 'Ready. No browser, job or profile was started.'

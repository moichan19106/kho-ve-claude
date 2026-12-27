$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
. (Join-Path $PSScriptRoot 'verdict.ps1')
. (Join-Path $PSScriptRoot 'network.ps1')
$url=[Console]::ReadLine()
if($url -cnotmatch '^https://claude\.ai/(referral|ref)/[a-zA-Z0-9_-]{6,100}$'){throw 'Unsupported link'}
$chrome=Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'
$folder=Join-Path $env:LOCALAPPDATA 'ClaudeInviteCheck\Dedicated'
$withNetwork=$url.StartsWith('https://claude.ai/referral/')
$options=@("--user-data-dir=""$folder""","--no-first-run","--no-default-browser-check","--incognito","--new-window")
$start=$url
if($withNetwork){
    # Start recording before the first request, including fast redirects to login.
    $options+="--auto-open-devtools-for-tabs"
    $start='data:text/html;charset=utf-8,'+[uri]::EscapeDataString("<title>InviteCheck</title><a rel='noreferrer' href='$url'>OpenInvite</a>")
}
$browser=Start-Process -FilePath $chrome -ArgumentList ($options+@($start)) -WindowStyle Hidden -PassThru
$step=@{}
$signal=$null
$timer=[Diagnostics.Stopwatch]::StartNew()
$win=$null
$state='window'
$old=''
$since=0
$root=[System.Windows.Automation.AutomationElement]::RootElement
$byPid=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ProcessIdProperty,$browser.Id)
$byDoc=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Document)
$controls=[System.Windows.Automation.OrCondition]::new([System.Windows.Automation.Condition[]]@(
    foreach($name in 'Text','Button','Hyperlink','Edit'){
        [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::$name)
    }
))
try {
  while($timer.Elapsed.TotalSeconds -lt 19 -and !$browser.HasExited){
    Start-Sleep -Milliseconds 300
    try{
      if(!$win){
        $win=$root.FindAll([System.Windows.Automation.TreeScope]::Children,$byPid) | Where-Object {$_.Current.ClassName -eq 'Chrome_WidgetWin_1'} | Select-Object -First 1
        if(!$win){continue}
        $state='unreadable'
      }
      $doc=$null
      $link=$null
      foreach($item in $win.FindAll([System.Windows.Automation.TreeScope]::Descendants,$byDoc)){
        if($item.Current.Name -eq 'DevTools'){
          if($withNetwork -and !$signal){
            try{$signal=Read-InviteNetwork $item ([uri]$url).Segments[-1] $step}catch{}
          }
        }elseif($withNetwork -and !$step.opened -and $item.Current.Name -eq 'InviteCheck'){
          $link=Find-InviteElement $item Hyperlink 'OpenInvite'
        }else{
          $addressPattern=$null
          if($item.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$addressPattern) -and
            $addressPattern.Current.Value -match '^(chrome-error://|https://(?:www\.)?claude\.ai/)'){$doc=$item}
        }
      }
      if($link -and !$step.opened -and ($step.filter -or $timer.Elapsed.TotalSeconds -gt 5)){
        $link.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
        $step.opened=$true
        continue
      }
      if($signal -in 'limit','challenge'){$state=$signal;break}
      if(!$doc){continue}
      $v=$null
      if(!$doc.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$v)){continue}
      $address=$v.Current.Value
      if($address -match '^chrome-error://'){$state='network';break}
      if($address -notmatch '^https://(?:www\.)?claude\.ai/'){continue}
      $path=([uri]$address).AbsolutePath
      if($path -match '^/(?:ref|referral)/([\w-]+)/?$' -and $Matches[1] -cne ([uri]$url).Segments[-1]){
        $state='changed';break
      }
      if($path -notmatch '^/(?:(?:referral|ref)(?:/[\w-]+)?/?|(?:login|signup|new|onboarding|upgrade)/?)?$'){
        $found='otherpage';$body=''
      }else{
        $names=$doc.FindAll([System.Windows.Automation.TreeScope]::Descendants,$controls) | ForEach-Object {$_.Current.Name} | Select-Object -Unique
        $body=($names -join ' ').Trim()
        if($v.Current.Value -cne $address){continue}
        $found=Get-InviteVerdict -Text ($doc.Current.Name+' '+$body) -Path $path
        if(!$body -and $found -eq 'notice'){$found='loading'}
      }
      $state=if($found -in 'challenge','limit','notice','otherpage','eligibility','duration','conflict'){$found}else{'timeout'}
      $sample=$path+'|'+$found
      if($found -in 'notice','login'){$sample+='|'+$body}
      if($old -cne $sample){$since=$timer.Elapsed.TotalSeconds;$old=$sample}
      $delay=Get-InviteDelay $found
      if($withNetwork -and !$signal -and $found -in 'dead','ok','login'){$delay=[Math]::Max([double]$delay,2.5)}
      if($timer.Elapsed.TotalSeconds-$since -ge $delay){$state=$found;break}
    }catch{
      $old=''
      if($state -notin 'challenge','limit'){$state='unreadable'}
      continue
    }
  }
}finally{
  if(!$browser.HasExited){
    if($win -and $win.Current.ProcessId -eq $browser.Id){
      try{$win.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close()}catch{}
    }
    if(!$browser.WaitForExit(2200)){$null=$browser.CloseMainWindow()}
  }
}
[Console]::WriteLine("verdict="+$state)
if($signal){[Console]::WriteLine("signal="+$signal)}

$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../native/verdict.ps1')
$cases=@{
    ok=@('Guest pass applied','Your guest pass has been successfully applied','Vé mời đã được áp dụng','Đã áp dụng vé mời','Vé đã apply','Continue with Google. Guest pass applied. 7-day free trial')
    dead=@("This referral link isn't valid",'This invite has expired','All guest passes have been claimed','This referral program has ended','This invitation has already been used','Link unvailable','Liên kết không khả dụng','Vé mời đã hết lượt','Liên kết này đã hết hạn')
    login=@('Continue with email','Continue with Google','Đăng nhập bằng email','Tiếp tục với Google')
    challenge=@('Performing security verification. Log in','Verify you are human. Guest pass applied','Just a moment…')
    limit=@('Too many requests. Sign in')
    eligibility=@('This promotion is not available for your account','Liên kết không khả dụng cho tài khoản của bạn')
    duration=@('Guest pass applied. 14-day free trial')
    notice=@('Your invite could not be applied','This link may be unavailable','Credit applied','Try Claude Pro for 7 days')
    conflict=@('Guest pass applied. Link unavailable')
    missing=@('Page not found - Claude','Không tìm thấy trang')
    network=@('ERR_CONNECTION_TIMED_OUT')
    loading=@('Claude','')
}
$n=0
foreach($case in $cases.GetEnumerator()){
    foreach($sample in $case.Value){
        $actual=Get-InviteVerdict -Text $sample -Path '/referral/TestID'
        if($actual -ne $case.Key){throw "Expected $($case.Key), got $actual for $sample"}
        $n++
    }
}
if((Get-InviteVerdict 'Page not found' '/referral/') -ne 'empty'){throw 'Empty code'}
if((Get-InviteVerdict 'Sign in' '/login') -ne 'login'){throw 'Login path'}
if((Get-InviteDelay 'notice') -ne 4.5 -or (Get-InviteDelay 'login') -ne 2.5){throw 'Delay'}
$errors=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot '../native/isolated.ps1'),[ref]$null,[ref]$errors)
if($errors){throw $errors[0]}
"PASS dedicated verifier · $n notice cases, missing code, login, stability and script syntax"

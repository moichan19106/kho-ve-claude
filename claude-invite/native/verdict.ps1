# Pure helpers. The caller sends only a verdict code out of the browser process.
function Get-InviteVerdict {
    param([string]$Text,[string]$Path)
    $s=($Text.Normalize([Text.NormalizationForm]::FormD) -replace '\p{M}','' -replace 'đ','d' -replace '\u2019',"'" -replace '\s+',' ').Trim()
    if($s -match 'too many requests|rate limit|qua nhieu yeu cau'){return 'limit'}
    if($s -match 'checking your browser|verify (?:that )?you are human|verify you are not a bot|security verification|just a moment|xac minh (?:ban la (?:con )?nguoi|bao mat)|security check|challenges\.cloudflare'){return 'challenge'}
    if($Path -match '^/(?:referral|ref)/?$'){return 'empty'}
    if($s -match '\bpage not found\b|\b404 not found\b|khong tim thay trang|trang khong ton tai'){return 'missing'}
    if($s -match '\bERR_[A-Z_]+\b|this site can.t be reached|khong the truy cap trang web nay'){return 'network'}
    if($s -match 'not eligible|not available for (?:you|your account)|isn.t available (?:to|for) you|khong du dieu kien|khong kha dung (?:cho|voi) (?:ban|tai khoan)'){return 'eligibility'}
    $dead=$s -match '\b(?:link|referral|invite|invitation|guest pass|pass|offer|trial|promotion) (?:is |has |was |has been |has already been |is currently |is now )?(?:unavailable|unvailable|not available|no longer (?:available|valid|active)|expired|invalid|already (?:used|redeemed|claimed)|fully claimed|redeemed|used up|claimed)\b' -or
        $s -match '\b(?:link|pass|invitation|invite|referral) (?:has (?:already )?been|was) (?:used|claimed|redeemed)\b|\b(?:link|pass|invitation|referral|invite) (?:isn.t|is not) (?:available|valid)\b|\b(?:invalid|expired) (?:referral |invite |invitation )?(?:link|pass|invitation)\b' -or
        $s -match '(?:no|out of) (?:more )?guest passes (?:left|available|remaining)|all (?:the )?(?:guest )?passes (?:have been |have already been |are )?(?:claimed|used|redeemed)|(?:referral program|guest pass program|promotion|trial offer) (?:has )?ended\b' -or
        $s -match '(?:lien ket(?: gioi thieu)?|duong dan|loi moi|ve moi|ve|uu dai|ma gioi thieu)(?: nay)? (?:hien |da |da duoc )?(?:khong (?:con )?(?:kha dung|hop le|san co)|het han|het luot|su dung|dung het|duoc su dung)'
    $applied=$s -match '\b(?:guest pass|pass|invite|invitation|referral|promotion|promo code|trial|offer)(?: code| link| for claude pro)? (?:has been |was |is |has already been |has successfully been |has been successfully |successfully )?applied\b|(?:ve|loi moi|uu dai|phieu|ma gioi thieu|dung thu)(?: [\w-]+){0,7} da (?:duoc )?(?:ap dung|apply)\b|da (?:duoc )?ap dung (?:ve|loi moi|uu dai|ma gioi thieu)'
    if($dead -and $applied){return 'conflict'}
    if($dead){return 'dead'}
    if($applied){
        if($s -match '\b(?:(?!7\b)\d+[ -]?(?:days?|ngay)|(?!1\b)\d+[ -]?(?:weeks?|tuan)|\d+[ -]?(?:months?|thang))\b (?:free |pro )?(?:trial|dung thu)'){return 'duration'}
        return 'ok'
    }
    if($s -match '\b(?:sign in|log in|login|dang nhap|continue with (?:google|email)|tiep tuc voi (?:google|email))\b' -and
       ($Path -match '^/(?:login|signup)/?$' -or $s -match 'email|continue with google|tiep tuc voi google')){return 'login'}
    if(!$s -or $s -match '^(?:claude|loading|dang tai|about:blank)[\s.…]*$'){return 'loading'}
    return 'notice'
}

function Get-InviteDelay {
    param([string]$Code)
    switch($Code) {
        'limit' {return 0}
        'challenge' {return 5}
        'login' {return 2.5}
        'notice' {return 4.5}
        'loading' {return 13}
        'otherpage' {return 4.5}
        default {return 0.3}
    }
}

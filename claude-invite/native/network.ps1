# UI Automation is restricted to the new, dedicated Chrome window. Never
# select Headers, copy text, or send the URL / response to another process.
function Find-InviteElement($Parent,[string]$Kind,[string]$Name) {
    $condition=[System.Windows.Automation.AndCondition]::new(
        [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::$Kind),
        [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty,$Name))
    $Parent.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$condition)
}

function ConvertTo-InviteSignal([string]$Json,[string]$Code) {
    if($Json.Trim() -ceq 'null'){return 'noRecord'}
    if(!$Json.Trim().StartsWith('{') -or $Json.Length -gt 8192){return}
    try{$data=ConvertFrom-Json -InputObject $Json -ErrorAction Stop}catch{return}
    if($data.is_valid -isnot [bool]){return}
    if($data.code -cne $Code){return 'conflict'}
    if($data.campaign -ceq 'claude_invite_contest'){return 'contest'}
    if($data.campaign -cnotin 'claude_code_guest_pass','claude_code_guest_pass_a47c'){return 'otherCampaign'}
    if($data.is_valid){return 'guestValid'}
    return 'guestInvalid'
}

function Read-InviteNetwork($Dev,[string]$Code,$Step) {
    $scope=[System.Windows.Automation.TreeScope]::Descendants
    if(!$Step.network){
        $tab=Find-InviteElement $Dev TabItem 'Network'
        if(!$tab){return}
        $tab.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
        $Step.network=$true
    }
    if(!$Step.filter){
        $keep=Find-InviteElement $Dev CheckBox 'Keep log'
        if($keep){
            $toggle=$keep.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
            if($toggle.Current.ToggleState.ToString() -eq 'Off'){$toggle.Toggle()}
        }
        $fetch=Find-InviteElement $Dev ListItem 'Fetch/XHR'
        if(!$fetch){return}
        $fetch.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
        $Step.filter=$true
    }
    if(!$Step.request){
        if(!$Step.opened){return}
        $entry=Find-InviteElement $Dev DataItem ('Fetch '+$Code)
        # DevTools inserts "request failed" between the type and the file
        # name for HTTP errors, even when the response contains valid JSON.
        if(!$entry){$entry=Find-InviteElement $Dev DataItem ('Fetch request failed '+$Code)}
        if(!$entry){return}
        $http=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetNextSibling($entry).Current.Name
        if($http -eq '429'){return 'limit'}
        if($http -in '403','401'){return 'challenge'}
        if($http -ne '200'){return}
        $entry.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
        $Step.request=$true
    }
    $response=Find-InviteElement $Dev TabItem 'Response'
    if(!$response){return}
    $pattern=$response.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)
    if(!$pattern.Current.IsSelected){$pattern.Select();return}
    $editor=Find-InviteElement $Dev Edit 'Code editor'
    if(!$editor){return}
    $text=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Text)
    $json=($editor.FindAll($scope,$text) | ForEach-Object {$_.Current.Name}) -join ''
    ConvertTo-InviteSignal $json $Code
}

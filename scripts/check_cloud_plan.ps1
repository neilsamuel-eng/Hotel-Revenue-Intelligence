
param(
    [Parameter(Mandatory)][string]$PersonalConfig,
    [Parameter(Mandatory)][string]$ExpectedAccount,
    [Parameter(Mandatory)][string]$ExpectedBillingName,
    [Parameter(Mandatory)][ValidatePattern('^hotel-revenue-[a-z0-9-]{2,15}$')][string]$NewProject
)
$ErrorActionPreference='Stop'
$env:CLOUDSDK_CONFIG=(Resolve-Path -LiteralPath $PersonalConfig).Path
$env:GOOGLE_APPLICATION_CREDENTIALS=Join-Path $env:CLOUDSDK_CONFIG 'application_default_credentials.json'
if (-not (Test-Path -LiteralPath $env:GOOGLE_APPLICATION_CREDENTIALS -PathType Leaf)) { throw 'Isolated personal ADC is missing.' }
foreach ($name in @('CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE','CLOUDSDK_AUTH_ACCESS_TOKEN','CLOUDSDK_CORE_ACCOUNT','CLOUDSDK_CORE_PROJECT','GOOGLE_OAUTH_ACCESS_TOKEN','GOOGLE_CREDENTIALS','GOOGLE_CLOUD_KEYFILE_JSON','GCLOUD_KEYFILE_JSON','GOOGLE_IMPERSONATE_SERVICE_ACCOUNT','CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT')) {
    if (Test-Path "Env:$name") { Remove-Item -LiteralPath "Env:$name" }
}
$active=(& gcloud.cmd auth list --filter='status:ACTIVE' --format='value(account)' 2>$null)
if ($LASTEXITCODE -ne 0 -or $active -ne $ExpectedAccount) { throw 'Personal CLI account mismatch.' }
$access=(& gcloud.cmd auth application-default print-access-token --quiet 2>$null)
if ($LASTEXITCODE -ne 0 -or -not $access) { throw 'Personal ADC token refresh failed.' }
try {
    try { $claims=Invoke-RestMethod -Uri 'https://openidconnect.googleapis.com/v1/userinfo' -Headers @{Authorization="Bearer $access"} -TimeoutSec 15 }
    catch { $http=[int]$_.Exception.Response.StatusCode; throw "Personal ADC UserInfo returned HTTP $http." }
    if ($claims.email -ne $ExpectedAccount -or -not $claims.email_verified) { throw 'ADC personal email is unverified.' }
} finally { Remove-Variable -Name access -ErrorAction SilentlyContinue }
$project=(& gcloud.cmd projects list --filter="projectId=$NewProject" --format='value(projectId)' --limit=1 --account=$ExpectedAccount 2>$null)
if ($LASTEXITCODE -ne 0 -or $project) { throw 'New project isolation check failed or ID is already accessible.' }
if ($ExpectedBillingName -notmatch '^[a-zA-Z0-9 ]+$') { throw 'Unexpected billing display name format.' }
$prefix=$ExpectedBillingName.Split(' ')[0]
$description=(& gcloud.cmd billing accounts list "--filter=displayName:$prefix" --account=$ExpectedAccount --format=json 2>$null)
if ($LASTEXITCODE -ne 0 -or -not $description) { throw 'Named personal billing account query is unavailable.' }
$matches=@(($description | Out-String | ConvertFrom-Json) | Where-Object {$_.displayName -eq $ExpectedBillingName})
if ($matches.Count -ne 1 -or -not $matches[0].open) { throw 'Named personal billing account is missing, ambiguous or closed.' }
$billingId=$matches[0].name.Split('/')[-1]
$receipt=[ordered]@{cli_personal_identity_verified=$true;adc_personal_identity_verified=$true;project_id=$NewProject;
   accessible_existing_target_project=$false;personal_billing_name_verified=$true;billing_open=$true;read_only=$true}
[IO.File]::WriteAllText("$PWD/data/local/cloud-preflight.json",($receipt | ConvertTo-Json))
Write-Output 'Personal CLI, ADC, named active billing and isolated new project verified.'
$env:TF_VAR_project_id=$NewProject
$env:TF_VAR_billing_account=$billingId
if (Test-Path data/local/hotel-terraform.rc) { $env:TF_CLI_CONFIG_FILE="$PWD/data/local/hotel-terraform.rc" }
& terraform '-chdir=infra/terraform' 'plan' '-refresh=false' '-input=false' '-no-color' '-out=../../data/local/hotel-workbench.tfplan' *> data/local/hotel-terraform-plan.log
$result=$LASTEXITCODE
Get-Content data/local/hotel-terraform-plan.log | Select-String 'Plan:|Error:|Saved the plan' | Select-Object -Last 12
exit $result
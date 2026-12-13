# Deploy retry wrapper (network flakiness only).
# Why: deploy-cli.ps1 sets $ErrorActionPreference = "Stop"; a transient
# "wsarecv: An existing connection was forcibly closed" from the Aliyun ECS API
# becomes a terminating error and kills the whole run (hit 3x during MB32').
# ASCII-only on purpose: PowerShell 5.1 reads BOM-less .ps1 as ANSI, so a
# UTF-8 Chinese message would be mojibake and can even break parsing.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot   # repo root: deploy\_retry.ps1 -> repo
Set-Location $root
$ok = $false
for ($i = 1; $i -le 6; $i++) {
  Write-Host ("=== try $i " + (Get-Date -Format 'HH:mm:ss') + " ===")
  $log = Join-Path $root ('.tmp_deploy_retry_' + $i + '.log')
  $code = 0
  $threw = $false
  try {
    & (Join-Path $root 'deploy\deploy-cli.ps1') -SkipBuild *>&1 | Tee-Object -FilePath $log
    $code = $LASTEXITCODE
  } catch {
    $threw = $true
    ('EXCEPTION: ' + $_) | Add-Content -Path $log
  }
  if ((-not $threw) -and ($code -eq 0)) {
    Write-Host "SUCCESS on try $i"
    $ok = $true
    break
  }
  Write-Host ("try $i failed (threw=$threw code=$code), retry in 20s")
  Start-Sleep -Seconds 20
}
if (-not $ok) { Write-Host 'ALL TRIES FAILED'; exit 1 }

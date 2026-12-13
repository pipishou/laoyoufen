$log = "D:\项目\REA\REA\重构\老友粉店\.tmp_push_retry.log"
for ($i = 1; $i -le 20; $i++) {
  $t = Get-Date -Format 'HH:mm:ss'
  $out = git -c http.version=HTTP/1.1 -c http.postBuffer=524288000 push origin main 2>&1 | Out-String
  Add-Content -Path $log -Value "=== try $i $t"
  Add-Content -Path $log -Value $out.Trim()
  if ($out -match 'main -> main' -or $out -match 'Everything up-to-date') { Add-Content -Path $log -Value "DONE"; break }
  Start-Sleep -Seconds 45
}

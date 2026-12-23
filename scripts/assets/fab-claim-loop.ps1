# Run fab_claim_all.py until a run ends with no failures, resuming after errors (PowerShell 7).
# Stops early when Epic or Fab rejects the stored login (run epic_login.py login again).
# Usage: pwsh -NoProfile -ExecutionPolicy Bypass -File fab-claim-loop.ps1
# Log: ~/.bc-archviz/fab-claim/claim-run.log
$python = Join-Path $env:LOCALAPPDATA 'BlenderMCP\venv\Scripts\python.exe'
$claim_script = Join-Path $PSScriptRoot 'fab_claim_all.py'
$log_folder = Join-Path $HOME '.bc-archviz\fab-claim'
$log = Join-Path $log_folder 'claim-run.log'
$max_attempts = 20
$retry_wait_s = 120

New-Item -ItemType Directory -Force $log_folder | Out-Null
for ($attempt = 1; $attempt -le $max_attempts; $attempt++) {
    Add-Content $log "=== attempt $attempt, $(Get-Date -Format s)"
    & $python -B $claim_script 2>&1 | Tee-Object -FilePath $log -Append
    if ($LASTEXITCODE -eq 0) { Add-Content $log '=== finished: no failures'; break }
    if ((Get-Content $log -Tail 5) -match 'Access rejected|declined the stored login|No Epic login') {
        Add-Content $log '=== stopped: sign in again with epic_login.py login'; break
    }
    Write-Host "Run ended with exit code $LASTEXITCODE; resuming in $retry_wait_s s."
    Start-Sleep -Seconds $retry_wait_s
}

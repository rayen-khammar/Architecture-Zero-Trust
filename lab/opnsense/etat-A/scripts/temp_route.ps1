# Temporary route for the ping proof (STEP 2), run elevated.
# Adds 192.168.100.0/24 via the firewall LAN address (non-persistent: no -p),
# waits until scripts\.route_done appears (or 10 min max), then deletes it.
param([int]$MaxSeconds = 600)
$log  = 'C:\P2-etatA\backup\logs\temp_route.log'
$flag = 'C:\P2-etatA\scripts\.route_done'
function Write-Log($m) { "$(Get-Date -Format s)  $m" | Out-File -FilePath $log -Append -Encoding utf8 }

Remove-Item $flag -ErrorAction SilentlyContinue
try {
    Write-Log 'route add 192.168.100.0 mask 255.255.255.0 10.0.20.1'
    route add 192.168.100.0 mask 255.255.255.0 10.0.20.1 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
    $deadline = (Get-Date).AddSeconds($MaxSeconds)
    while (-not (Test-Path $flag) -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 2 }
}
finally {
    Write-Log 'route delete 192.168.100.0'
    route delete 192.168.100.0 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
    Remove-Item $flag -ErrorAction SilentlyContinue
    Write-Log 'done'
}

# Used by the installer and the uninstaller, which both run as administrator.
# Closes RGB Hub and OpenRGB so that their files can be replaced or removed.
# -Uninstall also removes the scheduled task that starts RGB Hub with Windows.
param([switch]$Uninstall)

# Only Windows' own modules: a module in the user's folder would run as administrator
$env:PSModulePath = "$PSHOME\Modules"

# RGB Hub goes first: it would start OpenRGB again
foreach ($name in 'RGB Hub', 'OpenRGB') {
    Stop-Process -Name $name -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
}
if ($Uninstall -and (Get-ScheduledTask -TaskName 'RGB Hub' -ErrorAction SilentlyContinue)) {
    Unregister-ScheduledTask -TaskName 'RGB Hub' -Confirm:$false
}

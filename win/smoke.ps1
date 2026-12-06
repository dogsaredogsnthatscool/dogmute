# Installs dist\DogMute-Setup.exe silently, runs it like a sign-in start would, checks the installed app works
# (page, engine restart, the sound helper hearing this PC), then uninstalls. The GitHub workflow runs it.
$ErrorActionPreference = "Stop"
# This runner is elevated, so Hugging Face would link its model files; a normal PC can't make links and gets plain
# copies instead. Test what people get.
$env:HF_HUB_DISABLE_SYMLINKS = "1"
$app = "$env:LOCALAPPDATA\Programs\DogMute"
$api = "http://127.0.0.1:8853/api"
function Wait-For($what, $secs, [scriptblock]$ok) {
    for ($i = 0; $i -lt $secs; $i++) {
        try { $s = Invoke-RestMethod "$api/state" -TimeoutSec 5; if (& $ok $s) { Write-Host "ok: $what"; return $s } } catch {}
        Start-Sleep 1
    }
    throw "timed out: $what (last: $($s | ConvertTo-Json -Depth 2 -Compress))"
}
function Post($path, $body) {
    Invoke-RestMethod -Method Post "$api/$path" -ContentType "application/json" -Body ($body | ConvertTo-Json -Compress)
}
try {
    # a silent install starts DogMute itself (like a self-update does), and Start-Process -Wait would wait for it too:
    # wait for the installer alone
    $setup = Start-Process dist\DogMute-Setup.exe -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=setup.log" -PassThru
    $setup.WaitForExit()
    if ($setup.ExitCode -ne 0) { throw "setup failed: exit $($setup.ExitCode)" }
    if (-not (Test-Path "$app\DogMute.exe")) { throw "not installed" }
    if (-not (Test-Path "$app\_internal\bin\dogmute-listen.exe")) { throw "the sound helper wasn't installed" }
    $run = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run").DogMute
    if ($run -notlike "*DogMute.exe*--background") { throw "no sign-in start: $run" }
    Write-Host "ok: installed, starts at sign-in ($run)"

    Start-Process "$app\DogMute.exe" -ArgumentList "--background"
    $s = Wait-For "the page is up" 120 { param($s) $s.platform -eq "windows" }
    $n = @(Get-Process DogMute).Count
    if ($n -lt 2) { throw "expected the tray and the engine, found $n DogMute processes" }
    Write-Host "ok: tray + engine running"
    Wait-For "speech model loaded" 900 { param($s) $s.stt -like "ready*" } | Out-Null

    # the speech model's file gone bad: DogMute has to get over it on its own, and say what it did in its log.
    # Cut off (a broken download): it downloads the model again. Held by another program (antivirus does this, and
    # ctranslate2 then says "Unable to open file 'model.bin'"): it keeps a copy in its own folder.
    $log = "$env:LOCALAPPDATA\DogMute\dogmute.log"
    $bin = (Get-ChildItem "$env:USERPROFILE\.cache\huggingface\hub\models--Systran--faster-whisper-small.en\snapshots\*\model.bin").FullName
    function Restart-Engine {
        Post "restart" @{} | Out-Null
        Start-Sleep 3
        Wait-For "the engine is back" 120 { param($s) $s.platform -eq "windows" } | Out-Null
    }
    [IO.File]::WriteAllText($bin, "cut")
    Restart-Engine
    Wait-For "a cut-off model file is downloaded again" 900 { param($s) $s.stt -like "ready*" } | Out-Null
    if (-not (Select-String -Path $log -Pattern "is only 3 bytes" -Quiet)) { throw "the log doesn't say the model file was cut off" }
    $held = [IO.File]::Open($bin, "Open", "Read", "None")
    try {
        Restart-Engine
        Wait-For "a held model file is worked around" 900 { param($s) $s.stt -like "ready*" } | Out-Null
    } finally { $held.Close() }
    if (-not (Select-String -Path $log -Pattern "keeping a copy in" -Quiet)) { throw "the log doesn't say the model moved to DogMute's own folder" }
    if (-not (Test-Path "$env:LOCALAPPDATA\DogMute\models\small.en\model.bin")) { throw "no copy of the model in DogMute's own folder" }
    Remove-Item "$env:LOCALAPPDATA\DogMute\models" -Recurse -Force   # back to the shared copy for the rest of the checks

    Post "config" @{ path = "audio.target"; value = "all" } | Out-Null
    Wait-For "hearing every app's sound" 60 { param($s) $s.audio -eq "listening" } | Out-Null

    # the killfeed camera: this machine has no webcam, so it gets as far as looking for one (OpenCV and the virtual
    # camera library load inside the installed app)
    Post "config" @{ path = "camera.enabled"; value = $true } | Out-Null
    Post "camera/test" @{ name = "Test" } | Out-Null
    Wait-For "the killfeed camera looks for a webcam" 60 { param($s) $s.camera -eq "no webcam found" } | Out-Null

    $engine = (Get-CimInstance Win32_Process -Filter "Name = 'DogMute.exe'" | Where-Object CommandLine -like "*--engine*").ProcessId
    Post "restart" @{} | Out-Null
    Start-Sleep 3
    Wait-For "the tray started the engine again" 120 { param($s) $s.platform -eq "windows" } | Out-Null
    $again = (Get-CimInstance Win32_Process -Filter "Name = 'DogMute.exe'" | Where-Object CommandLine -like "*--engine*").ProcessId
    if ($again -eq $engine) { throw "the engine didn't restart" }

    # a second start only shows the running one
    Start-Process "$app\DogMute.exe" -ArgumentList "--background" -Wait
    $n = @(Get-Process DogMute).Count
    if ($n -ne 2) { throw "a second DogMute started ($n processes)" }
    Write-Host "ok: one DogMute at a time"
} finally {
    Write-Host "---- dogmute.log"; Get-Content "$env:LOCALAPPDATA\DogMute\dogmute.log" -Tail 40 -ErrorAction SilentlyContinue
    Write-Host "---- tray.log"; Get-Content "$env:LOCALAPPDATA\DogMute\tray.log" -Tail 20 -ErrorAction SilentlyContinue
}
Start-Process "$app\unins000.exe" -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES" -Wait
Start-Sleep 3
if (Test-Path "$app\DogMute.exe") { throw "uninstall left DogMute.exe" }
if (Get-Process DogMute -ErrorAction SilentlyContinue) { throw "uninstall left DogMute running" }
if ((Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run").DogMute) { throw "uninstall left the sign-in start" }
Write-Host "ok: uninstalled cleanly"

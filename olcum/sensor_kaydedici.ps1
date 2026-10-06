# Yönetici yetkisiyle çalışır (PawnIO sürücüsü): işlemci/anakart sensörlerini saniyede bir okur.
#   -Son    : son okuma bu dosyaya yazılır (üzerine; SENTINEL sistem paneli okur, dosya büyümez)
#   -Cikti  : her okuma bu dosyaya satır olarak eklenir (ölçüm geçmişi; model_olc.py okur)
#   -Dur    : bu dosya oluşturulunca durur
# SENTINEL bunu "SENTINEL Sensor" zamanlanmış göreviyle başlatır (sistem.py); ölçümde elle başlatılır (DURUM.md).
param([string]$Cikti = "", [string]$Son = "", [Parameter(Mandatory)][string]$Dur)
$ErrorActionPreference = "Stop"
$gunluk = if ($Cikti) { "$Cikti.hata.txt" } else { "$Son.hata.txt" }
try {
    [Reflection.Assembly]::LoadFrom("$PSScriptRoot\lhm\LibreHardwareMonitorLib.dll") | Out-Null
    $c = New-Object LibreHardwareMonitor.Hardware.Computer
    $c.IsCpuEnabled = $true
    $c.IsMotherboardEnabled = $true
    $c.IsControllerEnabled = $true
    $c.Open()
    $turler = @("Temperature", "Power", "Fan", "Clock", "Load")
    while (-not (Test-Path $Dur)) {
        $o = [ordered]@{ t = [DateTimeOffset]::Now.ToUnixTimeMilliseconds() / 1000 }
        $donanim = @()
        foreach ($h in $c.Hardware) { $donanim += $h; $donanim += $h.SubHardware }
        foreach ($h in $donanim) {
            $h.Update()
            foreach ($s in $h.Sensors) {
                if ($turler -contains [string]$s.SensorType -and $null -ne $s.Value) {
                    $o["$($h.HardwareType)|$($s.SensorType)|$($s.Name)"] = [math]::Round([double]$s.Value, 1)
                }
            }
        }
        $satir = ($o | ConvertTo-Json -Compress)
        if ($Cikti) { [IO.File]::AppendAllText($Cikti, $satir + "`n", [Text.Encoding]::UTF8) }
        if ($Son) {
            [IO.File]::WriteAllText("$Son.tmp", $satir, [Text.Encoding]::UTF8)
            Move-Item -Force "$Son.tmp" $Son
        }
        Start-Sleep -Milliseconds 1000
    }
    $c.Close()
} catch {
    [IO.File]::AppendAllText($gunluk, "$($_ | Out-String)`n", [Text.Encoding]::UTF8)
}

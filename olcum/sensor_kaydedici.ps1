# Yönetici yetkisiyle çalışır (PawnIO sürücüsü): işlemci/anakart sensörlerini saniyede bir JSON satırı olarak yazar.
# Durdurmak için -Dur ile verilen dosyayı oluştur. model_olc.py bu dosyanın son satırını okur.
param([Parameter(Mandatory)][string]$Cikti, [Parameter(Mandatory)][string]$Dur)
$ErrorActionPreference = "Stop"
$gunluk = "$Cikti.hata.txt"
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
        [IO.File]::AppendAllText($Cikti, ($o | ConvertTo-Json -Compress) + "`n", [Text.Encoding]::UTF8)
        Start-Sleep -Milliseconds 1000
    }
    $c.Close()
} catch {
    [IO.File]::AppendAllText($gunluk, "$($_ | Out-String)`n", [Text.Encoding]::UTF8)
}

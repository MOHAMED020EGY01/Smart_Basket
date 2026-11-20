<#
.SYNOPSIS
    Smart Cart AI System Unified CLI & Launcher.
.DESCRIPTION
    Single control script to flash firmware (CAM & MAIN) and run ServerV3 (Production or Test).
.PARAMETER Action
    flash-cam   : Flashes firmware_cam to ESP32-CAM (AI-Thinker).
    flash-main  : Flashes firmware_main to ESP32-WROOM.
    run-prod    : Starts ServerV3 in Real Production Mode (YOLO26 + Hardware).
    run-test    : Starts ServerV3 in Diagnostic & Simulation Mode (no hardware).
.PARAMETER Port
    Optional COM port (e.g. COM3). Auto-detected if omitted.
.EXAMPLE
    .\manage.ps1 -Action flash-cam -Port COM3
    .\manage.ps1 -Action flash-main
    .\manage.ps1 -Action run-prod
    .\manage.ps1 -Action run-test
#>

param(
    [Parameter(Position=0)]
    [ValidateSet("flash-cam", "flash-main", "run-prod", "run-test", "help")]
    [string]$Action = "help",
    [Parameter(Position=1)]
    [string]$Port = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

function Resolve-Pio {
    if (Get-Command pio -ErrorAction SilentlyContinue) { return "pio" }
    $pioHome = "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe"
    if (Test-Path $pioHome) { return "& `"$pioHome`"" }
    return "py -3.12 -m platformio"
}

function Invoke-PioFlash([string]$firmwareDir, [string]$comPort) {
    Set-Location "$ProjectRoot\$firmwareDir"
    $envName = if ($firmwareDir -eq "firmware_cam") { "esp32cam" } else { "esp32dev" }
    $uploadArgs = @("run", "-e", $envName, "--target", "upload")
    if ($comPort) { $uploadArgs += @("--upload-port", $comPort) }
    
    py -3.12 -m platformio @uploadArgs
    Set-Location $ProjectRoot
}

function Show-Help {
    Write-Host "`n========================================================" -ForegroundColor Cyan
    Write-Host "   Smart Cart AI Recycling System - Master Launcher     " -ForegroundColor Yellow
    Write-Host "========================================================" -ForegroundColor Cyan
    Write-Host "Usage: .\manage.ps1 -Action <command> [-Port COMx]`n"
    Write-Host "Firmware Commands:" -ForegroundColor Green
    Write-Host "  flash-cam   : Build & flash ESP32-CAM (GPIO0 to GND before plug)"
    Write-Host "  flash-main  : Build & flash ESP32-WROOM (Standard Auto-Reset)"
    Write-Host "  Optional    : -Port COM3 (specify COM port if multiple devices)`n"
    Write-Host "Server Run Commands:" -ForegroundColor Green
    Write-Host "  run-prod    : Launch ServerV3 in Production Mode (YOLO26 + Hardware)"
    Write-Host "  run-test    : Launch ServerV3 in Test / Simulator Mode"
    Write-Host "========================================================`n"
}

switch ($Action) {
    "flash-cam" {
        Write-Host "`n[FLASH] ESP32-CAM Flashing Instructions:" -ForegroundColor Cyan
        Write-Host " 1. Connect GPIO0 to GND (Flash Mode)." -ForegroundColor Yellow
        Write-Host " 2. Connect FTDI / USB-TTL adapter (VCC=5V, GND, TX->U0R, RX->U0T)." -ForegroundColor Yellow
        Write-Host " 3. Press the RST button on ESP32-CAM." -ForegroundColor Yellow
        Write-Host " 4. Flashing firmware_cam now..." -ForegroundColor Green
        Invoke-PioFlash "firmware_cam" $Port
        Write-Host "`n[DONE] ESP32-CAM flashed! Disconnect GPIO0 from GND and press RST." -ForegroundColor Green
    }

    "flash-main" {
        Write-Host "`n[FLASH] ESP32-WROOM Flashing Instructions:" -ForegroundColor Cyan
        Write-Host " 1. Connect ESP32-WROOM via Micro-USB." -ForegroundColor Yellow
        Write-Host " 2. Flashing firmware_main now..." -ForegroundColor Green
        Invoke-PioFlash "firmware_main" $Port
        Write-Host "`n[DONE] ESP32-WROOM flashed successfully!" -ForegroundColor Green
    }

    "run-prod" {
        Write-Host "`n[RUN] Starting ServerV3 in PRODUCTION Mode..." -ForegroundColor Green
        Write-Host "Dashboard: http://localhost:8000/dashboard | Scan: /scan" -ForegroundColor Yellow
        $env:TEST_SIM = "0"; $env:MOCK = "0"
        Set-Location "$ProjectRoot\ServerV3"
        py -3.12 main.py
    }

    "run-test" {
        Write-Host "`n[RUN] Starting ServerV3 in TEST Mode..." -ForegroundColor Magenta
        Write-Host "Dashboard: http://localhost:8000/dashboard | Test: /test" -ForegroundColor Yellow
        $env:TEST_SIM = "1"; $env:MOCK = "1"
        Set-Location "$ProjectRoot\ServerV3"
        py -3.12 main.py
    }

    default { Show-Help }
}

<#
.SYNOPSIS
    Smart Cart AI System Unified CLI & Launcher.
.DESCRIPTION
    Single control script to manage firmware (WROOM & CAM), React Web Dashboard,
    and ServerV3 (Production, Test & Simulation modes).
.PARAMETER Action
    flash-cam    : Flashes firmware_cam to ESP32-CAM (AI-Thinker).
    flash-main   : Flashes firmware_main to ESP32-WROOM.
    build-web    : Builds the React Web Dashboard (npm run build).
    dev-web      : Starts Vite development server for the Web Dashboard.
    run-prod     : Starts ServerV3 in Real Production Mode (YOLO + Real Hardware).
    run-test     : Starts ServerV3 in Diagnostic & Simulation Mode (no hardware).
    seed-demo    : Seeds demo fleet data into the database.
    monitor      : Opens Serial Monitor at 115200 baud.
    ports        : Lists all available COM ports.
    clean        : Cleans PlatformIO and Web build artifacts.
    help         : Displays this help menu.
.PARAMETER Port
    Optional COM port (e.g. COM3, COM8). Auto-detected by PlatformIO if omitted.
.EXAMPLE
    .\manage.ps1 flash-cam COM3
    .\manage.ps1 flash-main COM8
    .\manage.ps1 build-web
    .\manage.ps1 run-prod
    .\manage.ps1 run-test
    .\manage.ps1 monitor COM8
    .\manage.ps1 ports
#>

param(
    [Parameter(Position=0)]
    [ValidateSet("flash-cam", "flash-main", "build-web", "dev-web", "run-prod", "run-test", "seed-demo", "monitor", "ports", "clean", "help")]
    [string]$Action = "help",

    [Parameter(Position=1)]
    [string]$Port = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

# ── Helper: Resolve Python ───────────────────────────────────────────────────
function Get-PythonCmd {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return @("py", "-3.12")
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return @("python")
    }
    throw "Python was not found in PATH. Please install Python 3.12+."
}

# ── Helper: Invoke PlatformIO reliably ───────────────────────────────────────
function Invoke-Pio([string[]]$PioArgs) {
    if (Get-Command pio -ErrorAction SilentlyContinue) {
        & pio @PioArgs
    } elseif (Test-Path "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe") {
        & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" @PioArgs
    } else {
        $py = Get-PythonCmd
        if ($py.Count -gt 1) {
            & $py[0] $py[1] -m platformio @PioArgs
        } else {
            & $py[0] -m platformio @PioArgs
        }
    }
}

# ── Helper: Flash Firmware ───────────────────────────────────────────────────
function Invoke-PioFlash([string]$firmwareDir, [string]$comPort) {
    Set-Location "$ProjectRoot\$firmwareDir"
    $envName = if ($firmwareDir -eq "firmware_cam") { "esp32cam" } else { "esp32dev" }
    $uploadArgs = @("run", "-e", $envName, "--target", "upload")
    if ($comPort) { $uploadArgs += @("--upload-port", $comPort) }

    Invoke-Pio $uploadArgs
    Set-Location $ProjectRoot
}

# ── Helper: Verify Web Build exists ──────────────────────────────────────────
function Ensure-WebBuild {
    $distIndex = "$ProjectRoot\ServerV3\web\dist\index.html"
    if (-not (Test-Path $distIndex)) {
        Write-Host "`n[WARN] Web build not found at ServerV3/web/dist! Building now..." -ForegroundColor Yellow
        Build-Web
    }
}

# ── Helper: Build Web UI ─────────────────────────────────────────────────────
function Build-Web {
    Write-Host "`n[WEB] Building React TypeScript Web Dashboard..." -ForegroundColor Cyan
    Set-Location "$ProjectRoot\ServerV3\web"
    if (-not (Test-Path "node_modules")) {
        Write-Host "[WEB] node_modules not found. Running npm install first..." -ForegroundColor Yellow
        npm install
    }
    npm run build
    Set-Location $ProjectRoot
    Write-Host "[DONE] Web build completed successfully!" -ForegroundColor Green
}

# ── Help Screen ──────────────────────────────────────────────────────────────
function Show-Help {
    Write-Host "`n=================================================================" -ForegroundColor Cyan
    Write-Host "       ♻️  Smart Cart AI Recycling System — Master CLI          " -ForegroundColor Yellow
    Write-Host "=================================================================" -ForegroundColor Cyan
    Write-Host "Usage: .\manage.ps1 <Command> [Port]`n" -ForegroundColor White

    Write-Host "🔧 Firmware Commands:" -ForegroundColor Green
    Write-Host "  flash-cam [Port]   : Flash ESP32-CAM (GPIO0 to GND before plugging in)"
    Write-Host "  flash-main [Port]  : Flash ESP32-WROOM-32U (Standard auto-reset)"
    Write-Host "  monitor [Port]     : Open Serial Monitor at 115200 baud"
    Write-Host "  ports              : Detect and list available COM serial ports`n"

    Write-Host "🌐 Web Dashboard Commands:" -ForegroundColor Green
    Write-Host "  build-web          : Compile React 19 + TypeScript dashboard (Vite build)"
    Write-Host "  dev-web            : Launch Vite development server with HMR`n"

    Write-Host "🚀 Server Commands:" -ForegroundColor Green
    Write-Host "  run-prod           : Start ServerV3 in Real Production Mode (YOLO + Hardware)"
    Write-Host "  run-test           : Start ServerV3 in Diagnostic / Simulator Mode"
    Write-Host "  seed-demo          : Seed demo fleet data into SQLite database`n"

    Write-Host "🧹 Maintenance:" -ForegroundColor Green
    Write-Host "  clean              : Remove PlatformIO and Web build cache"
    Write-Host "  help               : Show this help screen"
    Write-Host "=================================================================`n" -ForegroundColor Cyan
}

# ── Router ───────────────────────────────────────────────────────────────────
switch ($Action) {
    "flash-cam" {
        Write-Host "`n========================================================" -ForegroundColor Cyan
        Write-Host " [FLASH] ESP32-CAM (Eye & Gateway)" -ForegroundColor Yellow
        Write-Host "========================================================" -ForegroundColor Cyan
        Write-Host " 1. Connect GPIO 0 to GND (Flash Mode)." -ForegroundColor Yellow
        Write-Host " 2. Connect FTDI / USB-TTL adapter (5V, GND, U0R->TX, U0T->RX)." -ForegroundColor Yellow
        Write-Host " 3. Press the RST button on ESP32-CAM." -ForegroundColor Yellow
        Write-Host " 4. Flashing firmware_cam now..." -ForegroundColor Green
        Invoke-PioFlash "firmware_cam" $Port
        Write-Host "`n[DONE] ESP32-CAM flashed! Disconnect GPIO 0 from GND and press RST." -ForegroundColor Green
    }

    "flash-main" {
        Write-Host "`n========================================================" -ForegroundColor Cyan
        Write-Host " [FLASH] ESP32-WROOM-32U (Actuators & Sensors)" -ForegroundColor Yellow
        Write-Host "========================================================" -ForegroundColor Cyan
        Write-Host " 1. Connect ESP32-WROOM via Micro-USB cable." -ForegroundColor Yellow
        Write-Host " 2. Flashing firmware_main now..." -ForegroundColor Green
        Invoke-PioFlash "firmware_main" $Port
        Write-Host "`n[DONE] ESP32-WROOM flashed successfully!" -ForegroundColor Green
    }

    "build-web" {
        Build-Web
    }

    "dev-web" {
        Write-Host "`n[WEB] Starting Vite Dev Server..." -ForegroundColor Cyan
        Set-Location "$ProjectRoot\ServerV3\web"
        npm run dev
        Set-Location $ProjectRoot
    }

    "run-prod" {
        Ensure-WebBuild
        Write-Host "`n========================================================" -ForegroundColor Cyan
        Write-Host " [RUN] Starting ServerV3 in PRODUCTION Mode" -ForegroundColor Green
        Write-Host "========================================================" -ForegroundColor Cyan
        Write-Host "  • Dashboard   : http://localhost:8000/dashboard" -ForegroundColor Yellow
        Write-Host "  • Inference   : http://localhost:8000/scan" -ForegroundColor Yellow
        Write-Host "  • API Docs    : http://localhost:8000/docs" -ForegroundColor Yellow
        Write-Host "--------------------------------------------------------" -ForegroundColor Gray
        $env:TEST_SIM = "0"
        $env:MOCK = "0"
        Set-Location "$ProjectRoot\ServerV3"
        $py = Get-PythonCmd
        if ($py.Count -gt 1) { & $py[0] $py[1] main.py } else { & $py[0] main.py }
        Set-Location $ProjectRoot
    }

    "run-test" {
        Ensure-WebBuild
        Write-Host "`n========================================================" -ForegroundColor Cyan
        Write-Host " [RUN] Starting ServerV3 in TEST / SIMULATOR Mode" -ForegroundColor Magenta
        Write-Host "========================================================" -ForegroundColor Cyan
        Write-Host "  • Diagnostics : http://localhost:8000/test" -ForegroundColor Yellow
        Write-Host "  • Dashboard   : http://localhost:8000/dashboard" -ForegroundColor Yellow
        Write-Host "  • API Docs    : http://localhost:8000/docs" -ForegroundColor Yellow
        Write-Host "--------------------------------------------------------" -ForegroundColor Gray
        $env:TEST_SIM = "1"
        $env:MOCK = "1"
        Set-Location "$ProjectRoot\ServerV3"
        $py = Get-PythonCmd
        if ($py.Count -gt 1) { & $py[0] $py[1] main.py } else { & $py[0] main.py }
        Set-Location $ProjectRoot
    }

    "seed-demo" {
        Write-Host "`n[DB] Seeding demo fleet data into SQLite..." -ForegroundColor Cyan
        Set-Location "$ProjectRoot\ServerV3"
        $py = Get-PythonCmd
        if ($py.Count -gt 1) { & $py[0] $py[1] tools\seed_demo.py } else { & $py[0] tools\seed_demo.py }
        Set-Location $ProjectRoot
        Write-Host "[DONE] Demo fleet data seeded successfully!" -ForegroundColor Green
    }

    "monitor" {
        Write-Host "`n[SERIAL] Opening Serial Monitor (115200 baud)..." -ForegroundColor Cyan
        $monArgs = @("device", "monitor", "-b", "115200")
        if ($Port) { $monArgs += @("-p", $Port) }
        Invoke-Pio $monArgs
    }

    "ports" {
        Write-Host "`n[PORTS] Scanning for COM Serial Ports..." -ForegroundColor Cyan
        Invoke-Pio @("device", "list")
    }

    "clean" {
        Write-Host "`n[CLEAN] Cleaning build artifacts..." -ForegroundColor Yellow
        if (Test-Path "$ProjectRoot\firmware_main\.pio") {
            Remove-Item -Recurse -Force "$ProjectRoot\firmware_main\.pio"
            Write-Host "  • Removed firmware_main/.pio" -ForegroundColor Gray
        }
        if (Test-Path "$ProjectRoot\firmware_cam\.pio") {
            Remove-Item -Recurse -Force "$ProjectRoot\firmware_cam\.pio"
            Write-Host "  • Removed firmware_cam/.pio" -ForegroundColor Gray
        }
        if (Test-Path "$ProjectRoot\ServerV3\web\dist") {
            Remove-Item -Recurse -Force "$ProjectRoot\ServerV3\web\dist"
            Write-Host "  • Removed ServerV3/web/dist" -ForegroundColor Gray
        }
        Write-Host "[DONE] Cleanup complete!" -ForegroundColor Green
    }

    default {
        Show-Help
    }
}

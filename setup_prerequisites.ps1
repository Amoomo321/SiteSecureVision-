Param()

$ErrorActionPreference = "Stop"
$LogFile = "$env:TEMP\SiteSecureVision_Prerequisites.log"

Function Write-Log($Message) {
    $Stamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $Line = "[$Stamp] $Message"
    Write-Host $Line
    Add-Content -Path $LogFile -Value $Line
}

Write-Log "Starting prerequisites check..."

# Paths to check
$mongoDir = "C:\Program Files\MongoDB\Server"
$compassDir1 = "$env:LOCALAPPDATA\Programs\MongoDB Compass"
$compassDir2 = "C:\Program Files\MongoDB Compass"

$mongoInstalled = Test-Path $mongoDir
$compassInstalled = (Test-Path $compassDir1) -or (Test-Path $compassDir2)

if (-not $mongoInstalled) {
    Write-Log "MongoDB Server not found. Downloading..."
    $msiUrl = "https://fastdl.mongodb.org/windows/mongodb-windows-x86_64-8.0.4-signed.msi"
    $msiPath = "$env:TEMP\mongodb.msi"
    
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    # Download with bitsadmin for better reliability on large files
    Start-Process -FilePath "bitsadmin.exe" -ArgumentList "/transfer `"MongoDBDownload`" /download /priority normal `"$msiUrl`" `"$msiPath`"" -Wait
    
    if (-not (Test-Path $msiPath)) {
        Write-Log "Failed to download MongoDB utilizing bitsadmin. Attempting Invoke-WebRequest..."
        Invoke-WebRequest -Uri $msiUrl -OutFile $msiPath
    }
    
    Write-Log "Installing MongoDB Server and Compass..."
    # /passive shows basic progress bar but requires no user interaction
    $args = @("/passive", "/i", $msiPath, "ADDLOCAL=ServerService,Client,Router,Miscellaneous", "SHOULD_INSTALL_COMPASS=1", "/L*V", "$env:TEMP\mongodb_install.log")
    $process = Start-Process -FilePath "msiexec.exe" -ArgumentList $args -Wait -PassThru
    
    if ($process.ExitCode -ne 0) {
        Write-Log "MongoDB installation failed with exit code $($process.ExitCode)."
    } else {
        Write-Log "MongoDB installed successfully."
    }
} elseif (-not $compassInstalled) {
    Write-Log "MongoDB Compass not found. Downloading..."
    $exeUrl = "https://downloads.mongodb.com/compass/mongodb-compass-1.45.0-win32-x64.exe"
    $exePath = "$env:TEMP\compass.exe"
    
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Start-Process -FilePath "bitsadmin.exe" -ArgumentList "/transfer `"CompassDownload`" /download /priority normal `"$exeUrl`" `"$exePath`"" -Wait
    
    if (-not (Test-Path $exePath)) {
        Invoke-WebRequest -Uri $exeUrl -OutFile $exePath
    }
    
    Write-Log "Installing MongoDB Compass..."
    $process = Start-Process -FilePath $exePath -ArgumentList "/S" -Wait -PassThru
    
    if ($process.ExitCode -ne 0) {
        Write-Log "Compass installation failed with exit code $($process.ExitCode)."
    } else {
        Write-Log "MongoDB Compass installed successfully."
    }
} else {
    Write-Log "MongoDB Server and Compass are already installed."
}

Write-Log "Prerequisites check finished."

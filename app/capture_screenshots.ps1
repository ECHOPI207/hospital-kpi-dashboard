# Capture full-page PNGs of the three dashboard pages with headless Microsoft Edge.
# Prerequisite: the dashboard is running  ->  streamlit run app/dashboard.py
# Usage (from the project folder):          powershell -File app/capture_screenshots.ps1

$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$outDir = Join-Path $PSScriptRoot "..\reports\figures"
$profileDir = Join-Path $env:TEMP "kpi-dashboard-edge-profile"
$renderBudgetMs = 60000   # virtual time Edge waits for Streamlit to finish rendering
$heights = @{ overview = 1420; inpatient = 1420; finance = 1160 }

foreach ($page in $heights.Keys) {
    $file = Join-Path $outDir "dashboard_$page.png"
    & $edge --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$profileDir" `
        --window-size="1600,$($heights[$page])" --virtual-time-budget=$renderBudgetMs `
        --screenshot="$file" "http://localhost:8501/?page=$page" 2>$null | Out-Null
    Write-Output "saved $file"
}

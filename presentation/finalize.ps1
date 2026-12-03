# Opens presentation.pptx in PowerPoint, embeds the fonts (so Lato shows on any PC)
# and exports every slide as a PNG for checking.
# Run from the project root:  powershell -ExecutionPolicy Bypass -File presentation\finalize.ps1
param([string]$PreviewDir = "presentation\preview")

$deck = (Resolve-Path "presentation\presentation.pptx").Path
$tmp = Join-Path $env:TEMP "presentation_embedded.pptx"
New-Item -ItemType Directory -Force $PreviewDir | Out-Null
$preview = (Resolve-Path $PreviewDir).Path

$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open($deck, $true, $false, $false)  # read-only, no window
foreach ($slide in $pres.Slides) {
    $slide.Export((Join-Path $preview ("slide-{0:D2}.png" -f $slide.SlideIndex)), "PNG", 1920, 1080)
}
# 24 = .pptx format; last argument -1 = embed TrueType fonts
$pres.SaveAs($tmp, 24, -1)
$pres.Close()
$ppt.Quit()
Move-Item $tmp $deck -Force
Write-Output "Embedded fonts and exported $((Get-ChildItem $preview).Count) slide images to $preview"

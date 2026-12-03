# Saves report/report.docx as report/report.pdf using Microsoft Word.
# Run from the project root:  powershell -ExecutionPolicy Bypass -File report\export_pdf.ps1
$docx = (Resolve-Path "report\report.docx").Path
$pdf = Join-Path (Split-Path $docx) "report.pdf"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$doc = $word.Documents.Open($docx, $false, $true)  # (file, confirm conversions, read-only)
$doc.ExportAsFixedFormat([string]$pdf, 17)  # 17 = PDF
$pages = $doc.ComputeStatistics(2)  # 2 = number of pages
$doc.Close($false)
$word.Quit()
Write-Output "Saved $pdf ($pages pages)"

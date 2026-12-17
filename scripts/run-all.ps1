$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONUTF8 = "1"

Write-Host "== unit tests =="
python -m unittest discover -s tests

Write-Host "== automation demo =="
python -m netops demo

Write-Host "== PFC/ECN teaching simulation =="
python -m simulation.pfc_ecn_model

Write-Host "== done =="


$ErrorActionPreference = 'Continue'
Set-Location 'C:\Users\muham\OneDrive\Desktop\test-kaggriculture'
$env:KAGG_MOVE_DISCIPLINE = '1'
New-Item -ItemType Directory -Force tools\out\md_on2 | Out-Null
python tools/move_audit.py --seeds 1,8,13 --out tools/out/md_on2 2>&1 | Out-File tools\out\_md_on2_log.txt -Encoding utf8
'DONE' | Out-File tools\out\_md_done2.txt -Encoding utf8
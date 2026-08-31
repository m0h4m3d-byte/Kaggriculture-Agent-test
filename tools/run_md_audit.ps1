$ErrorActionPreference = 'Continue'
Set-Location 'C:\Users\muham\OneDrive\Desktop\test-kaggriculture'
Remove-Item Env:\KAGG_MOVE_DISCIPLINE -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force tools\out\md_off | Out-Null
python tools/move_audit.py --seeds 1,8,13 --out tools/out/md_off 2>&1 | Out-File tools\out\_md_off_log.txt -Encoding utf8
$env:KAGG_MOVE_DISCIPLINE = '1'
New-Item -ItemType Directory -Force tools\out\md_on | Out-Null
python tools/move_audit.py --seeds 1,8,13 --out tools/out/md_on 2>&1 | Out-File tools\out\_md_on_log.txt -Encoding utf8
'DONE' | Out-File tools\out\_md_done.txt -Encoding utf8
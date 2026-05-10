# Supabase Python stack: metadata conflicts between gotrue (needs httpx 0.26+ on Py3.14)
# and postgrest/storage3/supafunc (declare httpx<0.26). Runtime works with httpx 0.28 + --no-deps installs.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Installing app dependencies..."
python -m pip install -r requirements.txt

Write-Host "Installing gotrue + httpx (fixes proxy= error on Python 3.14)..."
python -m pip install "gotrue==2.12.4" "httpx==0.28.1" "pyjwt>=2.10.1"

Write-Host "Installing postgrest (no deps; uses httpx 0.28 above)..."
python -m pip install "deprecation>=2.1.0,<3.0.0" "strenum>=0.4.9,<0.5.0" "pydantic>=1.9,<3.0"
python -m pip install "postgrest==0.15.1" --no-deps

Write-Host "Installing storage3 + realtime (no deps)..."
python -m pip install "python-dateutil>=2.8.2,<3.0.0" "typing-extensions>=4.2.0,<5.0.0"
python -m pip install "storage3==0.7.7" --no-deps
python -m pip install "websockets>=11,<13"
python -m pip install "realtime==1.0.6" --no-deps

Write-Host "Installing supafunc + supabase (no deps)..."
python -m pip install "supafunc==0.3.3" --no-deps
python -m pip install "supabase==2.3.4" --no-deps

Write-Host "Done. Run: python -m streamlit run app.py"

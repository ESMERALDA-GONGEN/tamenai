# 初回: GitHub に載せるまでの補助スクリプト（PowerShell）
# 使い方: tameinai フォルダで  .\scripts\first_push.ps1
# 事前: Git for Windows を入れておく https://git-scm.com/download/win

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "Git が見つかりません。インストール後、ターミナルを開き直してください。"
    exit 1
}

if (Test-Path ".env") {
    git ls-files --error-unmatch .env 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "警告: .env が Git に登録されています。以下で追跡を外してください:"
        Write-Host "  git rm --cached .env"
        exit 1
    }
}

Write-Host "=== git status ==="
git status

Write-Host "`n=== まだなら: リポジトリ初期化 ==="
Write-Host "  git init"
Write-Host "  git branch -M main"

Write-Host "`n=== コミット ==="
Write-Host "  git add ."
Write-Host "  git commit -m `"Deploy: Streamlit + Supabase`""

Write-Host "`n=== GitHub で空リポジトリを作ったあと（URL は差し替え） ==="
Write-Host "  git remote add origin https://github.com/<ユーザー>/<リポジトリ>.git"
Write-Host "  git push -u origin main"

Write-Host "`n=== Streamlit Cloud ==="
Write-Host "  https://share.streamlit.io -> New app -> Main file: app.py"
Write-Host "  Secrets は DEPLOY.md の TOML を参照"

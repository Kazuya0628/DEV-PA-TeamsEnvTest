<#
.SYNOPSIS
  geekfujiwara/CodeAppsDevelopmentStandard の最新版を upstream から同期する
.DESCRIPTION
  upstream/main を fetch → fast-forward merge → origin push。
  作業中の変更がある場合は stash で退避し、同期後に自動復元する。
#>
param(
    [switch]$Force  # ff-only が失敗した場合に rebase で同期する
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repo = Split-Path $PSScriptRoot -Parent

Write-Host "=== CodeAppsDevelopmentStandard upstream sync ===" -ForegroundColor Cyan
Write-Host "Repo: $repo"

Push-Location $repo
try {
    # 1. 現在ブランチ確認
    $branch = git branch --show-current
    if ($branch -ne 'main') {
        Write-Host "[WARN] 現在 '$branch' ブランチです。main に切り替えます。" -ForegroundColor Yellow
    }

    # 2. 未コミット変更の退避
    $dirty = git status --porcelain
    $stashed = $false
    if ($dirty) {
        Write-Host "[INFO] 未コミット変更を stash に退避..." -ForegroundColor Yellow
        git stash push -u -m "auto-sync-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        $stashed = $true
    }

    # 3. main に切り替え
    git switch main 2>$null

    # 4. upstream fetch
    Write-Host "[INFO] upstream を fetch..." -ForegroundColor Cyan
    git fetch upstream --prune

    # 5. 差分確認
    $counts = (git rev-list --left-right --count main...upstream/main) -split '\s+'
    $ahead  = [int]$counts[0]
    $behind = [int]$counts[1]

    if ($behind -eq 0 -and $ahead -eq 0) {
        Write-Host "[OK] 既に最新です。" -ForegroundColor Green
    }
    elseif ($behind -gt 0) {
        Write-Host "[INFO] upstream/main に $behind コミット遅れています。同期します..." -ForegroundColor Cyan
        try {
            git merge --ff-only upstream/main
        }
        catch {
            if ($Force) {
                Write-Host "[WARN] ff-only 失敗。rebase で同期します..." -ForegroundColor Yellow
                git rebase upstream/main
            }
            else {
                throw "fast-forward できません。ローカル独自コミットがあります。-Force で rebase 同期できます。"
            }
        }
        Write-Host "[INFO] origin に push..." -ForegroundColor Cyan
        git push origin main
        Write-Host "[OK] 同期完了！ ($behind コミット取り込み)" -ForegroundColor Green
    }
    else {
        Write-Host "[INFO] ローカルが $ahead コミット先行しています（upstream に遅れはなし）。" -ForegroundColor Yellow
    }

    # 6. stash 復元
    if ($stashed) {
        Write-Host "[INFO] stash を復元..." -ForegroundColor Yellow
        git stash pop
    }

    # 7. 最終状態表示
    Write-Host ""
    Write-Host "--- 現在の状態 ---" -ForegroundColor Cyan
    git log --oneline -5
    Write-Host ""
    git status -sb
}
finally {
    Pop-Location
}

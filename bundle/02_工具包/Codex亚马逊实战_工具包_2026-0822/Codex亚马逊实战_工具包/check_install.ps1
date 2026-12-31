$ErrorActionPreference = 'SilentlyContinue'
$C   = Join-Path $env:USERPROFILE '.codex'
$HERE = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }

Write-Host ""
Write-Host "  沙龙环境自检" -ForegroundColor Cyan
Write-Host "  ----------------------------------------"
Write-Host "  系统目录：$C"
Write-Host "  当前目录：$HERE"
Write-Host ""

$bad = 0

# ── 一、系统级：skills 装在 .codex ─────────────────────
Write-Host "  一｜能力（装在系统里）" -ForegroundColor Cyan
Write-Host "  ----------------------------------------"
$sk = Join-Path $C 'skills'
if (Test-Path $sk) {
    $n = (Get-ChildItem $sk -Directory).Count
    Write-Host ("  [OK]   .codex\skills          {0} 个 Skill" -f $n) -ForegroundColor Green
} else {
    Write-Host "  [缺]   .codex\skills          整个文件夹没装" -ForegroundColor Red
    $bad++
}

$keySkills = @(
    @{p='amazon-salon-workflow';        why='总控'},
    @{p='amazon-sif-keyword-research';  why='SIF 词库清洗'},
    @{p='amazon-listing-copywriter';    why='Listing 文案'},
    @{p='amazon-listing-image-designer';why='主副图'},
    @{p='amazon-ad-campaign-builder';   why='广告架构与 Bulk 表'}
)
foreach ($s in $keySkills) {
    if (Test-Path (Join-Path $sk "$($s.p)\SKILL.md")) {
        Write-Host ("  [OK]     {0}" -f $s.p) -ForegroundColor Green
    } else {
        Write-Host ("  [缺]     {0}   -> {1}" -f $s.p, $s.why) -ForegroundColor Red
        $bad++
    }
}

# ── 二、项目级：templates 必须在当前工作目录 ──────────────
Write-Host ""
Write-Host "  二｜规则（必须放在你的项目目录里）" -ForegroundColor Cyan
Write-Host "  ----------------------------------------"
$tp = Join-Path $HERE 'templates'
if (Test-Path $tp) {
    $n = (Get-ChildItem $tp -File).Count
    Write-Host ("  [OK]   .\templates            {0} 个契约文件" -f $n) -ForegroundColor Green
} else {
    Write-Host "  [缺]   .\templates            当前目录下没有" -ForegroundColor Red
    Write-Host "         -> Codex 只在你打开的目录里找 templates" -ForegroundColor DarkYellow
    Write-Host "         -> 放进 .codex 是没用的，它不去那儿找" -ForegroundColor DarkYellow
    $bad++
}

$keyTpl = @(
    @{p='keyword_report_layout.md';    why='词库报告十三节骨架，缺了会少 4 节、下游断粮'},
    @{p='html_report_contract.yaml';   why='HTML 结构下限'},
    @{p='data_intake_read_contract.md';why='资料读取契约，21 个 Skill 都要用'},
    @{p='visual_playbook_schema.yaml'; why='学竞品图的落地规范'}
)
foreach ($t in $keyTpl) {
    if (Test-Path (Join-Path $tp $t.p)) {
        Write-Host ("  [OK]     {0}" -f $t.p) -ForegroundColor Green
    } else {
        Write-Host ("  [缺]     {0}" -f $t.p) -ForegroundColor Red
        Write-Host ("           -> {0}" -f $t.why) -ForegroundColor DarkYellow
        $bad++
    }
}

# ── 结论 ───────────────────────────────────────────
Write-Host ""
Write-Host "  ========================================"
if ($bad -eq 0) {
    Write-Host "   全部就位，可以开始" -ForegroundColor Green
    Write-Host "  ========================================"
} else {
    Write-Host ("   有 {0} 项没装好" -f $bad) -ForegroundColor Red
    Write-Host "  ========================================"
    Write-Host ""
    Write-Host "  skills  少了 -> 复制到 %USERPROFILE%\.codex\skills\" -ForegroundColor Yellow
    Write-Host "  templates 少了 -> 复制到本文件所在的这个目录下" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  弄不好就举手，别自己硬调" -ForegroundColor Yellow
}
Write-Host ""
Write-Host "  提示：这个检查要放在【你的项目目录】里双击，" -ForegroundColor DarkGray
Write-Host "        也就是你让 Codex 打开的那一层。" -ForegroundColor DarkGray
Write-Host ""
Write-Host "  按任意键关闭"
$null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')

# prototype-design 安装器（Windows PowerShell）。幂等：重跑即覆盖更新。
# 用法: .\install.ps1 -Agent zcode   （zcode|claude|codex|cursor|codebuddy|workbuddy|reasonx|all）
param(
  [Parameter(Mandatory = $true)]
  [ValidateSet("zcode", "claude", "codex", "cursor", "codebuddy", "workbuddy", "reasonx", "all")]
  [string]$Agent
)

$ErrorActionPreference = "Stop"
$Src = Join-Path $PSScriptRoot "skills\prototype-design"
$SkillName = "prototype-design"

# PS 5.1 下 EAP=Stop 时原生命令 stderr 重定向会抛终止性错误，探测 git 期间临时放宽。
$Version = "dev"
if (Get-Command git -ErrorAction SilentlyContinue) {
  $ErrorActionPreference = "Continue"
  $Version = git -C $PSScriptRoot describe --tags 2>$null
  $ErrorActionPreference = "Stop"
  if (-not $Version) { $Version = "dev" }
}

if (-not (Test-Path (Join-Path $Src "SKILL.md"))) {
  Write-Error "错误: 未找到 $Src（请在仓库根目录运行）"
}

function Get-TargetDir([string]$Name) {
  switch ($Name) {
    "zcode"     { Join-Path $HOME ".agents\skills\$SkillName" }
    "claude"    { Join-Path $HOME ".claude\skills\$SkillName" }
    "codex"     { Join-Path $HOME ".codex\skills\$SkillName" }
    "cursor"    { Join-Path $HOME ".claude\skills\$SkillName" }
    "codebuddy" { Join-Path $HOME ".codebuddy\skills\$SkillName" }
    "workbuddy" { Join-Path $HOME ".workbuddy\skills\$SkillName" }
    "reasonx"   { Join-Path $HOME ".reasonx\skills\$SkillName" }
  }
}

$Targets = if ($Agent -eq "all") { @("zcode","claude","codex","cursor","codebuddy","workbuddy","reasonx") } else { @($Agent) }

foreach ($t in $Targets) {
  $Dest = Get-TargetDir $t
  if (Test-Path $Dest) { Write-Host "[$t] 覆盖安装: $Dest" } else { Write-Host "[$t] 全新安装: $Dest" }
  New-Item -ItemType Directory -Force -Path (Split-Path $Dest) | Out-Null
  Remove-Item -Recurse -Force $Dest -ErrorAction SilentlyContinue
  Copy-Item -Recurse -Force $Src $Dest
  [System.IO.File]::WriteAllText((Join-Path $Dest "runtime.conf"), "Runtime: Markdown`nVersion: $Version")
  if (-not (Test-Path (Join-Path $Dest "SKILL.md"))) { Write-Error "[$t] 错误: 安装不完整" }
  Write-Host "[$t] 完成（版本 $Version）"
}

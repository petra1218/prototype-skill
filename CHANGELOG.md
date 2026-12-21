# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [Unreleased]

## [0.1.0] - 2026-12-21

### 新增
- 技能 `prototype-design`：做界面原型的工作方法。先分首次、改版、重做、检查四种情况，每个环节以留下的产物算做完：来源与要求、决定、改动条目、提示词、页面与思路图、检查结果。
- 主文件（`skills/prototype-design/SKILL.md`）：五项判断标准、开工条件、记录按读者分开、两个交接点、被纠正后的做法。
- 环节说明（`skills/prototype-design/references/`）：理解与分析、开工前讨论、设计、生成提示词、输出、检查、现成技能、依据与出处。
- 设计环节的次序：先以操作者的身份走场景，出线框，定排布和操作，最后写改动条目。页面照线框做，范围照条目管。带一个从一句话到条目的示例。
- 检查前先确认当前模型能不能看图；看不了时用浏览器操作和页面结构作证据，并写明“没看图”。
- 模板（`skills/prototype-design/assets/`）：工作记录、来源与决定、场景表、检查结果、思路图，帮助角落片段。
- 检查脚本 `skills/prototype-design/scripts/check.py`：核对记录和场景表是否齐全、页面帮助角落与记录是否一致、改版有没有越出清单。带自测。
- 安装器 `install.sh`、`install.ps1`：装进 ZCode（`~/.agents/skills`）、WorkBuddy（`~/.workbuddy/skills`）等目录。

---
[Unreleased]: https://gitcode.com/petra1218/prototype-skill/compare/v0.1.0...HEAD
[0.1.0]: https://gitcode.com/petra1218/prototype-skill/releases/tag/v0.1.0

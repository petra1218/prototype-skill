# prototype-design

原型设计技能：做界面原型的工作方法。从来源材料和讨论里还原意图、对齐框架、设计、输出、检查，一个原型留一份可查的追踪记录。

主仓库：`gitcode.com/petra1218/prototype-skill`（GitHub 为镜像）。

## 怎么用

要做原型、改原型、重做原型，或者让另一个任务检查原型和设计有没有不符，说一句就行，例如：

```
按昨天会上说的改一下，出 v21
检查一下 v21，看和设计有没有不符的地方
```

技能先分清这次是首次、改版、重做还是检查，再按环节走：

1. 每条要求指回一句原话，写清做完起什么作用。
2. 返工贵的决定和用户对齐之后才开工。
3. 设计从走场景开始：以操作者的身份把事情从头走一遍，画成线框，再写改动条目。页面照线框做，范围照条目管。
4. 改动条目分必做、默认执行、不做，带确认状态。
5. 输出带版本号、改进说明、帮助角落和一张总体思路图。
6. 检查照场景重走一遍，按原话核对作用，结果不写“通过”。

一个原型一个记录目录。来源与决定、场景表和线框、工作记录、检查结果。检查者只读前两样和原型，不读作者的改动条目和自检结果。

## 原型规则里固定带的内容

- 原型只表达功能：界面上不放解释文字，不放测试、演示、验证类控件。
- 改版在上一版上做清单内的改动，清单外保持原样。
- 每条必做能指回一句用户原话。没定的事不画成定案。
- 外观在初始化时定来源：挂在已有系统上就继承系统的样式，全新原型用标准外观。之后不再讨论样式。
- 设计和输出不是同一个模型时，动手输出之前加载 handoff-prompt，由它生成给输出方的提示词。

## 安装

```bash
git clone https://gitcode.com/petra1218/prototype-skill.git
cd prototype-skill
./install.sh --agent=zcode        # Windows PowerShell: .\install.ps1 -Agent zcode
./install.sh --agent=workbuddy    # Windows PowerShell: .\install.ps1 -Agent workbuddy
```

安装位置：ZCode 在 `~/.agents/skills/prototype-design`，WorkBuddy 在 `~/.workbuddy/skills/prototype-design`。

没装也能用：让会话读 `skills/prototype-design/SKILL.md`，照它来做。

## 检查脚本

`skills/prototype-design/scripts/check.py`，只依赖 Python 3：

```bash
python check.py record <记录目录>
python check.py page   <页面文件> <记录目录>
python check.py diff   <上一版页面> <这一版页面> <记录目录>
python check.py selftest
```

它只管“做没做”。意图有没有达成，由检查环节对着原型核。

## 更新

安装器幂等：`git pull` 后重跑安装器即更新。

## 已知问题

- 连续快速改版时，场景表、线框和检查环节容易被省略。规则已补（改版动到排布的出新线框、场景表补行；每版至少跑脚本重查），但靠执行方遵守：v0.1.0 装上后的 v25–v49 改版里实际发生了。
- 触发测试：v0.1.0 前未能判定的三种说法已重测——“这个页面怎么排更合理”“画个线框，我们对一下思路”触发，“帮我评审一下这个界面”未触发（“界面”没有指代时，没有映射到技能的检查入口）。子代理路径的结果可能偏乐观。
- 改版比对只看带 id 的元素，帮助角落里的变化不计。没有 id 的区域变了查不出来。
- 改版时“已认可的行为逐项重走”靠浏览器工具，没有脚本。
- design、visualize 在有些环境里装了但没有启用，调用前看会话的技能清单。
- 检查者读不到记录目录时，要用户把来源与决定、场景表和线框传过去。

## 文件

- `skills/prototype-design/SKILL.md`：触发、环节与产物、五项判断标准、开工条件、交接
- `skills/prototype-design/references/`：理解与分析、开工前讨论、设计、生成提示词、输出、检查、现成技能、依据与出处
- `skills/prototype-design/assets/`：工作记录、来源与决定、场景表、检查结果、思路图五个模板，帮助角落片段
- `skills/prototype-design/scripts/check.py`：检查脚本，带自测

## 许可证

MIT

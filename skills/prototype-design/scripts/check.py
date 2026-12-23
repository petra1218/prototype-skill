#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prototype-design 的检查脚本。零依赖，Python 3.8 以上。

管“做没做”，不管“对不对”。意图有没有达成，由检查环节按原话核对。

用法：
  python check.py record <记录目录>
  python check.py page   <页面文件> <记录目录>
  python check.py diff   <上一版页面> <这一版页面> <记录目录>
  python check.py selftest

退出码：0 没有未过项；1 有未过项；2 用法或文件错误。
"""
import contextlib
import io
import os
import re
import sys
import tempfile
from html.parser import HTMLParser

SRC_NAME = "来源与决定.md"
WORK_NAME = "工作记录.md"
CHECK_NAME = "检查结果.md"
SCENARIO_NAME = "场景表.md"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

CATEGORIES = ("必做", "默认执行")
CONFIRMS = ("已确认", "AI 定的", "待定")
Q_STATES = ("已定", "待定", "已否决", "AI 推断")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}


# ---------------------------------------------------------------- 输出

class Report(object):
    def __init__(self, title):
        self.title = title
        self.rows = []

    def ok(self, msg):
        self.rows.append(("通过", msg, None))

    def fail(self, msg, fix=None):
        self.rows.append(("未过", msg, fix))

    def hint(self, msg, fix=None):
        self.rows.append(("提示", msg, fix))

    def code(self):
        return 1 if any(r[0] == "未过" for r in self.rows) else 0

    def show(self):
        out = [self.title, ""]
        for tag, msg, fix in self.rows:
            out.append("[%s] %s" % (tag, msg))
            if fix and tag != "通过":
                out.append("       处理：" + fix)
        passed = sum(1 for r in self.rows if r[0] == "通过")
        failed = sum(1 for r in self.rows if r[0] == "未过")
        hinted = sum(1 for r in self.rows if r[0] == "提示")
        out += ["", "—— 结果：通过 %d / 未过 %d / 提示 %d" % (passed, failed, hinted)]
        print("\n".join(out))
        return self.code()


def die(msg, fix=None):
    print("[错误] " + msg)
    if fix:
        print("       处理：" + fix)
    return 2


# ---------------------------------------------------------------- 记录

def read_text(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def is_blank(value):
    """空，或只剩 <占位> 这类模板标记。"""
    if value is None:
        return True
    return not re.sub(r"<[^>]*>", "", value).strip()


def split_sections(text):
    """按二级标题切分，跳过围栏代码块里的内容。返回 {节名关键词: [行]}。"""
    sections = {}
    current = None
    fenced = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(raw)
    return sections


def section(sections, keyword):
    for name, lines in sections.items():
        if name.startswith(keyword):
            return lines
    return None


FIELD = re.compile(r"^-\s*([^：:]+)[：:]\s*(.*)$")
ENTRY = re.compile(r"^###\s*(R\d+)\b\s*(.*)$")
VERSION = re.compile(r"^###\s*v(\d+)\s*[-—–]\s*(.*)$")


def parse_work(text):
    """全文扫 ### R / ### v 标题。条目和版本节写在别的节里也收进来，
    另记下重复编号和放错位置的，供检查项报告。"""
    entries, order, versions = {}, [], []
    duplicates, r_misplaced, v_misplaced = [], [], []
    seen_sections = set()
    current = None
    vnode = None
    section_name = None
    fenced = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.startswith("## "):
            section_name = line[3:].strip()
            seen_sections.add(section_name)
            current = None
            vnode = None
            continue
        if line.startswith("### "):
            m = ENTRY.match(line)
            if m:
                eid = m.group(1)
                if eid in entries:
                    duplicates.append(eid)
                else:
                    entries[eid] = {"title": m.group(2).strip(), "fields": {}}
                order.append(eid)
                current = eid
                vnode = None
                if section_name != "改动条目":
                    r_misplaced.append(eid)
                continue
            m = VERSION.match(line)
            if m:
                vnode = [int(m.group(1)), []]
                versions.append(vnode)
                current = None
                if section_name != "版本与改进说明":
                    v_misplaced.append(vnode[0])
                continue
            current = None
            vnode = None
            continue
        m = FIELD.match(line)
        if m and current:
            entries[current]["fields"][m.group(1).strip()] = m.group(2).strip()
            continue
        if vnode is not None:
            m = re.match(r"^-\s*(R\d+)\b", line)
            if m:
                vnode[1].append(m.group(1))
    return {
        "entries": entries,
        "order": order,
        "duplicates": duplicates,
        "r_misplaced": r_misplaced,
        "v_misplaced": v_misplaced,
        "versions": versions,
        "has_notdo": any(n.startswith("不做") for n in seen_sections),
    }


def parse_source(text):
    sections = split_sections(text)
    asks, order = {}, []
    current = None
    for raw in section(sections, "要求") or []:
        line = raw.strip()
        m = re.match(r"^###\s*(Q\d+)\b\s*(.*)$", line)
        if m:
            current = m.group(1)
            asks[current] = {"title": m.group(2).strip(), "fields": {}}
            order.append(current)
            continue
        m = FIELD.match(line)
        if m and current:
            asks[current]["fields"][m.group(1).strip()] = m.group(2).strip()
    version = None
    fenced = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = re.match(r"^当前版本[：:]\s*(v\d+)\s*$", line)
        if m:
            version = m.group(1)
    table_rows = lambda key: [l for l in (section(sections, key) or [])
                              if re.match(r"^\|\s*[SD]\d+\s*\|", l.strip())]
    return {
        "sources": table_rows("来源"),
        "asks": asks,
        "ask_order": order,
        "decisions": table_rows("决定"),
        "framework": section(sections, "框架"),
        "version": version,
    }


def latest_version(work):
    return work["versions"][-1][0] if work["versions"] else None


# ---------------------------------------------------------------- 三项检查

def check_record(record_dir):
    rep = Report("[记录] " + record_dir)
    work_path = os.path.join(record_dir, WORK_NAME)
    src_path = os.path.join(record_dir, SRC_NAME)
    if not os.path.isfile(work_path):
        rep.fail("记录目录里没有 " + WORK_NAME,
                 "从 %s 复制模板到记录目录，按里面的格式填。" % ASSETS)
        return rep
    if not os.path.isfile(src_path):
        rep.fail("记录目录里没有 " + SRC_NAME,
                 "从 %s 复制模板到记录目录，按里面的格式填。" % ASSETS)
        return rep
    rep.ok("工作记录和来源与决定都在")
    if not os.path.isfile(os.path.join(record_dir, CHECK_NAME)):
        rep.hint("记录目录里还没有检查结果.md", "第一次检查时从 assets 复制模板起头。")

    work = parse_work(read_text(work_path))
    src = parse_source(read_text(src_path))

    # 改动条目
    if not work["order"]:
        rep.fail("改动条目为空",
                 "在“## 改动条目”下每条写一个“### R 编号 标题”，栏目照模板：类别、确认、原话、为了什么、做什么操作、看到什么变化、涉及位置。")
    entry_start = len(rep.rows)
    expected = 1
    for eid in work["order"]:
        title = work["entries"][eid]["title"] or "（无标题）"
        f = work["entries"][eid]["fields"]
        cat = f.get("类别", "")
        label = "%s %s" % (eid, title)
        if cat not in CATEGORIES:
            rep.fail(label + " 的类别是“%s”" % (cat or "空"),
                     "类别只能是“必做”或“默认执行”；不做的事写到“## 不做”一节。")
        confirm = f.get("确认", "")
        if confirm not in CONFIRMS:
            rep.fail(label + " 的确认状态是“%s”" % (confirm or "空"),
                     "确认一栏写“已确认”“AI 定的”或“待定”。")
        elif confirm == "待定":
            rep.fail(label + " 还是待定", "开工前不能有待定的条目。问用户定下来，或移到“## 不做”并写遇到时怎么做。")
        if cat == "必做":
            if confirm != "已确认":
                rep.fail(label + " 是必做，但没有用户确认", "必做必须是用户对这一条明确说过的。没确认的改成“默认执行”，确认写“AI 定的”。")
            if is_blank(f.get("原话")):
                rep.fail(label + " 是必做，但没有原话",
                         "必做每条要能指回一句用户的话。补上“原话”一栏并带出处；指不回的改成“默认执行”。")
        if is_blank(f.get("为了什么")):
            rep.fail(label + " 没有写“为了什么”", "写清这条做完该起什么作用。写不出，说明还没懂这条要求，先问用户。")
        if is_blank(f.get("做什么操作、看到什么变化")):
            rep.fail(label + " 没有写“做什么操作、看到什么变化”", "这是这条的验证点：做什么操作、看到什么变化。写不出能看到的变化，就还没想清怎么验。")
        if is_blank(f.get("涉及位置")):
            rep.hint(label + " 没有写“涉及位置”", "写页面上能定位的元素 id 或区域名，检查脚本用它判断改动有没有越出清单。")
        for q in re.findall(r"[（(]\s*(Q\d+)", f.get("原话", "")):
            if q not in src["asks"]:
                rep.hint(label + " 的原话指向 " + q + "，但来源与决定里没有这条要求", "在来源与决定的“要求”一节补上 " + q + "，或改正编号。")
        num = int(eid[1:])
        if num != expected:
            rep.hint("条目编号从 R%d 跳到了 %s" % (expected, eid), "编号连续才好对照；不改也能用。")
        expected = max(expected, num + 1)

    if work["order"] and not any(r[0] == "未过" for r in rep.rows[entry_start:]):
        rep.ok("改动条目 %d 条，必做都有原话和验证点" % len(work["order"]))

    # 编号唯一、条目和版本节的位置
    for eid in sorted(set(work["duplicates"]), key=lambda e: int(e[1:])):
        rep.fail("条目编号 %s 用了 %d 次" % (eid, work["order"].count(eid)),
                 "编号全记录唯一。作废的条目保留编号、标明已废，新条目换新编号。")
    if work["r_misplaced"]:
        ids = sorted(set(work["r_misplaced"]), key=lambda e: int(e[1:]))
        rep.fail("有 %d 条改动条目写在“改动条目”一节之外（%s）" % (len(ids), "、".join(ids[:8])),
                 "全部移回 ## 改动条目 之下；写在别的节里，脚本和检查者都读不到。")
    if work["v_misplaced"]:
        nums = sorted(set(work["v_misplaced"]))
        rep.fail("有 %d 个版本节写在“版本与改进说明”一节之外（v%s）" % (len(nums), "、v".join(str(n) for n in nums[:8])),
                 "全部移回 ## 版本与改进说明 之下。")
    d_ids = []
    for row in src["decisions"]:
        m = re.match(r"^\|\s*D(\d+)\s*\|", row.strip())
        if m:
            d_ids.append("D" + m.group(1))
    for did in sorted(set(d for d in d_ids if d_ids.count(d) > 1), key=lambda e: int(e[1:])):
        rep.fail("决定编号 %s 在决定表里用了 %d 次" % (did, d_ids.count(did)),
                 "决定编号全表唯一；改编号时把引用它的条目一并改。")

    # 版本与改进说明
    if not work["versions"]:
        rep.hint("还没有版本", "输出第一版后，在“## 版本与改进说明”下加“### v1 - 日期”。")
    else:
        prev = 0
        for num, refs in work["versions"]:
            vname = "v%d" % num
            if prev == 0 and num != 1:
                rep.fail("首个版本是 " + vname, "版本从 v1 开始。")
            elif num <= prev:
                rep.fail("版本号没有递增：" + vname, "版本号取上一版加一。")
            elif prev >= 1 and num > prev + 1:
                rep.fail("版本号从 v%d 跳到 v%d" % (prev, num),
                         "每输出一版加一节。缺的版本节补上；确有编号空着的，在上一版一节里写明原因。")
            prev = num
            if not refs:
                rep.hint(vname + " 的改进说明是空的", "列出这一版做过的条目，每条“编号 标题”。")
            for ref in refs:
                if ref not in work["entries"]:
                    rep.fail(vname + " 的改进说明引用了 " + ref + "，但改动条目里没有它",
                             "补上这条改动条目，或从改进说明里去掉。")
        rep.ok("版本与改进说明共 %d 版，最新 %s" % (len(work["versions"]), "v%d" % prev))

    # 来源与决定
    if not src["sources"]:
        rep.fail("来源清单是空的", "在来源与决定的“来源”表里登记每份材料：编号、是什么、在哪、日期。")
    else:
        rep.ok("来源 %d 份" % len(src["sources"]))
    if not src["ask_order"]:
        rep.fail("要求是空的", "从来源里提取要求，每条一个“### Q 编号 标题”，带原句和为了什么。")
    for qid in src["ask_order"]:
        f = src["asks"][qid]["fields"]
        label = "%s %s" % (qid, src["asks"][qid]["title"] or "（无标题）")
        state = f.get("状态", "")
        if state not in Q_STATES:
            rep.fail(label + " 的状态是“%s”" % (state or "空"),
                     "状态写四种之一：已定、待定、已否决、AI 推断。")
        if is_blank(f.get("原句")):
            rep.fail(label + " 没有原句", "每条要求带原句和出处（来源编号、位置）。")
        if is_blank(f.get("为了什么")):
            rep.fail(label + " 没有写“为了什么”", "写清这条做完该起什么作用。写不出，说明还没懂，先问用户。")
    if not src["decisions"]:
        rep.fail("决定表是空的", "在“决定”表里记下对齐过的决定：编号、决定、状态、依据。")
    if src["framework"] is None:
        rep.fail("没有“框架”一节", "写上给谁看、回答什么、页面和分区、主场景怎么走、复用哪些已有页面，每项后跟依据。")
    else:
        for line in src["framework"]:
            item = line.strip()
            if item.startswith("- ") and "：" in item and is_blank(item.split("：", 1)[1]):
                rep.hint("框架里“%s”还没填" % item[2:].split("：", 1)[0].strip(),
                         "开工条件第一条：框架每一项有内容，并能指回一句原话。")

    # 两份记录的版本要一致
    work_v = latest_version(work)
    if work_v is not None and src["version"] is not None and src["version"] != "v%d" % work_v:
        rep.fail("来源与决定的当前版本是 %s，工作记录最新是 v%d" % (src["version"], work_v),
                 "把来源与决定开头的“当前版本”改成 v%d。" % work_v)
    elif work_v is not None and src["version"] is None:
        rep.hint("来源与决定没有写“当前版本”", "开头写一行“当前版本：v%d”，检查者据此知道核的是哪一版。" % work_v)
    # 检查结果：必填"没核的"，且不能停在旧版
    check_path = os.path.join(record_dir, CHECK_NAME)
    if os.path.isfile(check_path):
        check_text = read_text(check_path)
        if "没核" not in check_text:
            rep.fail("检查结果里没有“没核的”",
                     "“没核的”必填：写明没来得及或没条件核的部分。一行“未发现不符”不算完成检查。")
        check_vs = [int(n) for n in re.findall(r"v(\d+)", check_text)]
        if check_vs and work_v is not None and max(check_vs) < work_v:
            rep.fail("检查结果停在 v%d，原型已到 v%d" % (max(check_vs), work_v),
                     "原型改了要重查：检查结果比原型旧就作废。重跑脚本、重走动到的区域，更新检查结果。")
    # 场景表
    scenario_path = os.path.join(record_dir, SCENARIO_NAME)
    if not os.path.isfile(scenario_path):
        rep.fail("记录目录里没有场景表",
                 "开工条件第二条：主场景走过了，动到的区域有线框。从 %s 复制模板，一行一步，每行挂原话。" % ASSETS)
    else:
        scenario = read_text(scenario_path)
        steps = [line for line in scenario.splitlines()
                 if re.match(r"^\|\s*\d+\s*\|", line.strip()) and re.sub(r"[|\d\s]", "", line)]
        if not steps:
            rep.fail("场景表里没有步骤", "主场景一行一步：谁、什么情况下、做什么、看到什么、据此定什么、落在哪一屏。")
        else:
            rep.ok("场景表 %d 步" % len(steps))
        scen_v = None
        for line in scenario.splitlines():
            if line.startswith("# "):
                m = re.search(r"v(\d+)\s*$", line)
                if m:
                    scen_v = int(m.group(1))
                break
        if (scen_v is not None and work_v is not None and scen_v < work_v
                and not re.search(r"没[有]?动排布|无需新线框|没[有]?新线框", scenario)):
            rep.fail("场景表停在 v%d，工作记录最新是 v%d" % (scen_v, work_v),
                     "之后动到排布的改版，补场景行和动到区域的线框（改版只画动到的区域）；没动排布的版本，在场景表“线框”节写明一句。")
        if "<路径>" in scenario or not re.search(r"线框在哪[：:]", scenario):
            rep.hint("场景表里没有写线框在哪", "线框是做页面的输入，也是核对的基准。画好后在场景表末尾记下路径。")

    nxt = "v%d" % ((work_v or 0) + 1)
    rep.hint("下一版的版本号是 " + nxt, "输出新的一版时在“版本与改进说明”下加这一节，并同步到帮助角落。")
    return rep


# ---------------------------------------------------------------- 页面

class PageParser(HTMLParser):
    """收集带 id 的元素及其文字；帮助角落里的版本号、条目、链接；页面上的 data-req 标记。"""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.stack = []
        self.ids = {}
        self.help_count = 0
        self.help_depth = None
        self.version_text = []
        self.entries = set()
        self.reqs = {}
        self.links = []

    def in_help(self):
        return self.help_depth is not None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-proto") == "help" and not self.in_help():
            self.help_count += 1
            self.help_depth = len(self.stack)
        help = self.in_help()
        eid = a.get("id")
        if help:
            if a.get("data-entry"):
                self.entries.add(a["data-entry"].strip())
            if tag == "a" and a.get("href"):
                self.links.append(a["href"].strip())
        else:
            if eid:
                self.ids.setdefault(eid, [])
            for req in re.split(r"[\s,，、]+", a.get("data-req", "").strip()):
                if req:
                    self.reqs[req] = self.reqs.get(req, 0) + 1
        if tag not in VOID:
            self.stack.append({
                "tag": tag,
                "id": eid if (eid and not help) else None,
                "ver": help and a.get("data-proto") == "version",
            })

    def handle_data(self, data):
        for item in self.stack:
            if item["id"] is not None:
                self.ids[item["id"]].append(data)
            if item["ver"]:
                self.version_text.append(data)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break
        if self.help_depth is not None and len(self.stack) <= self.help_depth:
            self.help_depth = None


def parse_page(path):
    page = PageParser()
    page.feed(read_text(path))
    page.close()
    return page


def norm(parts):
    return re.sub(r"\s+", "", "".join(parts))


def check_page(page_path, record_dir):
    rep = Report("[页面] " + page_path)
    if not os.path.isfile(page_path):
        return die("找不到页面：" + page_path, "写页面的完整路径。")
    work_path = os.path.join(record_dir, WORK_NAME)
    if not os.path.isfile(work_path):
        return die("记录目录里没有 " + WORK_NAME, "先建记录，再核对页面。")
    work = parse_work(read_text(work_path))
    page = parse_page(page_path)

    if page.help_count == 0:
        rep.fail("页面里没有帮助角落",
                 "从 %s 复制片段放进页面，带 data-proto=\"help\"。它是原型里唯一允许的非功能元素。" % ASSETS)
    elif page.help_count > 1:
        rep.fail("页面里有 %d 个帮助角落" % page.help_count, "只留一个。")
    else:
        rep.ok("有帮助角落")

    version = latest_version(work)
    shown = norm(page.version_text)
    if version is None:
        rep.fail("工作记录里还没有版本", "先在“版本与改进说明”下写这一版，再把版本号同步到帮助角落。")
    elif shown != "v%d" % version:
        rep.fail("帮助角落显示的版本是“%s”，工作记录最新是 v%d" % (shown or "空", version),
                 "把帮助角落 data-proto=\"version\" 里的文字改成 v%d。" % version)
    else:
        rep.ok("版本号一致：v%d" % version)

    if version is not None:
        expected = set(work["versions"][-1][1])
        got = set(page.entries)
        missing = sorted(expected - got, key=lambda r: int(r[1:]))
        extra = sorted(got - expected, key=lambda r: int(r[1:]))
        if missing:
            rep.fail("改进说明里缺 " + "、".join(missing),
                     "这一版做过的条目，每条在帮助角落里加一个 <li data-entry=\"编号\">。")
        if extra:
            rep.fail("帮助角落多了记录里没有的条目：" + "、".join(extra),
                     "改进说明只写工作记录里这一版的条目。")
        if not missing and not extra and expected:
            rep.ok("改进说明和工作记录一致，共 %d 条" % len(expected))
        for ref in work["versions"][-1][1]:
            if page.reqs.get(ref, 0) == 0:
                rep.hint(ref + " 在页面上没有落点标记",
                         "做过的条目，在相关元素上加 data-req=\"%s\"。删掉功能的条目可以不标。" % ref)
        if not page.links or any(not l or l.startswith("<") for l in page.links):
            rep.hint("帮助角落里没有思路图的入口", "加一个指向总体思路图的链接。")
    return rep


def check_diff(old_path, new_path, record_dir):
    rep = Report("[改版比对] %s → %s" % (old_path, new_path))
    for path in (old_path, new_path):
        if not os.path.isfile(path):
            return die("找不到页面：" + path, "写上一版和这一版页面的完整路径。")
    work_path = os.path.join(record_dir, WORK_NAME)
    if not os.path.isfile(work_path):
        return die("记录目录里没有 " + WORK_NAME, "改版比对要用改动条目里的“涉及位置”。")
    work = parse_work(read_text(work_path))
    old, new = parse_page(old_path), parse_page(new_path)
    if not old.ids and not new.ids:
        return die("两个页面都没有带 id 的元素，没法比对",
                   "给页面的主要区域和控件加 id；比对只看带 id 的元素。")
    declared = set()
    for eid in work["order"]:
        for token in re.split(r"[,，、;；\s]+", work["entries"][eid]["fields"].get("涉及位置", "")):
            token = token.strip().lstrip("#")
            if token and not is_blank(token):
                declared.add(token)
    added = sorted(set(new.ids) - set(old.ids))
    removed = sorted(set(old.ids) - set(new.ids))
    changed = sorted(i for i in set(old.ids) & set(new.ids)
                     if norm(old.ids[i]) != norm(new.ids[i]))
    stray = [("#" + i, "上一版没有、这一版出现") for i in added]
    stray += [("#" + i, "上一版有、这一版没有") for i in removed]
    stray += [("#" + i, "内容变了") for i in changed]
    undeclared = [(i, what) for i, what in stray if i.lstrip("#") not in declared]
    if not stray:
        rep.ok("两个版本带 id 的元素没有变化")
    elif not undeclared:
        rep.ok("变化都在改动条目的“涉及位置”里，共 %d 处" % len(stray))
    else:
        for i, what in undeclared[:30]:
            rep.fail("%s：%s" % (i, what))
        if len(undeclared) > 30:
            rep.fail("……还有 %d 处" % (len(undeclared) - 30))
        rep.rows[-1] = (rep.rows[-1][0], rep.rows[-1][1],
                        "这些不在任何改动条目的“涉及位置”里。是清单外的改动就撤回；是有意的，就在对应条目的“涉及位置”里补上。改版在上一版上做清单内的改动，清单外保持原样。")
    rep.hint("只比对带 id 的元素，帮助角落里的变化不计", "没有 id 的区域变了查不出来；清单外区域再用浏览器截图比对一遍。")
    return rep


# ---------------------------------------------------------------- 自测

def _selftest_data():
    work = """# 工作记录：自测
## 登记
| 项 | 值 |
|---|---|
| 资料在哪 | 自测 |
## 改动条目
### R1 列表默认显示最近 7 天
- 类别：必做
- 确认：已确认
- 原话："一进来就看到这一周的"（Q2）
- 为了什么：省掉每次进来都改一次时间
- 做什么操作、看到什么变化：打开列表，时间筛选停在最近 7 天
- 涉及位置：#date-filter, #result-list
### R2 日期筛选放在列表右上
- 类别：默认执行
- 确认：AI 定的
- 为了什么：和筛选、搜索放在同一行
- 做什么操作、看到什么变化：筛选出现在列表右上
- 涉及位置：#toolbar
## 不做
- 不加分页：遇到时保持现有列表（Q3 / AI 加的）
## 版本与改进说明
### v1 - 2026-12-20
- R1 列表默认显示最近 7 天
- R2 日期筛选放在列表右上
## 进度
| 版本 | 状态 | 说明 |
|---|---|---|
| v1 | 待用户看 | |
"""
    source = """# 来源与决定：自测
原型：page.html
当前版本：v1
思路图：flow.html
## 来源
| 编号 | 是什么 | 在哪 | 日期 |
|---|---|---|---|
| S1 | 会议记录 | 自测 | 2026-12-17 |
## 要求
### Q2 一进来就看这一周
- 原句："一进来就看到这一周的"（S1，第 30 行）
- 为了什么：省掉每次进来都改一次时间
- 状态：已定
## 决定
| 编号 | 决定 | 状态 | 依据 |
|---|---|---|---|
| D1 | 列表页只放筛选和列表 | 已定 | Q2 |
## 框架
- 给谁看：开发
- 回答什么：列表页默认怎么显示
- 页面和分区（每项后跟依据）：列表页（D1）
- 主场景怎么走：进列表，看这一周
- 复用哪些已有页面：无
"""
    page = """<!doctype html><html><body>
<div id="toolbar"><input id="date-filter" data-req="R1" value="7d"><span data-req="R2">筛选</span></div>
<ul id="result-list" data-req="R1"><li>a</li></ul>
<aside data-proto="help"><details><summary>帮助</summary>
<div>版本 <span data-proto="version">v1</span></div>
<ul data-proto="notes"><li data-entry="R1">列表默认显示最近 7 天</li><li data-entry="R2">日期筛选放在列表右上</li></ul>
<div><a href="flow.html">总体思路图</a></div>
</details></aside>
</body></html>
"""
    page2 = page.replace("</body>", '<div id="extra">新东西</div></body>')
    page_nohelp = page.replace('<aside data-proto="help">', "<aside>").replace("</details></aside>", "")
    scenario = """# 场景表：自测
## 主场景
| 步 | 谁 | 什么情况下 | 做什么 | 看到什么 | 据此定什么 | 落在现有系统哪一屏 | 依据 |
|---|---|---|---|---|---|---|---|
| 1 | 使用者 | 打开列表 | 看列表 | 只有最近 7 天 | 不用每次改时间 | 列表页 | Q2 |
## 主路径之外
| 情况 | 发生什么 | 看到什么 |
|---|---|---|
| 没有数据 | 显示空状态 | 一句说明和一个入口 |
## 线框
- 线框在哪：selftest://wireframe
- 和用户对过的日期：2026-12-20
"""
    return work, source, page, page2, page_nohelp, scenario


def selftest():
    work, source, page, page2, page_nohelp, scenario = _selftest_data()
    tmp = tempfile.mkdtemp(prefix="prototype-design-selftest-")
    d = os.path.join(tmp, "record")
    os.makedirs(d)

    def write(name, text):
        p = os.path.join(tmp, name)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    write(os.path.join("record", WORK_NAME), work)
    write(os.path.join("record", SRC_NAME), source)
    write(os.path.join("record", SCENARIO_NAME), scenario)
    no_scenario = os.path.join(tmp, "no_scenario")
    os.makedirs(no_scenario)
    write(os.path.join("no_scenario", WORK_NAME), work)
    write(os.path.join("no_scenario", SRC_NAME), source)
    p1, p2, p3 = write("v1.html", page), write("v2.html", page2), write("nohelp.html", page_nohelp)
    bad_dir = os.path.join(tmp, "bad")
    os.makedirs(bad_dir)
    with open(os.path.join(bad_dir, WORK_NAME), "w", encoding="utf-8") as fh:
        fh.write(work.replace('- 原话："一进来就看到这一周的"（Q2）\n', ""))
    with open(os.path.join(bad_dir, SRC_NAME), "w", encoding="utf-8") as fh:
        fh.write(source)

    work_dup = work.replace(
        "### R2 日期筛选放在列表右上",
        "### R1 重复的条目\n- 类别：默认执行\n- 确认：AI 定的\n- 为了什么：同一条要求\n"
        "- 做什么操作、看到什么变化：同上\n- 涉及位置：#toolbar\n### R2 日期筛选放在列表右上")
    work_skip = work.replace(
        "### v1 - 2026-12-20\n- R1 列表默认显示最近 7 天\n- R2 日期筛选放在列表右上",
        "### v1 - 2026-12-20\n- R1 列表默认显示最近 7 天\n- R2 日期筛选放在列表右上\n"
        "### v3 - 2026-12-21\n- R2 日期筛选放在列表右上")
    work_v2 = work.replace(
        "### v1 - 2026-12-20\n- R1 列表默认显示最近 7 天\n- R2 日期筛选放在列表右上",
        "### v1 - 2026-12-20\n- R1 列表默认显示最近 7 天\n- R2 日期筛选放在列表右上\n"
        "### v2 - 2026-12-21\n- R2 日期筛选放在列表右上")
    source_v2 = source.replace("当前版本：v1", "当前版本：v2")
    work_mis = work.replace(
        "| v1 | 待用户看 | |",
        "| v1 | 待用户看 | |\n### v2 - 2026-12-21\n- R2 日期筛选放在列表右上")
    scenario_stale = scenario.replace("# 场景表：自测", "# 场景表：自测 v1")
    check_stale = "# 检查结果：自测 v1\n检查方式：非独立检查\n## 核了什么\n- 脚本全过，未发现不符。\n"

    def variant(name, files):
        path = os.path.join(tmp, name)
        os.makedirs(path)
        for fname, text in files:
            with open(os.path.join(path, fname), "w", encoding="utf-8") as fh:
                fh.write(text)
        return path

    dup_dir = variant("dup", [(WORK_NAME, work_dup), (SRC_NAME, source)])
    skip_dir = variant("skip", [(WORK_NAME, work_skip), (SRC_NAME, source)])
    mis_dir = variant("mis", [(WORK_NAME, work_mis), (SRC_NAME, source_v2)])
    stale_scen_dir = variant("stale_scen", [(WORK_NAME, work_v2), (SRC_NAME, source_v2),
                                            (SCENARIO_NAME, scenario_stale)])
    stale_check_dir = variant("stale_check", [(WORK_NAME, work_v2), (SRC_NAME, source_v2),
                                              (CHECK_NAME, check_stale)])

    with contextlib.redirect_stdout(io.StringIO()):
        cases = [
            ("记录齐全", check_record(d), 0),
            ("页面与记录一致", check_page(p1, d), 0),
            ("改版有清单外的变化", check_diff(p1, p2, d), 1),
            ("改版无变化", check_diff(p1, p1, d), 0),
            ("必做没有原话", check_record(bad_dir), 1),
            ("缺场景表", check_record(no_scenario), 1),
            ("条目编号重复", check_record(dup_dir), 1),
            ("版本号跳号", check_record(skip_dir), 1),
            ("版本节写错位置", check_record(mis_dir), 1),
            ("场景表停在旧版", check_record(stale_scen_dir), 1),
            ("检查结果旧且缺没核", check_record(stale_check_dir), 1),
            ("页面没有帮助角落", check_page(p3, d), 1),
            ("记录目录缺文件", check_record(os.path.join(tmp, "none")), 1),
            ("页面不存在", check_page(os.path.join(tmp, "nope.html"), d), 2),
        ]
    failed = 0
    for name, result, expected in cases:
        if isinstance(result, Report):
            code = result.code()
        else:
            code = result
        mark = "符合" if code == expected else "不符"
        if code != expected:
            failed += 1
            print("\n".join(r[0] + " " + r[1] for r in result.rows) if isinstance(result, Report) else "")
        print("[自测] %s：%s（期望退出码 %d，实际 %d）" % (name, mark, expected, code))
    print("[自测] %d 项，%d 项不符" % (len(cases), failed))
    for root, _, files in os.walk(tmp):
        for name in files:
            os.remove(os.path.join(root, name))
    for root, dirs, _ in os.walk(tmp, topdown=False):
        for name in dirs:
            os.rmdir(os.path.join(root, name))
    os.rmdir(tmp)
    return 1 if failed else 0


# ---------------------------------------------------------------- 入口

def usage():
    print(__doc__.strip())
    return 2


def main(argv):
    enc = (getattr(sys.stdout, "encoding", "") or "").lower().replace("-", "")
    if enc and enc not in ("utf8", "gbk", "cp936", "gb18030"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if len(argv) >= 2 and argv[1] == "selftest":
        return selftest()
    try:
        if len(argv) == 3 and argv[1] == "record":
            if not os.path.isdir(argv[2]):
                return die("找不到记录目录：" + argv[2], "写记录目录的完整路径，里面应有工作记录.md 和来源与决定.md。")
            return check_record(argv[2]).show()
        if len(argv) == 4 and argv[1] == "page":
            if not os.path.isdir(argv[3]):
                return die("找不到记录目录：" + argv[3], "写记录目录的完整路径。")
            return check_page(argv[2], argv[3]).show()
        if len(argv) == 5 and argv[1] == "diff":
            if not os.path.isdir(argv[4]):
                return die("找不到记录目录：" + argv[4], "写记录目录的完整路径。")
            return check_diff(argv[2], argv[3], argv[4]).show()
    except OSError as exc:
        return die("读文件失败：" + str(exc))
    return usage()


if __name__ == "__main__":
    sys.exit(main(sys.argv))

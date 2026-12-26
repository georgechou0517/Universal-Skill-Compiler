#!/usr/bin/env python3
"""Deterministic pre-check and post-compile verification for SKILL.md.

Pure standard library, Python 3.8+, runs on Windows / macOS / Linux.

Usage:
  python skill_check.py estimate <skill-dir-or-SKILL.md> [--json]
  python skill_check.py verify <source.md> <compiled.md> [--profile safe|balanced|aggressive] [--json]
  python skill_check.py selftest

Exit codes: 0 = no FAIL, 1 = verification FAIL, 2 = usage error.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile

CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
WORD_RE = re.compile(r"[A-Za-z0-9_]+")
FENCE_RE = re.compile(r"^```[^\r\n]*\r?\n(.*?)^```", re.M | re.S)
INLINE_CODE_RE = re.compile(r"`([^`\r\n]+)`")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)[^)]*\)")
MODAL_RE = re.compile(
    r"(?i)\b(?:must\s+not|mustn't|must|never|always|do\s+not|don't|should\s+not|should|required|shall)\b"
    r"|必须|禁止|严禁|不得|务必|一律|只能|不许|切勿|不要|应当|建议"
)
POLICY_LINE_RE = re.compile(r"^\s*(MUST_NOT|MUST|SHOULD_NOT|SHOULD|MAY)\b\s*(.*)$")
ANCHOR_RE = re.compile(r"//\s*([PRFK]\d{2,})\b")
ID_RE = re.compile(r"\b([PRFK]\d{2,})\b")
DEF_ID_RE = re.compile(r"^\s*(?:(?:RULE|POLICY|FLOW|KNOWLEDGE|INPUT|TOOL|DECISION|ERROR|OUTPUT)\s+)?([PRFK]\d{2,})\b")
FLAG_RE = re.compile(r"(?<![\w-])--[A-Za-z0-9][A-Za-z0-9_-]*")
PATH_RE = re.compile(r"(?<![\w/\\])(?:[\w.-]+[/\\])+[\w.-]+|(?<![\w/\\])[\w.-]+\.(?:py|sh|ps1|js|ts|md|json|ya?ml|txt|csv|toml|cfg|ini|exe|bat|cmd)\b")
HARD_NUM_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)+%?|(?<![\w.])\d+%")
SOFT_NUM_RE = re.compile(r"(?<![\w.])\d+(?![\w.])")
ENUM_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,}(?:_[A-Z0-9]+)*\b")
MARKER_MARK = "compiled by universal-skill-compiler"
CONTRACT_MARK = "CONTRACT:"
COMPILED_HEAD_RE = re.compile(r"<!--\s*compiled by\b")

FM_RE = re.compile(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", re.S)


def read_text(path):
    with io.open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read().replace("\r\n", "\n")


def resolve_skill_md(path):
    if os.path.isdir(path):
        for name in ("SKILL.md", "README.md"):
            cand = os.path.join(path, name)
            if os.path.isfile(cand):
                return cand
    if os.path.isfile(path):
        return path
    return None


def estimate_tokens(text):
    cjk = len(CJK_RE.findall(text))
    words = WORD_RE.findall(text)
    latin = sum(len(w) for w in words)
    other = max(0, len(text) - cjk - latin)
    return int(round(cjk * 1.0 + len(words) * 1.3 + other / 3.0))


def structure_stats(text):
    rows = [ln for ln in text.split("\n") if ln.count("|") >= 2]
    fences = len(FENCE_RE.findall(text))
    links = LINK_RE.findall(text)
    return {
        "table_rows": len(rows),
        "code_blocks": fences,
        "links": len(links),
        "structured": bool(len(rows) >= 2 or fences >= 1 or links),
    }


def modal_count(text):
    return len(MODAL_RE.findall(text))


def split_frontmatter(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def project(text):
    """Heuristic projection of the compiled token cost and the 3-axis value judgment."""
    _, body = split_frontmatter(text)
    src = estimate_tokens(text)
    items = hard_items(body)
    hard = estimate_tokens(" ".join(v for _, v in items))
    modal = modal_count(body)
    st = structure_stats(body)
    sections = 2 + (1 if modal else 0) + (1 if st["structured"] else 0) + (1 if modal >= 8 else 0)
    skeleton = 120 + 28 * sections
    prose = max(0, src - hard)
    proj = int(round(hard + prose * 0.65 + skeleton))
    saving = (src - proj) / float(src) * 100.0 if src else 0.0
    hard_share = hard / float(src) if src else 0.0
    if src < 1500 and not st["structured"]:
        verdict = "skip"
    elif saving < 5.0:
        verdict = "skip"
    elif saving < 18.0:
        verdict = "review"
    else:
        verdict = "compile"
    reasons = []
    if src < 1500 and not st["structured"]:
        reasons.append("原文仅约 %d tokens 且无表格/代码块/链接，编译骨架（约 %d tokens）占比过高" % (src, skeleton))
    else:
        reasons.append("预计产物约 %d tokens（骨架 %d，硬内容 %d，散文压缩后约 %d）" % (
            proj, skeleton, hard, max(0, proj - hard - skeleton)))
        if saving < 5.0:
            reasons.append("预计 Token 变化 %+.1f%%，节省不足以抵消结构改写成本" % (-saving))
    if hard_share >= 0.45:
        reasons.append("硬内容（代码块/表格/路径/数值）占比 %.0f%%，编译几乎不省 Token" % (hard_share * 100))
    if modal >= 20:
        reasons.append("情态语句 %d 条，规则显式化收益大，但 L2 语义自审必须逐条核对" % modal)
    elif modal >= 8:
        reasons.append("情态语句 %d 条，规则显式化有收益" % modal)
    if saving > 20:
        reasons.append("预计省 Token %.1f%%，上下文更短，执行更快" % saving)
    axes = {
        "speed": "无明显变化" if saving < 8 else ("小幅提速" if saving < 20 else "明显提速"),
        "fidelity": "中风险：硬内容占比 %.0f%%，必须跑 L1 确定性验证" % (hard_share * 100) if hard_share >= 0.45
        else ("中风险：情态语句 %d 条，必须做 L2 逐条核对" % modal if modal >= 20
              else "低风险：结构简单，L1 验证可兜底"),
        "token_savings": "压缩率 %+.1f%%（%d → %d tokens）" % (saving, src, proj),
    }
    return {
        "est_tokens": src,
        "hard_tokens": hard,
        "hard_share": round(hard_share, 2),
        "projected_tokens": proj,
        "projected_saving_pct": round(saving, 1),
        "skeleton_tokens": skeleton,
        "modal_statements": modal,
        "verdict": verdict,
        "axes": axes,
        "reasons": reasons,
    }


def estimate(skill_path):
    md = resolve_skill_md(skill_path)
    if not md:
        raise ValueError("no SKILL.md / README.md found: %s" % skill_path)
    text = read_text(md)
    st = structure_stats(text)
    pj = project(text)
    fm, _ = split_frontmatter(text)
    data = {
        "file": os.path.abspath(md),
        "chars": len(text),
        "est_tokens": pj["est_tokens"],
        "table_rows": st["table_rows"],
        "code_blocks": st["code_blocks"],
        "links": st["links"],
        "structured": st["structured"],
        "modal_statements": pj["modal_statements"],
        "frontmatter": fm is not None,
        "already_compiled": bool(COMPILED_HEAD_RE.search(text[:1200])),
        "verdict": pj["verdict"],
        "hard_tokens": pj["hard_tokens"],
        "hard_share": pj["hard_share"],
        "projected_tokens": pj["projected_tokens"],
        "projected_saving_pct": pj["projected_saving_pct"],
        "axes": pj["axes"],
        "reasons": pj["reasons"],
    }
    data["advice"] = {
        "skip": "预计优化后不会更快/更省，默认保留原文；用户明确要求时可强制编译（仍先备份、仍做验证）",
        "review": "预计收益边际，默认生成预览 (.skill-compiler/preview/SKILL.md) 等用户确认",
        "compile": "适合编译，先备份再走完整流程",
    }[pj["verdict"]]
    return data


def norm_ws(s):
    return re.sub(r"\s+", " ", s).strip()


def hard_items(body):
    """Collect tokens that must survive compilation verbatim."""
    items = []
    for block in FENCE_RE.findall(body):
        n = norm_ws(block)
        if n:
            items.append(("code_block", n))
    for span in INLINE_CODE_RE.findall(body):
        s = span.strip()
        if len(s) >= 2 and not s.startswith("```"):
            items.append(("inline_code", s))
    for target in LINK_RE.findall(body):
        items.append(("link_target", target))
    for m in FLAG_RE.finditer(body):
        items.append(("flag", m.group(0)))
    for m in PATH_RE.finditer(body):
        items.append(("path", m.group(0)))
    for line in body.split("\n"):
        if line.count("|") >= 2 and not re.match(r"^\s*\|?[\s:|-]+\|?\s*$", line):
            for cell in line.split("|"):
                cell = cell.strip()
                for m in HARD_NUM_RE.finditer(cell):
                    items.append(("num", m.group(0)))
                for m in ENUM_RE.finditer(cell):
                    if len(m.group(0)) >= 2:
                        items.append(("enum", m.group(0)))
    for m in HARD_NUM_RE.finditer(body):
        items.append(("num", m.group(0)))
    seen, out = set(), []
    for kind, val in items:
        key = (kind, val)
        if key not in seen:
            seen.add(key)
            out.append((kind, val))
    return out


def soft_numbers(body):
    vals = set(m.group(0) for m in SOFT_NUM_RE.finditer(body))
    return sorted(vals)


def linked_ids(compiled):
    referenced, defined = set(), set()
    for line in compiled.split("\n"):
        dm = DEF_ID_RE.match(line)
        if dm:
            defined.add(dm.group(1))
        for a in ANCHOR_RE.findall(line):
            defined.add(a)
    for m in ID_RE.finditer(compiled):
        referenced.add(m.group(1))
    return referenced, defined


def policy_lines(compiled):
    out = []
    for line in compiled.split("\n"):
        m = POLICY_LINE_RE.match(line)
        if m:
            modality = m.group(1)
            action = m.group(2).split("//")[0]
            out.append((modality, norm_ws(action).lower()))
    return out


def verify(source_text, compiled_text, profile="safe"):
    fails, warns, passes = [], [], []
    stats = {}

    src_fm, src_body = split_frontmatter(source_text)
    cmp_fm, cmp_body = split_frontmatter(compiled_text)

    if src_fm is None and cmp_fm is None:
        passes.append("frontmatter: 两边都没有，跳过（不新增）")
    elif src_fm != cmp_fm:
        fails.append("frontmatter 与原文不一致（必须逐字节照抄）")
    else:
        passes.append("frontmatter 逐字节一致")

    if MARKER_MARK in compiled_text and CONTRACT_MARK in compiled_text:
        passes.append("产物带头部标记与 CONTRACT 注释")
    else:
        fails.append("产物缺少编译标记或 CONTRACT 注释")

    compile_body = cmp_body if cmp_body else compiled_text
    hay = norm_ws(compile_body)
    raw = compile_body

    items = hard_items(src_body)
    missing = []
    for kind, val in items:
        probe = val if kind != "code_block" else val
        if probe in raw or norm_ws(probe) in hay:
            continue
        missing.append((kind, val))
    if missing:
        detail = "; ".join("%s:%s" % (k, v[:60]) for k, v in missing[:8])
        fails.append("硬内容丢失 %d 项 → %s" % (len(missing), detail))
    else:
        passes.append("硬内容全部保留（%d 项）" % len(items))
    stats["hard_items"] = len(items)
    stats["hard_missing"] = len(missing)

    miss_soft = [n for n in soft_numbers(src_body) if n not in raw]
    if miss_soft:
        warns.append("源文件里的独立整数未在产物出现（确认是否只是叙述编号）：%s" % ", ".join(miss_soft[:10]))
    else:
        passes.append("独立整数全部保留")

    referenced, defined = linked_ids(raw)
    dangling = sorted(i for i in referenced if i not in defined)
    if dangling:
        fails.append("悬空引用：%s" % ", ".join(dangling))
    else:
        passes.append("引用无悬空（%d 个 ID）" % len(referenced))
    stats["ids_referenced"] = len(referenced)

    pls = policy_lines(raw)
    acts = {}
    for modality, action in pls:
        acts.setdefault(action, set()).add(modality)
    conflicts = sorted(a for a, mods in acts.items() if ("MUST" in mods and "MUST_NOT" in mods)
                       or ("SHOULD" in mods and "SHOULD_NOT" in mods))
    if conflicts:
        warns.append("极性冲突（确认条件是否互斥）：%s" % "; ".join(c[:60] for c in conflicts[:5]))
    else:
        passes.append("无极性冲突")

    seen, dups = set(), []
    for modality, action in pls:
        key = (modality, action)
        if key in seen:
            dups.append("%s %s" % (modality, action[:50]))
        seen.add(key)
    if dups:
        warns.append("重复策略：%s" % "; ".join(dups[:5]))
    else:
        passes.append("无重复策略")

    src_modal = modal_count(src_body)
    cmp_modal = len(pls)
    stats["source_modal"] = src_modal
    stats["compiled_modal"] = cmp_modal
    if src_modal > 0 and cmp_modal == 0:
        fails.append("产物没有任何 POLICY/SAFETY 情态行，但源文件有 %d 条情态语句" % src_modal)
    elif cmp_modal < src_modal:
        warns.append("产物情态行 %d 少于源文件情态语句 %d，请逐条核对是否被合并或译文改写" % (cmp_modal, src_modal))
    else:
        passes.append("情态语句数 %d ≥ 源 %d" % (cmp_modal, src_modal))

    t_src = estimate_tokens(source_text)
    t_cmp = estimate_tokens(compiled_text)
    delta = (t_cmp - t_src) / float(t_src) * 100.0 if t_src else 0.0
    stats["src_tokens"] = t_src
    stats["cmp_tokens"] = t_cmp
    stats["delta_pct"] = round(delta, 1)
    if profile == "safe" and delta > 30:
        warns.append("Token 增长 %.1f%%（safe 允许保真，但请确认没有复述）" % delta)
    elif profile != "safe" and delta >= 0:
        warns.append("Token 变化 %.1f%%（%s 下未变小）" % (delta, profile))
    else:
        passes.append("Token 变化 %+.1f%%" % delta)

    return {
        "profile": profile,
        "fails": fails,
        "warns": warns,
        "passes": passes,
        "stats": stats,
        "result": "FAIL" if fails else ("WARN" if warns else "PASS"),
    }


def render_verify(res):
    lines = [
        "Profile: %s | Result: %s (FAIL %d / WARN %d)" % (
            res["profile"], res["result"], len(res["fails"]), len(res["warns"])),
    ]
    st = res["stats"]
    lines.append("Tokens: %d -> %d (%+.1f%%)" % (st["src_tokens"], st["cmp_tokens"], st["delta_pct"]))
    for f in res["fails"]:
        lines.append("  FAIL  " + f)
    for w in res["warns"]:
        lines.append("  WARN  " + w)
    for p in res["passes"]:
        lines.append("  PASS  " + p)
    return "\n".join(lines)


def render_estimate(d):
    lines = [
        "File: %s" % d["file"],
        "Est. tokens: %d (chars %d) | hard content: %d (%.0f%%)" % (
            d["est_tokens"], d["chars"], d["hard_tokens"], d["hard_share"] * 100),
        "Structure: table_rows=%d code_blocks=%d links=%d structured=%s" % (
            d["table_rows"], d["code_blocks"], d["links"], d["structured"]),
        "Modal statements: %d | frontmatter=%s | already_compiled=%s" % (
            d["modal_statements"], d["frontmatter"], d["already_compiled"]),
        "Projected: %d -> %d tokens (%+.1f%%)" % (
            d["est_tokens"], d["projected_tokens"], -d["projected_saving_pct"]),
        "Axes: speed=%s | fidelity=%s | savings=%s" % (
            d["axes"]["speed"], d["axes"]["fidelity"], d["axes"]["token_savings"]),
        "Reasons:",
    ]
    for r in d["reasons"]:
        lines.append("  - " + r)
    lines.append("Verdict: %s — %s" % (d["verdict"], d["advice"]))
    return "\n".join(lines)


def selftest():
    src = """---
name: demo
description: demo skill
---

# demo

## 内容

必须确认日期。禁止编造数据。如果用户没说时区，就问。
运行 `scripts/run.py --force` 获取，详见 [说明](references/guide.md)。

| 参数 | 取值 |
| --- | --- |
| ratio | 0.85 |
| 上限 | 50% |

```bash
python scripts/run.py --limit 10
```
"""
    good = """---
name: demo
description: demo skill
---

# demo

<!-- compiled by universal-skill-compiler v1 | profile=safe | engine=self -->
<!-- CONTRACT: 本文是技能指令规范。 -->

## GOAL

```text
GOAL 生成 demo
```

## POLICY

```text
MUST confirm(date) // P01
MUST_NOT fabricate(data) // P02
```

## RULES

```text
RULE R01
    WHEN timezone == MISSING
    THEN ask(timezone)
```

## FLOW

```text
FLOW F01 main
    ENFORCE P01
    APPLY R01
    RUN scripts/run.py --force
    WRITE out // TERMINAL
```

## KNOWLEDGE

```text
K01 [reference] 说明 references/guide.md
K02 [reference] | 参数 | 取值 | | ratio | 0.85 | | 上限 | 50% |
K03 [reference] python scripts/run.py --limit 10
```
"""
    bad_block = good.replace("python scripts/run.py --limit 10", "python scripts/run.py")
    bad_ref = good.replace("APPLY R01", "APPLY R02")
    bad_fm = good.replace("description: demo skill", "description: other")
    bad_conflict = good.replace("MUST_NOT fabricate(data) // P02", "MUST_NOT fabricate(data) // P02\nMUST fabricate(data) // P03")
    bad_nomodal = good.replace("MUST confirm(date) // P01", "confirm(date) // P01").replace(
        "MUST_NOT fabricate(data) // P02", "fabricate(data) // P02")

    cases = [
        ("good", good, "clean"),
        ("missing code block", bad_block, "硬内容"),
        ("dangling ref", bad_ref, "悬空"),
        ("frontmatter changed", bad_fm, "frontmatter"),
        ("conflict", bad_conflict, "极性"),
        ("no modal lines", bad_nomodal, "情态"),
    ]
    failures = 0
    for name, compiled, expect in cases:
        res = verify(src, compiled)
        if expect == "clean":
            ok = not res["fails"]
        else:
            ok = any(expect in msg for msg in res["fails"] + res["warns"])
        if not ok:
            failures += 1
        print("%s %-22s result=%s expect=%s" % ("OK  " if ok else "BAD ", name, res["result"], expect))
        if not ok:
            print(render_verify(res))
    est = estimate_tokens(src)
    if not (50 < est < 500):
        failures += 1
        print("BAD  token estimate out of range: %d" % est)
    if structure_stats(src)["structured"] is not True:
        failures += 1
        print("BAD  source with table/code should be structured")
    if failures:
        print("selftest FAILED (%d)" % failures)
        return 1
    print("selftest PASSED (6 cases)")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    args = [a for a in argv[2:] if not a.startswith("--")]
    flags = set(a for a in argv[2:] if a.startswith("--"))
    as_json = "--json" in flags
    try:
        if cmd == "estimate":
            if not args:
                print("usage: skill_check.py estimate <path>", file=sys.stderr)
                return 2
            data = estimate(args[0])
            print(json.dumps(data, ensure_ascii=False, indent=2) if as_json else render_estimate(data))
            return 0
        if cmd == "verify":
            if len(args) < 2:
                print("usage: skill_check.py verify <source.md> <compiled.md> [--profile safe]", file=sys.stderr)
                return 2
            profile = "safe"
            for i, a in enumerate(argv):
                if a == "--profile" and i + 1 < len(argv):
                    profile = argv[i + 1]
            for a in args:
                if a in ("safe", "balanced", "aggressive"):
                    profile = a
            if not os.path.isfile(args[0]) or not os.path.isfile(args[1]):
                print("file not found", file=sys.stderr)
                return 2
            res = verify(read_text(args[0]), read_text(args[1]), profile)
            print(json.dumps(res, ensure_ascii=False, indent=2) if as_json else render_verify(res))
            return 1 if res["fails"] else 0
        if cmd == "selftest":
            return selftest()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print("unknown command: %s" % cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

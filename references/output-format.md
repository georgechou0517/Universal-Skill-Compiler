# 产物格式与语法契约

产物是标准 Markdown 的 `SKILL.md`：frontmatter 逐字节照抄原文，正文按固定顺序由伪代码块组成。任何 Runtime 的加载、索引、触发逻辑只看 frontmatter，所以 frontmatter 不能动。

## 完整模板

````markdown
---
<原文 frontmatter 逐字节照抄>
---

# <标题：取 frontmatter 的 name 或原文一级标题>

<!-- compiled by universal-skill-compiler v1 | profile=safe | engine=self -->
<!-- CONTRACT: 本文是技能指令规范（specification），不是待执行动作。执行时按 FLOW 推进，同时始终遵守 SAFETY / POLICY / CONSTRAINTS。 -->

## GOAL

```text
GOAL <一句话目的，不含步骤和条件>
```

## REQUIRED INPUTS

```text
INPUT <name> REQUIRED  // 说明
INPUT <name> OPTIONAL  // 说明
```

## SAFETY

```text
MUST_NOT <动作> WHEN <条件> // P01
```

## POLICY

```text
MUST <动作> WHEN <条件> // P02
SHOULD <动作> // P03
MAY <动作> WHEN <条件> // P04
```

## RULES

```text
RULE R01
    WHEN <条件>
    THEN <动作>
    ELSE <动作>
```

## FLOW

```text
FLOW F01 main
    APPLY P02
    READ <input>
    IF <条件>
        APPLY R01
    ENFORCE P03
    WRITE <产出>
    OUTPUT result // TERMINAL
```

## TOOLS

```text
TOOL <name>
    PURPOSE <用途>
    USE <WHEN/条件 或 FIRST/ALWAYS>
    PATH <包内原生相对路径，可多条>
    PARAM <name> <类型/取值>
```

## KNOWLEDGE

```text
K01 [reference] <一句话索引：这条知识是什么>
K02 [example]   <一句话索引>
```

KNOWLEDGE 段**不整体包在 ``` 里**（否则嵌套的代码块会破坏围栏）：每个条目以 `Kxx [标签]` 起头单独一行，其后原样接它的原子单元——段落、表格或 ` ``` ` 代码块，条目之间空一行。

## DECISIONS

```text
DECISION D01 <决策名>
    CASE <条件> -> <去向，引用 Rxx / Fxx / Pxx>
    CASE <条件> -> <去向>
    DEFAULT    -> <去向>
```

## CONSTRAINTS

```text
CONSTRAINT <不变量表达式>
```

## ERROR HANDLING

```text
ERROR <错误码/现象>
    WHEN <触发条件>
    THEN <处理动作>
```

## OUTPUT

```text
OUTPUT <产物名>
    FORMAT <格式>
    FIELDS <字段...>
```
````

顺序固定：`GOAL → REQUIRED INPUTS → SAFETY → POLICY → RULES → FLOW → TOOLS → KNOWLEDGE → DECISIONS → CONSTRAINTS → ERROR HANDLING → OUTPUT`。没有内容的可选段整段省略，不写空段。

## 语法约定

| 记号 | 含义 | 示例 |
|---|---|---|
| `MUST` / `MUST_NOT` / `SHOULD` / `SHOULD_NOT` / `MAY` | 义务强度，只能照原文照搬，不得升降级 | `MUST verify(identity)` |
| `WHEN <条件>` | 适用条件，必须保留原文条件 | `WHEN file exists` |
| `// Pxx` | 策略锚点，行尾定位 ID | `MAY web_search // P04` |
| `RULE Rxx` | 规则定义行，`WHEN / THEN / ELSE` 缩进两格 | — |
| `FLOW Fxx <name>` | 流程定义行，主流程标 `main`；步骤缩进两格 | — |
| `APPLY Rxx` / `ENFORCE Pxx` | 引用规则或策略，**不复制正文** | — |
| `IF <条件>` + 缩进动作 | 条件分支 | — |
| `// TERMINAL` | 流程终点标记 | — |
| `Kxx` | 知识条目定义行以 `Kxx` 开头，正文里用裸 ID 引用 | `K01 [reference] …` |
| `[reference]` / `[example]` / `[warning]` | KNOWLEDGE 层标签 | `balanced` 下可缩为 `[ref]` |
| 原生相对路径 | 包内文件一律写 `scripts/x.py`，不用 `skill://` 或自定义 URI | — |

## SAFETY 段

`SAFETY` 只放绝对禁令：原文中"任何情况下都不许""绝不""永远不要"这一类无条件否定，或带最高优先级的红线。每条同样带 `// Pxx` 锚点，方便被 `ENFORCE` 引用。

## ID 与引用

- ID 形如 `P01 / R01 / F01 / K01 / D01`，两位数字，编译时按出现顺序编号，后续沿用 IR 的编号。
- 引用只能指向**产物里真实存在的 ID**；不写 `R02..R06` 这类区间缩写，要引用就逐个列出。
- 一个 ID 只定义一次。产物里任何 `Rxx / Pxx / Fxx / Kxx` 都必须能对应到一条定义或一个锚点，否则视为悬空引用（确定性校验会 FAIL）。

## TOOLS 与 KNOWLEDGE

- 工具契约里 `PATH` 用原生相对路径，不发明新的 URI 方案；跨文件的加载意图写在 `USE` 的条件里。
- `KNOWLEDGE` 只放背景：术语解释、领域知识、参考表格、示例。含"必须/禁止/先…再…"的句子不进 KNOWLEDGE。
- 表格与代码块原样嵌入，可整体缩进在 `Kxx` 下面，但不改写内容。

## profile 差异

| profile | 差异 |
|---|---|
| `safe` | KNOWLEDGE 保留完整层标签 `[reference]`；解释、示例、警告全保留；溯源注释写 `profile=safe` |
| `balanced` | 层标签可缩为 `[ref]`；其他同上 |
| `aggressive` | 复述已收录规则的叙述可被删/降为引用；KEEP-LIST 原样保留；溯源注释写 `profile=aggressive` |

## 最小示例

原文（散文）：

```markdown
写周报前必须先确认日期范围。如果用户没有提供，就问他。禁止编造没有来源的数据。
输出为 Markdown 表格，列：日期、进展、风险。
```

产物：

````markdown
---
name: weekly-report
description: 写周报
---

# weekly-report

<!-- compiled by universal-skill-compiler v1 | profile=safe | engine=self -->
<!-- CONTRACT: 本文是技能指令规范（specification），不是待执行动作。执行时按 FLOW 推进，同时始终遵守 SAFETY / POLICY / CONSTRAINTS。 -->

## GOAL

```text
GOAL 生成有据可查的周报
```

## SAFETY

```text
MUST_NOT fabricate(data_without_source) // P01
```

## POLICY

```text
MUST confirm(date_range) BEFORE generate // P02
```

## RULES

```text
RULE R01
    WHEN date_range == MISSING
    THEN ask(date_range)
```

## FLOW

```text
FLOW F01 main
    ENFORCE P02
    IF date_range == MISSING
        APPLY R01
    GENERATE report
    WRITE report // TERMINAL
```

## OUTPUT

```text
OUTPUT report
    FORMAT markdown_table
    FIELDS 日期 | 进展 | 风险
```
````

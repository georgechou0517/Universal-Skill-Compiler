# IR 与第一性原理

IR（中间表示）只是编译期草稿，写到 `<skill-dir>/.skill-compiler/ir.md`。Runtime 不会读它；它的作用是把"理解"和"重写"分开，避免一边读一边改导致丢规则。

## 11 类正交对象

| 对象 | 装什么 | 不装什么 |
|---|---|---|
| `GOAL` | 一句话目的（做什么、为什么） | 步骤、条件、约束 |
| `INPUTS` | 外部契约：必需/可选输入 | 行为规则 |
| `POLICY` | 义务的第一性载体：`MUST / MUST NOT / SHOULD / SHOULD NOT / MAY`，可带 `WHEN` | 流程步骤 |
| `CONSTRAINT` | 状态/产物不变量（只在无法写成 POLICY 时用） | 过程描述 |
| `RULE` | 条件→动作映射：`WHEN / THEN / ELSE` | 无条件的规则（无条件归 POLICY） |
| `DECISION` | 互斥分支：`CASE` | 顺序流程 |
| `FLOW` | 执行顺序，步骤引用规则 ID，不复制正文 | 规则原文 |
| `TOOL` | 工具契约：用途、何时用、路径、参数 | 调用示例的散文 |
| `KNOWLEDGE` | 纯背景、参考、表格、代码块 | 任何规则/约束/步骤 |
| `OUTPUT / ERROR` | 产物契约与异常契约 | 背景知识 |
| `RESOURCES` | 包内文件引用（原生相对路径） | 包外路径 |

每条 IR 条目至少带三样：类型、内容、出处（原文来源行号或小节名，便于 L2 对照）。写不出来源的行就是幻觉，删掉。

## 第一性三原则

1. **唯一表示**：每条语义只存在于一个对象里。
   - 义务优先进 `POLICY`；能用 POLICY 表达的不写 `CONSTRAINT`。
   - `FLOW` 里写 `APPLY R03` / `ENFORCE P05`，不把 R03/P05 的正文再抄一遍。
   - 同一句规则同时出现在 POLICY 与 KNOWLEDGE 时，删 KNOWLEDGE 里那份。
2. **不冲突**：同一个谓词核心不能同时 `MUST` 与 `MUST NOT`，也不能反转原文极性；例外只有条件明确互斥（`WHEN A` vs `WHEN not A`）。
3. **正交**：任何对象不复述其他对象。`GOAL` 不复述 description；`FLOW` 不复述 POLICY/RULE 正文；`KNOWLEDGE` 不夹带规则。

判定"是否同一谓词"：把动作写成"动词 + 具体对象"（如 `delete output_dir`、`ask missing_information`）。不要用 `agent / user / skill / task / system` 这类空泛主体做谓词核心，否则会把两条无关规则误判成冲突。

## 解析细则

### 情态优先于版式

先判句子情态，再判它在版式上像什么：

| 原文写法 | 应归类 |
|---|---|
| "禁止在未确认时删除文件"（哪怕写在编号步骤第 3 条里） | `POLICY: MUST NOT delete(files) WHEN not confirmed` |
| "如果用户说中文，就用中文回复" | `RULE R01: WHEN lang(user)==zh THEN respond(zh)` |
| "第一步：读取配置；第二步：校验" | `FLOW F01` |
| "背景：本工具基于 XX 协议" | `KNOWLEDGE` |
| "输出必须是 JSON，含 a、b 两个字段" | `OUTPUT` +（必要时）`CONSTRAINT` |
| "出现 401 时提示用户重新登录" | `ERROR` 或 `RULE`（能被 WHEN/THEN 表达就归 RULE） |

### 原子语义单元

表格、代码块、列表项、完整段落是原子单元，整块搬进 IR，不按句号切分。

- `199 * 0.85` 不能被拆成两段；`calculator.py`、`--force`、`https://…` 不能被句号/斜杠截断。
- markdown 链接保持 `[text](path)` 原形式，不改写成纯文本。
- 表格整行保留，行内数值与枚举一个不丢。

### 歧义与冲突

- 原文一句话同时含义务和步骤（"检查文件存在，不存在就创建"）：拆成 `RULE`（条件→动作）与 `FLOW` 步骤引用该 RULE。
- 原文自相矛盾（一处 MUST、一处 MUST NOT，且条件不互斥）：两行都保留，各自入 POLICY，并在汇报中列为"原文冲突"，不擅自裁决。
- 原文缺失关键信息（"用合适的超时时间"）：保留原文措辞，不打补丁造数字，把该项写进 `UNRESOLVED`。

## IR 草稿格式（写进 `.skill-compiler/ir.md`）

照抄这个结构，没有内容的段省略：

```text
# IR — <skill name>  (source: SKILL.md @ <hash或日期>)

## META
name: ...
description: ...   # 与 frontmatter 原文一致

## GOAL
- <一句话>

## INPUTS
- <name> REQUIRED|OPTIONAL // 说明          [src: L12]

## POLICY
- P01 MUST verify(input) WHEN ...            [src: L18]
- P02 MUST NOT ask(secret)                    [src: L20]

## RULES
- R01 WHEN ... THEN ... ELSE ...             [src: L24]

## FLOW
- F01 main
  1. 引用 P01
  2. IF ... THEN APPLY R01

## TOOL
- name / purpose / use-when / path / params  [src: L40]

## KNOWLEDGE
- K01 <原子单元：段落 / 表格 / 代码块>       [src: L52]

## OUTPUT / ERROR / CONSTRAINTS / DECISIONS
- ...

## RESOURCES
- scripts/foo.py (原生相对路径)

## UNRESOLVED
- <歧义项 + 需要用户确认的问题，最多 3 条>
```

IR 的 ID 编号（P01、R01、F01、K01…）在渲染产物时原样沿用，这样 L1 检查里的引用能一一对应。

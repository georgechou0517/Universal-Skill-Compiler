---
name: universal-skill-compiler
version: 26.12.1
description: 把任意 Agent Skill（SKILL.md）就地"编译"成规则显式、伪代码化的 AI 原生 Skill——编译器就是你本人（当前 Agent 的模型），不需要外部 LLM、不需要 API Key、不依赖任何平台或 CLI。当用户说"优化/编译/压缩/重构我的 skill""SKILL.md 太长太散、指令遵循不稳定、换个模型就不听话""让 skill 更省 token 更可靠""这个 skill 值得编译吗"，或直接丢来一个 skill 文件夹 / SKILL.md 时使用。Compile, compress or refactor any agent SKILL.md into explicit pseudocode, with no external model or platform.
agent_created: true
---

# Universal Skill Compiler（任意 Agent 自编译版）

## 这是什么

把你手里的 `SKILL.md` 从"给人读的散文"重写成"给 AI 执行的指令规范"：目标、禁令、条件规则、执行流各归其位，一条语义只出现一次。

它与"外包给某个编译器的 skill"的区别只有一点，也最关键：

> **编译器不是外部工具，而是你——当前读这份 SKILL.md 的模型本身。**

所以它没有安装步骤、没有 API Key、没有平台依赖：任何能读写文件的 Agent（Claude Code、Codex、Cursor、WorkBuddy、Capy、OpenClaw、TeleAgent……）都能直接跑。`scripts/skill_check.py` 只是可选的确定性校验器（纯 Python 3.8+ 标准库）；连 shell 都没有的 Agent 也能按 `references/verification.md` 手工完成同样的检查。

输入是标准 Skill 包，输出还是标准 Skill 包：`scripts/`、`references/`、`assets/` 一字不动，任何 Runtime 照常加载。

## 六条设计原则（源自第一性原理，不是"精简一下"）

| 原则 | 落地要求 |
|---|---|
| Standard In / Standard Out | 只改 `SKILL.md`，其它文件原样保留；frontmatter 逐字节不变 |
| IR Internal Only | 先抽中间表示（IR），再渲染产物；IR 只作编译期草稿，Runtime 无感知 |
| 同构执行 | 当前 Agent 依次扮演解析器 → 优化器 → 生成器 → 验证器，四个角色分步做，不混在一起 |
| Deterministic Guard | 不信任"我改得没问题"：数值、路径、命令、禁令必须由确定性检查兜底 |
| Semantic Preservation | 三层验证（Guard / L1 确定性 / L2 语义自审）任一不过就不发布，回滚备份 |
| 不编译也是合法输出 | 短小紧凑的 skill 编译只会增加开销，预检判 `skip` 时默认保留原文 |

目标函数只有一个——**效果成本比**：`执行效果（指令遵循 × 语义保真 × 资源可定位）/ Token 成本`。任何让"效果"变差的压缩都不叫优化。

## 五条红线（任何 Token 优化不得越过）

1. **不发明**：IR 和产物里的每条规则都必须能在原文找到出处；原文没有的内容一律不写，有歧义写进 `UNRESOLVED` 交回用户。
2. **不弱化、不翻转**：`MUST` 不得变成 `SHOULD`/`MAY`，`MUST NOT` 不得变成 `MUST`，`SHOULD` 不得被强化成 `MUST`；条件（`WHEN`）不得删改到改变适用范围。
3. **硬内容原样保留**：数值、枚举、区间、文件路径、命令、参数标志、表格行、代码块、链接目标、错误格式、触发词——这是指令遵循的杠杆，必须逐字出现。
4. **只动 `SKILL.md`**：`scripts/`、`references/`、`assets/` 不改不删不搬；frontmatter 不改一个字节。
5. **先备份，验证不过就回滚**：编译前必须把源文件存到 `.skill-compiler/source/SKILL.md`；验证 `FAIL` 时恢复备份，不要把半成品留在原地。

## 工作流

### 第 0 步：定位与幂等恢复

确认目标路径（技能文件夹或 `SKILL.md`）。若目标是 marketplace/他人维护的技能，先提醒会随更新被覆盖，建议复制一份再编译（除非用户明确要求原地改）。

幂等规则（处理"编译产物再编译"）：

- 目标目录下已有 `.skill-compiler/source/SKILL.md` → **以它为源**，本次产出覆盖 `SKILL.md`，但不再覆盖 source 备份。
- `SKILL.md` 头部带 `compiled by universal-skill-compiler`（或别的编译器）标记却没有 source 备份 → **停止**，告诉用户找不到原文，无法保证保真。

备份（没有 source 备份时做）：

```bash
mkdir -p "<skill-dir>/.skill-compiler/source" && cp "<skill-dir>/SKILL.md" "<skill-dir>/.skill-compiler/source/SKILL.md"
```

### 第 1 步：价值预检（决定值不值得编译——这一步最重要）

编译不是越编越好。先判断"编完会不会**更快、功能更完整、更省 tokens**"，判不出来就保留原文。

```bash
python "<skill-dir>/scripts/skill_check.py" estimate "<skill-dir>"
```

没有 shell 时按同一规则手工估算（口径见 `references/verification.md` 第一节）。预估模型是启发式的：把原文 Token 拆成**硬内容**（代码块 / 表格 / 路径 / 数值 / 枚举）与**散文**，产物约等于 `硬内容 + 散文 × 0.65 + 骨架常数`，骨架约 `120 + 28 × 段数`（段数由是否有情态语句、是否有结构、情态是否 ≥ 8 推算）。

它同时给出三轴判断，汇报时必须一起说：

| 轴 | 判据 | 怎么讲给用户 |
|---|---|---|
| 速度 | 预计 Token 降幅 < 8% 无明显变化；8–20% 小幅提速；> 20% 明显提速 | 上下文更短 → 每轮注入更少 → 推理更快 |
| 功能完整 | 硬内容占比 ≥ 45% 或情态语句 ≥ 20 条 → 中风险；否则低风险 | 中风险时必须跑 L1 脚本验证 + L2 逐条核对；低风险可依赖 L1 兜底 |
| 省 Token | 预计压缩率（负数=变大） | 变大了就如实说变大，不粉饰 |

判定与动作：

| 条件 | 建议 | 含义 |
|---|---|---|
| 估算 < 1500 tokens 且无表格 / 代码块 / 链接 | `skip` | 骨架占比过高，编完更贵 |
| 预计压缩率 < 5%（含变大的情况） | `skip` | 省不下 Token，速度无收益，不如保留原文 |
| 预计压缩率 5%–18% | `review` | 收益边际，默认只出预览 |
| 预计压缩率 > 18% | `compile` | 值得编译，先备份再走完整流程 |

**用户强制编译**：用户说"强制编译 / 我知道会变贵也要试 / 就想看效果"时，不受上面判定限制，直接走第 2–7 步——但**仍然先备份、仍然做三道验证**；如果验证 FAIL，照旧回滚并把失败项说清楚。

**`skip` 的处理方式（预设结论是"保留原文"，但仍给用户否决权）**：先明确告诉用户预检为什么判"不值得编"（把 `reasons` 翻成人话：骨架多大、硬内容占比多少、预计省多少），若用户坚持，可以强制编译。然后给四个选项等用户选，不要替用户选 B：

| 选项 | 做法 | 适用 |
|---|---|---|
| A. 保留原文件（推荐） | 什么都不改，给出 `skip` 理由 | 短小紧凑的 skill |
| B. 强制编译 | 继续走第 2–7 步，原地覆盖，仍先备份 | 用户明确想试 |
| C. 先补内容再编译 | 补适用场景 / 边界条件 / 示例，再预检 | 想让编译真正有价值 |
| D. 只看不改 | 产物写到 `.skill-compiler/preview/SKILL.md`，确认后再替换 | 想先看效果 |

**`review` 的处理方式**：默认按 D（预览）走完整流程，把对比结果给用户后再决定是否替换。
**`compile` 的处理方式**：正常走完整流程，原地替换。

### 第 2 步：解析成 IR（先写 IR，再写产物）

把原文语义拆进 11 类正交对象，写到 `.skill-compiler/ir.md`（草稿，不进入 Runtime 上下文）：

```text
GOAL 目的 | INPUTS 外部契约 | POLICY 义务（MUST/MUST_NOT/SHOULD/SHOULD_NOT/MAY）
CONSTRAINT 不变量 | RULE 条件→动作 | DECISION 互斥分支 | FLOW 执行顺序
TOOL 工具契约 | KNOWLEDGE 纯背景 | OUTPUT/ERROR 产物与异常 | RESOURCES 资源引用
```

解析三条铁律（详见 `references/ir-and-principles.md`）：

1. **唯一表示**：每条语义只归一个对象（义务优先进 POLICY；FLOW 用 ID 引用规则，不复制正文）。
2. **不冲突**：同一谓词核心不同时 `MUST` 与 `MUST NOT`，除非条件明确互斥。
3. **正交**：GOAL 不复述 description，FLOW 不复述 POLICY/RULE 正文，KNOWLEDGE 不夹带规则。

解析细则：

- 表格、代码块、列表项是**原子语义单元**，整块保留，不按句号切碎（`0.85`、`calculator.py` 不能被截断）。
- 只有背景知识进 KNOWLEDGE；带"必须 / 禁止 / 如果 / 先…再…"的句子不是知识，是 POLICY / RULE / FLOW。
- 编号列表里的"禁止 X"是禁令，不是执行步骤：先判情态，再判是否属流程。
- 拿不准的语义写进 IR 的 `UNRESOLVED` 段，编译完成后向用户确认（最多 3 条），不要擅自猜测成硬规则。

### 第 3 步：按 Profile 压缩

默认 `safe`，用户明确想要更短时才用 `balanced` 或 `aggressive`：

| Profile | 允许做什么 |
|---|---|
| `safe`（默认） | 只做结构化重排，不删任何原文信息（解释、示例、警告全部保留） |
| `balanced` | 可删"已被 POLICY/RULE/CONSTRAINT 捕获、纯复述"的冗长叙述；不得删约束的理由、不得删具体值 |
| `aggressive` | 叙述性文字可压缩到引用或删除（前提是规则已收录）；**KEEP-LIST 任何 profile 都不可删** |

KEEP-LIST：数值、枚举、区间、路径、命令、标志、表格行、代码块、错误格式、触发词、全部 MUST/MUST NOT 语义。

### 第 4 步：渲染成产物

按 `references/output-format.md` 的固定模板与语法写产物，段落顺序固定：`GOAL → REQUIRED INPUTS → SAFETY → POLICY → RULES → FLOW → TOOLS → KNOWLEDGE → DECISIONS → CONSTRAINTS → ERROR HANDLING → OUTPUT`（无内容的可选段不出现）。产物开头必须有编译溯源注释与 `CONTRACT:` 注释。

- 原地模式：写入 `<skill-dir>/SKILL.md`（先写 `SKILL.md.tmp` 再替换，避免写一半）。
- 预览模式（`review` 或选项 D）：写入 `<skill-dir>/.skill-compiler/preview/SKILL.md`，不动原文件。

### 第 5 步：三层验证（发布前必做）

```bash
python "<skill-dir>/scripts/skill_check.py" verify "<skill-dir>/.skill-compiler/source/SKILL.md" "<产物路径>" --profile safe
```

脚本会做 L1 确定性检查：frontmatter 逐字节一致、代码块/行内代码/路径/链接/标志/枚举保留、悬空引用、重复与极性冲突、情态语句数量对比、Token 增长。任一项 `FAIL` 就回到第 2–4 步修正（最多重试 2 次）；仍失败则恢复备份并如实报告失败。无 shell 时按 `references/verification.md` 的手工清单逐项核对。

L2 语义自审（你本人做，逐条对照原文与产物）：

- 每一条 `MUST / MUST NOT / 禁止 / 必须` 都能在产物 POLICY 或 SAFETY 里找到对应行？
- 每条条件的触发条件（WHEN）没被改宽、改窄或丢弃？
- 有没有把原文的"建议"写成"必须"，或把"必须"写成"建议"？
- 有没有凭空多出来的规则（幻觉）？有没有在 KNOWLEDGE 里剩下规则？
- 原文的解释性警告、示例、注意事项是否还在（`safe` profile 下必须全在）？

L1/L2 只能证明"没丢"，证明不了"更好"。L3 对比测试要按第 6 步先问用户，不擅自开跑。

### 第 6 步：询问是否做对比测试（必问，不擅自开跑）

编译产物落地后，先问用户一句：

> 要不要做一次编译前后的对比测试？（可以不做；做的话可以指定测试内容——任务、提示词、评分点都行）

三种答复，三种处理：

| 用户答复 | 做法 |
|---|---|
| 不做 | 跳过测试，直接进第 7 步；汇报里写明"未做对比测试" |
| 做，且给了测试内容 | 严格按用户给的测试内容跑，细节见 `references/comparison-test.md` |
| 做，但没给测试内容 | 按该 skill 的主功能**自拟一个简单、省 token 的测试**：一个代表性任务 + 1–3 个可检查的评分点；不联网、不调用付费外部服务；提示词尽量短 |

对比方式：用**同一模型、同一提示词、同一任务**，分别跑编译前（`.skill-compiler/source/SKILL.md`）与编译后（`SKILL.md`）两个版本，记录"输入 Token / 产出是否符合规则 / 耗时"三项，做成表格。

### 第 7 步：交付汇报（必须带告知）

按此顺序说清：**是否成功（FAIL 不许说"基本成功"）→ Token 前后变化 → 改了什么 → 备份路径与回滚命令 → 遗留 UNRESOLVED → 对比测试结果（做了附数据，没做写"未做"）→ 告知声明**。

```bash
# 回滚
cp "<skill-dir>/.skill-compiler/source/SKILL.md" "<skill-dir>/SKILL.md"
```

**无论是否做了对比测试，这段告知都必须原样出现**（做了就放在对比数据下方，没做就放在汇报末尾）：

> 说明：本次优化效果仅供参考。实际使用体验与模型、思考等级、harness、峰谷计价、任务复杂度、提示词等因素都有关系，实际效果可能不同。

汇报模板：

> 已处理 `<skill 名>`：预检 `<compile/review/skip>`，profile `<safe/balanced/aggressive>`，引擎 = 当前 Agent 自身（无外部 LLM）。估算 Token 从 `<A>` 变为 `<B>`（`<±x%>`），确定性校验 `<PASS/FAIL>`（`<n>` 失败 / `<m>` 提醒）。原文备份在 `<路径>`，回滚：`<命令>`。
>
> **后台实测对比**（未做则写"未做对比测试"）
>
> | 指标 | 编译前 | 编译后 | 变化 |
> |---|---|---|---|
> | 规则命中（评分点） | `<x>/<n>` | `<x>/<n>` | `<±>` |
> | 输入 Token | `<A>` | `<B>` | `<±x%>` |
> | 耗时 | `<t1>` | `<t2>` | `<±x%>` |
>
> 说明：本次优化效果仅供参考。实际使用体验与模型、思考等级、harness、峰谷计价、任务复杂度、提示词等因素都有关系，实际效果可能不同。

## 常见情形

| 情况 | 处理 |
|---|---|
| 没有 shell / 无法运行 Python | 按 `references/verification.md` 手工完成预检与验证，结论一样要写清 PASS/FAIL |
| 原文没有 frontmatter | 不添加；产物同样不加 |
| 原文已是伪代码编译产物 | 有 source 备份则从备份重编；没有则退出并说明 |
| 原文有多个 Flow（主流程 + 子流程） | 每个流程一段 `FLOW Fxx 名称`，主流程标 `main` |
| 原文规则互相矛盾 | 不擅自裁决：两行都保留，在汇报里列为"原文冲突"提醒用户 |
| 用户想要"更短"而不是"更好执行" | 说明收益来源是冗余叙述而非压缩规则；不要为了短删 KEEP-LIST 内容 |
| 编译后 Token 变大 | 如实报告；`safe` 下允许（保真优先），并建议换 `balanced` 或保留原文 |

## 资源

- `references/ir-and-principles.md`：11 类 IR 对象、第一性三原则、解析与冲突判定细则。
- `references/output-format.md`：产物模板、伪代码语法、ID 锚点规则、TOOLS/KNOWLEDGE 写法。
- `references/verification.md`：预检口径、L1 确定性检查项、无脚本时的手工清单。
- `references/comparison-test.md`：编译前后对比测试的步骤、自拟测试的写法、数据表与告知模板。
- `scripts/skill_check.py`：预检 + 确定性验证器，`estimate` / `verify` / `selftest` 三个子命令，纯标准库。
- `README.md`：面向用户的说明与示例。

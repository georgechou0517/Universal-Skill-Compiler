# Universal Skill Compiler

**Version 26.12.1** — YY.MM.N: year 2026, December, 1st update. · 版本 26.12.1：2026 年 12 月第 1 次更新 · Версия 26.12.1: 2026 год, декабрь, обновление №1.

**[简体中文](#zh)** · **[English](#en)** · **[Русский](#ru)** · **[MIT License](#license-full)**

<a id="zh"></a>

## 简体中文

[简介](#zh-intro) · [功能介绍](#zh-features) · [原理介绍](#zh-principles) · [MIT 许可证](#zh-license)

<a id="zh-intro"></a>

### 简介

Universal Skill Compiler 是一个通用的 Agent Skill 优化器：把任意 `SKILL.md` 从「给人读的散文」重写成「给 AI 执行的指令规范」——目标、禁令、条件规则、执行流各归其位，一条语义只出现一次。

它与 ASC（AI-Native Skill Compiler）等工具最大的区别只有一点，也最关键：**编译器就是当前读这份文档的 Agent（模型）本身**。没有外部 LLM、不需要 API Key、不用安装 CLI、不绑定任何 Agent 平台。任何能读写文件的 Agent（Claude Code、Codex、Cursor、WorkBuddy、Capy、OpenClaw、TeleAgent 等）都能直接使用。

输入是标准 Skill 包，输出仍是标准 Skill 包：`scripts/`、`references/`、`assets/` 一字不动，`frontmatter` 逐字节不变，任何 Runtime 照常加载。

设计思路参考了 TeleAI《星辰超级智能体》团队的 [AI-Native Skill Compiler（ASC）](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler)（官方 GitHub 仓库：[TeleAI-TeleAgent/ai-native-skill-compiler](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler)）；本技能包的文本与脚本全部独立原创，**不含上游任何代码**，也不调用上游工具。

<a id="zh-features"></a>

### 功能介绍

| 功能 | 说明 |
|---|---|
| 价值预检 | 预测编译后的 Token 成本，判断编完是否**更快、功能更完整、更省 token**（速度 / 功能完整 / 省 Token 三轴 + 给出理由），判定 `compile` / `review` / `skip`；判 `skip` 时默认保留原文 |
| 决策门 | 判 `skip` 时给出四个选项（保留 / 强制编译 / 先补内容 / 只看预览），不擅自替用户做决定；用户明确要求可随时强制编译（仍先备份、仍做验证） |
| 语义解析 | 把原文拆进 11 类正交 IR 对象：GOAL / INPUTS / POLICY / CONSTRAINT / RULE / DECISION / FLOW / TOOL / KNOWLEDGE / OUTPUT·ERROR / RESOURCES |
| 分级压缩 | `safe`（默认，无损重排）/ `balanced` / `aggressive`；数值、枚举、路径、命令、标志、表格、代码块与全部禁令永不删除 |
| 伪代码渲染 | 固定段落顺序 + 伪代码语法 + ID 锚点；产物开头带编译溯源注释与 `CONTRACT` 注释 |
| 三层验证 | L1 确定性脚本检查 → L2 Agent 语义自审 → L3 编译后先询问用户是否做对比测试（测试内容可自定） |
| 效果告知 | 无论是否做了对比测试，汇报都附上声明：效果与模型、思考等级、harness、峰谷计价、任务复杂度、提示词等有关，仅供参考 |
| 确定性检查器 | 可选脚本 `scripts/skill_check.py`（纯 Python 3.8+ 标准库）：`estimate` / `verify` / `selftest`；没有 shell 时按清单手工完成同样检查 |
| 备份与回滚 | 原文备份在 `.skill-compiler/source/SKILL.md`，一条 `cp` 命令即可恢复；再次编译时以备份为源，幂等可重入 |
| 预览模式 | `review` 判定或用户要求时，产物写到 `.skill-compiler/preview/SKILL.md`，不动原文件 |

<a id="zh-principles"></a>

### 原理介绍

唯一的优化目标是**效果成本比**：`执行效果（指令遵循 × 语义保真 × 资源可定位）/ Token 成本`。任何让效果变差的压缩都不叫优化。

**六条设计原则**

| 原则 | 落地要求 |
|---|---|
| Standard In / Standard Out | 只改 `SKILL.md`，其它文件原样保留 |
| IR Internal Only | 先抽中间表示再渲染产物；IR 只作编译期草稿，Runtime 无感知 |
| 同构执行 | 当前 Agent 依次扮演解析器 → 优化器 → 生成器 → 验证器，四个角色分步做 |
| Deterministic Guard | 不信任「我改得没问题」，数值 / 路径 / 命令 / 禁令由确定性检查兜底 |
| Semantic Preservation | 任一层验证不过就不发布，直接回滚备份 |
| 不编译也是合法输出 | 编译只会负收益时，原样返回就是正确答案 |

**五条红线**

1. 不发明：每条规则都能在原文找到出处，歧义项记入 `UNRESOLVED` 交回用户。
2. 不弱化、不翻转：`MUST` 不得降级为 `SHOULD`/`MAY`，`MUST NOT` 不得变成 `MUST`，`WHEN` 条件不得删改。
3. 硬内容原样保留：数值、枚举、区间、路径、命令、标志、表格行、代码块、链接目标、错误格式、触发词。
4. 只动 `SKILL.md`：`scripts/`、`references/`、`assets/` 与 `frontmatter` 一字不改。
5. 先备份，验证不过就回滚。

**编译流水线**

```text
SKILL.md ─► 价值预检 ─不可取─► 保留原文 + 给出选项
              │可取
              ▼
        解析成 IR ─► 按 Profile 压缩 ─► 渲染产物
              │
              ▼
   L1 确定性检查 ─► L2 语义自审 ─► L3 询问用户是否对比测试
              │失败
              ▼
        回滚备份，如实报告
```

<a id="zh-license"></a>

### MIT 许可证

本项目采用 MIT License，版权归 **GeorgeChou** 所有。行使最宽松的开源许可——可自由使用、修改、分发，只需保留版权与许可声明。完整许可文本见 [MIT License 全文](#license-full)。

---

<a id="en"></a>

## English

[Introduction](#en-intro) · [Features](#en-features) · [How it works](#en-principles) · [MIT License](#en-license)

<a id="en-intro"></a>

### Introduction

Universal Skill Compiler is a portable optimizer for agent skills: it rewrites any `SKILL.md` from "prose for humans" into "instruction specification for AI" — goals, prohibitions, conditional rules and execution flow each in their own place, with every piece of meaning stated exactly once.

The one difference from tools like ASC (AI-Native Skill Compiler) is also the key one: **the compiler is the very agent (model) reading this file**. No external LLM, no API key, no CLI to install, no platform lock-in. Any agent that can read and write files (Claude Code, Codex, Cursor, WorkBuddy, Capy, OpenClaw, TeleAgent, …) can run it as-is.

Input is a standard skill package and output is still a standard skill package: `scripts/`, `references/` and `assets/` are left untouched, `frontmatter` is preserved byte for byte, and any runtime loads it as before.

The design is inspired by the [AI-Native Skill Compiler (ASC)](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler) from TeleAI's Star Cluster Super Intelligence Team (official GitHub repository: [TeleAI-TeleAgent/ai-native-skill-compiler](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler)); all text and scripts in this package are original, **contain no upstream code**, and call no upstream tooling.

<a id="en-features"></a>

### Features

| Feature | What it does |
|---|---|
| Value pre-check | Projects the post-compile token cost and judges whether compiling makes the skill **faster, more complete and cheaper** (speed / fidelity / token-savings axes with reasons), yielding `compile` / `review` / `skip`; a `skip` keeps the original by default |
| Decision gate | On `skip`, offers four options (keep / force compile / enrich first / preview only) instead of deciding for the user; the user can always force a compile, which still backs up first and runs every check |
| Semantic parsing | Decomposes the source into 11 orthogonal IR objects: GOAL / INPUTS / POLICY / CONSTRAINT / RULE / DECISION / FLOW / TOOL / KNOWLEDGE / OUTPUT·ERROR / RESOURCES |
| Tiered compression | `safe` (default, lossless restructuring) / `balanced` / `aggressive`; numbers, enums, paths, commands, flags, table rows, code blocks and every prohibition are never dropped |
| Pseudocode rendering | Fixed section order, pseudocode grammar, ID anchors, plus a provenance comment and a `CONTRACT` comment at the top of the output |
| Three-layer verification | L1 deterministic script checks → L2 agent semantic self-review → L3 asks the user after compiling whether to run an A/B comparison test (test content is user-defined) |
| Effect disclaimer | With or without a comparison test, the report always carries the notice that results depend on model, reasoning effort, harness, peak/off-peak pricing, task complexity and prompt |
| Deterministic checker | Optional `scripts/skill_check.py` (pure Python 3.8+ stdlib): `estimate` / `verify` / `selftest`; without a shell the same checks are done manually from the checklist |
| Backup & rollback | The source is backed up to `.skill-compiler/source/SKILL.md` and restored with one `cp` command; recompiles read from that backup, so the process is idempotent |
| Preview mode | On `review` or when asked, output goes to `.skill-compiler/preview/SKILL.md` and the original stays untouched |

<a id="en-principles"></a>

### How it works

The single objective is the **effect-to-cost ratio**: `effectiveness (instruction following × semantic fidelity × resource locatability) / token cost`. Compression that lowers effectiveness is not optimization.

**Six design principles**

| Principle | What it requires |
|---|---|
| Standard In / Standard Out | Only `SKILL.md` changes; every other file is preserved |
| IR Internal Only | Extract an intermediate representation first, then render; the IR is a compile-time draft the runtime never sees |
| Role-isomorphic execution | The same agent plays parser → optimizer → generator → validator in explicit, separated passes |
| Deterministic Guard | Never trust "my edit looks fine": numbers, paths, commands and prohibitions are covered by deterministic checks |
| Semantic Preservation | If any verification layer fails, nothing is published and the backup is restored |
| Not compiling is a valid output | When compiling would be net negative, keeping the original is the right answer |

**Five hard rules**

1. Invent nothing: every rule must trace back to the source; ambiguities go to `UNRESOLVED` and back to the user.
2. No weakening, no polarity flips: `MUST` never becomes `SHOULD`/`MAY`, `MUST NOT` never becomes `MUST`, and `WHEN` conditions stay intact.
3. Hard content survives verbatim: numbers, enums, ranges, paths, commands, flags, table rows, code blocks, link targets, error formats, trigger words.
4. Touch only `SKILL.md`: `scripts/`, `references/`, `assets/` and `frontmatter` stay unchanged.
5. Back up first; roll back if verification fails.

**Pipeline**

```text
SKILL.md ─► value pre-check ─negative─► keep original + present options
                │positive
                ▼
       parse to IR ─► compress per profile ─► render output
                │
                ▼
   L1 deterministic checks ─► L2 semantic self-review ─► L3 ask the user about an A/B test
                │failure
                ▼
        roll back, report honestly
```

<a id="en-license"></a>

### MIT License

Released under the MIT License, Copyright (c) 2026 **GeorgeChou**. Use, modify and redistribute freely; just keep the copyright and license notice. The full text is in [MIT License](#license-full).

---

<a id="ru"></a>

## Русский

[Введение](#ru-intro) · [Возможности](#ru-features) · [Как это работает](#ru-principles) · [Лицензия MIT](#ru-license)

<a id="ru-intro"></a>

### Введение

Universal Skill Compiler — универсальный оптимизатор агентских навыков: он переписывает любой `SKILL.md` из «прозы для человека» в «спецификацию инструкций для ИИ». Цели, запреты, условные правила и порядок выполнения получают своё место, а каждая мысль формулируется ровно один раз.

Главное отличие от инструментов вроде ASC (AI-Native Skill Compiler) — и оно же ключевое: **компилятор — это сам агент (модель), читающий этот файл**. Никаких внешних LLM, API-ключей, установки CLI и привязки к платформе. Любой агент, умеющий читать и записывать файлы (Claude Code, Codex, Cursor, WorkBuddy, Capy, OpenClaw, TeleAgent и др.), использует его сразу.

На входе — стандартный пакет навыка, на выходе — тоже стандартный пакет: `scripts/`, `references/` и `assets/` остаются нетронутыми, `frontmatter` сохраняется побайтно, а любой runtime загружает навык как раньше.

Идея основана на [AI-Native Skill Compiler (ASC)](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler) команды Star Cluster Super Intelligence компании TeleAI (официальный репозиторий на GitHub: [TeleAI-TeleAgent/ai-native-skill-compiler](https://github.com/TeleAI-TeleAgent/ai-native-skill-compiler)); весь текст и скрипты пакета оригинальны, **не содержат кода апстрима** и не вызывают его инструменты.

<a id="ru-features"></a>

### Возможности

| Возможность | Что делает |
|---|---|
| Предварительная оценка | Прогнозирует стоимость в токенах после компиляции и решает, станет ли навык **быстрее, полнее и экономнее** (оси: скорость / полнота / экономия токенов, с обоснованием), выдавая `compile` / `review` / `skip`; при `skip` оригинал сохраняется |
| Точка решения | При `skip` предлагает четыре варианта (оставить / скомпилировать принудительно / сначала дополнить / только предпросмотр) и не решает за пользователя; пользователь всегда может настоять на компиляции — резервная копия и все проверки при этом сохраняются |
| Семантический разбор | Раскладывает источник на 11 ортогональных объектов IR: GOAL / INPUTS / POLICY / CONSTRAINT / RULE / DECISION / FLOW / TOOL / KNOWLEDGE / OUTPUT·ERROR / RESOURCES |
| Уровни сжатия | `safe` (по умолчанию, без потерь) / `balanced` / `aggressive`; числа, перечисления, пути, команды, флаги, строки таблиц, блоки кода и все запреты не удаляются никогда |
| Рендер в псевдокод | Фиксированный порядок разделов, синтаксис псевдокода, якоря ID, а в начале результата — комментарий происхождения и комментарий `CONTRACT` |
| Трёхуровневая проверка | L1 детерминированные проверки скриптом → L2 семантическая самопроверка агента → L3 после компиляции агент спрашивает, нужен ли A/B-тест (содержание задаёт пользователь) |
| Оговорка об эффекте | Независимо от проведения теста, отчёт всегда содержит оговорку: результат зависит от модели, уровня рассуждений, harness, тарификации в часы пик/спада, сложности задачи и промпта |
| Детерминированный чекер | Необязательный `scripts/skill_check.py` (только стандартная библиотека Python 3.8+): `estimate` / `verify` / `selftest`; без оболочки те же проверки выполняются вручную по чек-листу |
| Резервная копия и откат | Исходник сохраняется в `.skill-compiler/source/SKILL.md` и восстанавливается одной командой `cp`; повторная компиляция идёт от этой копии, поэтому процесс идемпотентен |
| Режим предпросмотра | При `review` или по запросу результат пишется в `.skill-compiler/preview/SKILL.md`, исходный файл не меняется |

<a id="ru-principles"></a>

### Как это работает

Единственная цель оптимизации — **соотношение эффекта и затрат**: `эффективность (следование инструкциям × семантическая точность × находимость ресурсов) / стоимость в токенах`. Сжатие, ухудшающее эффект, оптимизацией не считается.

**Шесть принципов**

| Принцип | Требование |
|---|---|
| Standard In / Standard Out | Меняется только `SKILL.md`, остальные файлы сохраняются |
| IR Internal Only | Сначала промежуточное представление, затем рендер; IR — черновик этапа компиляции, runtime его не видит |
| Разделение ролей | Один и тот же агент последовательно выступает парсером → оптимизатором → генератором → валидатором |
| Deterministic Guard | Не доверять фразе «я поправил, всё в порядке»: числа, пути, команды и запреты прикрыты детерминированными проверками |
| Semantic Preservation | Если хоть один уровень проверки не пройден, результат не публикуется, а копия восстанавливается |
| Не компилировать — тоже результат | Когда компиляция даёт отрицательный эффект, сохранить оригинал — правильный ответ |

**Пять жёстких правил**

1. Ничего не выдумывать: у каждого правила есть источник; неоднозначности попадают в `UNRESOLVED` и возвращаются пользователю.
2. Не ослаблять и не переворачивать: `MUST` не превращается в `SHOULD`/`MAY`, `MUST NOT` — в `MUST`, условия `WHEN` не меняются.
3. Жёсткий контент сохраняется дословно: числа, перечисления, диапазоны, пути, команды, флаги, строки таблиц, блоки кода, цели ссылок, форматы ошибок, ключевые слова-триггеры.
4. Меняется только `SKILL.md`: `scripts/`, `references/`, `assets/` и `frontmatter` — без изменений.
5. Сначала резервная копия; при провале проверки — откат.

**Конвейер**

```text
SKILL.md ─► оценка ценности ─отрицательно─► оставить оригинал + показать варианты
                 │положительно
                 ▼
        разбор в IR ─► сжатие по профилю ─► рендер результата
                 │
                 ▼
   L1 детерминированные проверки ─► L2 самопроверка ─► L3 спросить пользователя об A/B-тесте
                 │провал
                 ▼
          откат копии, честный отчёт
```

<a id="ru-license"></a>

### Лицензия MIT

Проект распространяется по лицензии MIT, Copyright (c) 2026 **GeorgeChou**. Используйте, изменяйте и распространяйте свободно — сохраняйте уведомление об авторстве и лицензии. Полный текст — в разделе [MIT License](#license-full).

---

<a id="license-full"></a>

## MIT License

Copyright (c) 2026 GeorgeChou

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

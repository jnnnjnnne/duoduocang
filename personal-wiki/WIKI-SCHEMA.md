---
title: WIKI-SCHEMA
description: 统一知识库的结构、约定与维护流程（个人资料 + 文献）
created: 2026-12-16
updated: 2026-12-16
status: active
---

# WIKI-SCHEMA — 统一知识库约定

知识库根目录：`D:\我的知识库\personal-wiki\`。这是**唯一活动知识库**，由原个人资料库（`personal-wiki`）与论文知识库（`wiki-knowledge`）于 2026-12-16 全并而成。原 `wiki-knowledge` 目录已标记为只读合并来源，参见其 `MIGRATED.md`，不再写入。本文件是知识库的"操作系统"：定义目录结构、页面格式、交叉引用规则与维护流程。用户与 LLM 共同演化这份约定，每次修改须在 `wiki/log.md` 记录。

## 1. 核心原则

1. **原始资料不可变**：`raw/` 中的文档、论文、简历、笔记是事实来源，LLM 只读不写。所有事实必须可追溯到 `raw/` 中的某份资料。
2. **LLM 拥有 wiki 层**：`wiki/` 下所有页面由 LLM 创建与维护；用户负责提供资料、纠正事实、决定什么重要。
3. **事实与推断严格分离**：每个页面必须区分「资料原文事实」「可合理推断」「待确认/空白」。严禁把推断写成既定事实，严禁凭空编造履历、日期、数字。
4. **置信度标注**：关键事实标注来源文献与置信度（high / medium / low）。无来源的信息只能进入「待确认」区，不得作为结论。
5. **隐私优先**：身份证号、住址、联系方式、银行账户等敏感信息，未经用户明确要求不得写入 wiki；如资料中含此类信息，摘要页中应脱敏。
6. **原文与我的判断分离**：论文/文献页面必须区分「文献说了什么」与「我的批注/质疑」，不得把推论写成文献结论。
7. **知识复利**：每新增一份资料，不只写一个摘要页，还要更新档案主页、相关角色/技能/时间线/实体页，或概念/作者/主题页，显式记录新增、修正与矛盾。
8. **好答案要归档**：查询产生的有价值综合（画像、时间线、能力矩阵、对比、脉络）写回 `analyses/`，不留在聊天记录里。
9. **矛盾显式化**：新旧资料冲突时，在新页面中用 `> [!warning]` 标注，并保留旧说法出处，不静默覆盖。

## 2. 目录结构

```
personal-wiki/
├── raw/                      # 只读原始资料（事实来源）
│   ├── assets/               # 从资料中抽取的图片、扫描件
│   └── <资料文件>            # 工作总结、论文PDF、简历、证书、笔记等
├── wiki/                     # LLM 维护层
│   ├── index.md              # 内容目录（每次 ingest 更新）
│   ├── log.md                # 追加式操作日志
│   ├── profile/              # 【个人档案】主页与分面
│   │   └── overview.md       # 唯一总览页：身份、现状、信息覆盖度
│   ├── documents/            # 【通用】单份原始资料的摘要页（工作总结、报告等）
│   ├── roles/                # 【个人档案】职业角色 / 岗位 / 任职经历
│   ├── skills/               # 【个人档案】技能 / 能力 / 资质
│   ├── timeline/             # 【个人档案】履历时间线与关键事件
│   ├── goals/                # 【个人档案】目标 / 计划 / 待办
│   ├── entities/             # 【通用】相关组织、项目、地点、人物
│   ├── papers/               # 【文献】单篇论文/文献摘要页
│   ├── concepts/             # 【文献】概念 / 方法 / 模型 / 架构
│   ├── authors/              # 【文献】作者 / 研究团队（出现 ≥2 次）
│   ├── datasets/             # 【文献】数据集 / 基准
│   ├── topics/               # 【文献】主题综述与演进脉络
│   └── analyses/             # 【通用】综合画像、对比、问答沉淀、Lint 报告
└── WIKI-SCHEMA.md            # 本文件
```

## 3. 页面类型与模板

所有页面使用 YAML frontmatter。通用必填字段：`title`、`type`、`created`、`updated`、`sources`、`tags`、`confidence`。文献类可增补 `authors`、`year`、`venue`、`doi`、`arxiv` 等字段。

### 3.1 档案总览页 `profile/overview.md`
唯一总览页，进入整个 wiki 的入口。汇总身份信息、当前状态、信息覆盖度与空白清单。

```markdown
---
title: 个人档案总览
type: profile
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [...]
tags: [个人档案]
confidence: high
---

# 个人档案总览
> 一句话画像：……
## 基本信息
## 当前状态
## 信息覆盖度
## 待确认与空白
## 关联
## See Also
```

### 3.2 文档摘要页 `documents/<slug>.md`
适用于工作总结、报告、证书、会议纪要、政策文件等非论文资料。

```markdown
---
title: 文档标题
type: document
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [raw/文件名]
document_type: work-summary | resume | certificate | note | report | policy
author:
date:
tags: []
confidence: high
---

# 文档标题
> 一句话概括：……
## 资料背景
## 事实要点（原文）
## 数据要点
## 可推断信息（标注为推断）
## 待确认 / 疑点
## 我的批注
## 关联
## See Also
```

### 3.3 职业角色页 `roles/<role>.md`
岗位名称、任职组织、时间范围、职责范围、关键成果、来源。用 `[[entities/...]]` 链接组织。

### 3.4 技能页 `skills/<skill>.md`
技能名称、类别、熟练度证据、相关经历。避免主观夸大，证据不足标注 low。

### 3.5 时间线页 `timeline/<period>.md`
按时间顺序排列的可追溯事件。每条含：时间、事件、来源、置信度。禁止补写没有来源的日期。

### 3.6 目标页 `goals/<goal>.md`
目标、状态（active / completed / abandoned / aspirational）、来源、相关里程碑。

### 3.7 实体页 `entities/<entity>.md`
组织、项目、地点、人物等。记录与本人的关系及相关页面链接。

### 3.8 论文页 `papers/<slug>.md`
```markdown
---
title: "论文原标题"
type: paper
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [raw/xxx.pdf]
authors: [...]
year:
venue:
doi:
arxiv:
tags: []
confidence: high
read_status: read | skimmed | to-read
evidence: theoretical | empirical | survey | review
rating: 1-5（可选）
---

# 论文标题
> 一句话概括：……
## 研究问题
## 核心方法
## 主要结论
## 关键实验与数据
## 局限与质疑
## 可复用点
## 我的批注
## 关联
## See Also
```

### 3.9 概念页 `concepts/<concept>.md`
定义、发展脉络、关键论文、主要变体/争议、与其他概念的关系、我的理解、See Also。

### 3.10 作者页 `authors/<name>.md`
研究方向、所属机构、代表工作、合作网络。仅在某作者出现 ≥2 次时建页。

### 3.11 数据集页 `datasets/<name>.md`
任务类型、规模、评测指标、获取方式、已知偏差与使用注意事项。

### 3.12 主题页 `topics/<topic>.md`
该方向综述：演进脉络、当前共识、开放问题、代表性论文清单、我的判断。

### 3.13 分析页 `analyses/<title>.md`
综合画像、能力矩阵、跨文档/跨论文对比、问答沉淀、Lint 报告。优先用表格，末尾明确结论与依据。

## 4. 命名规范

- 文件名使用小写英文 + 连字符（kebab-case），避免空格与特殊字符。
- 中文姓名/组织名用拼音或英文 slug，如 `sunzheng`、`fuyang-branch`。
- 文档页：`documents/<主题>-<年份>.md`，如 `warehouse-work-summary-2025.md`。
- 论文页：`papers/<第一作者姓氏><年份>-<短标题>.md`，如 `vaswani2017-attention-is-all-you-need.md`。
- wiki 链接统一写成 `[[documents/warehouse-work-summary-2025|显示文本]]`，使用相对 wiki 根的完整路径，避免同名歧义。
- 同一实体/概念第一次出现用纯文本，第二次出现时建页并改为 wiki 链接。

## 5. Ingest 工作流（每份新资料）

1. 用户把资料放进 `raw/`（工作总结、论文 PDF、简历、证书、笔记、网页快照）。
2. LLM 通读并提取事实：元数据、关键事实、数据、可推断项、疑点。
3. 判断类型：非论文资料走 `documents/`；论文走 `papers/`；写摘要页，事实/推断/待确认分区，标注来源与置信度。
4. **更新相关页面**：个人资料更新档案总览、角色/技能/时间线/目标/实体页；文献更新概念/作者/数据集/主题页；矛盾用 `> [!warning]` 标注。
5. 更新 `wiki/index.md`：在对应分类添加「链接 + 一句话摘要 + 日期 + 来源数」。
6. 追加 `wiki/log.md` 一条记录。
7. 向用户汇报：入库了什么、触及哪些页面、发现了什么空白或矛盾。

> 质量要求：一份资料通常触及 3–10 个页面。一次只入库一份资料；批量时须逐份执行完整流程。

## 6. Query 工作流

1. 读 `index.md` 定位相关页面，再读具体页面。
2. 回答时标注来源页链接，区分「wiki 中已有事实」「基于证据的推断」「尚缺信息」。
3. 若回答产生新的综合判断，写入 `analyses/` 并更新 index 与 log。

## 7. Lint 工作流（健康检查）

定期（建议每入库 5 份资料或每季度）检查：

- 页面间相互矛盾的事实或结论
- 被新资料推翻或弱化的旧说法
- 没有任何入链的孤儿页面
- 反复出现但尚无独立页面的人/组织/技能/概念/项目
- 缺失的交叉引用与断链
- frontmatter 字段缺失、置信度缺失
- 敏感信息（隐私）是否误写入
- 可以通过一次检索/提问补齐的信息空白

检查结果写入 `wiki/analyses/lint-YYYY-MM-DD.md`，并追加 log。

## 8. 用户与 LLM 的分工

| 用户负责 | LLM 负责 |
|---|---|
| 提供资料、放进 `raw/` | 读取、提取、写页面 |
| 纠正事实性错误、决定什么重要 | 维护交叉引用、发现矛盾、标注置信度 |
| 补充空白信息 | 更新 index、写 log、执行 lint |
| 审批敏感信息是否入库 | 把有价值的回答归档回 wiki |

## 9. 当前已知事实基线

> 来源于唯一已入库资料 [[documents/warehouse-work-summary-2025]]，作为初始基线；随新资料入库持续更新。

- 姓名：孙征（high，来源：工作总结作者署名）
- 任职组织：阜阳分公司（high）
- 岗位：物资管理员（high）
- 工作领域：仓库 / 物资管理（high）
- 已知年份线索：2025 年度总结（high）

## 10. 合并记录

- 2026-12-16：原论文知识库 `D:\我的知识库\wiki-knowledge\` 全并至本库。原始工作总结两份 MD5 一致，保留本库一份；同源文档页以本库更完整版本为准；文献类分类（papers/concepts/authors/datasets/topics）并入本 Schema；原库历史操作日志并入 `wiki/log.md`；原目录标记 `MIGRATED.md` 只读保留。

## 11. 领域定制记录

当前面向**个人档案 / 职业发展 + 通用文献整理**双场景。若扩展用途（如健康管理、读书笔记、家庭事务），在此补充专属分类、字段与模板。

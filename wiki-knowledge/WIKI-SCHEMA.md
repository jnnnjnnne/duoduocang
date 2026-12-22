---
title: WIKI-SCHEMA
description: 个人论文知识库的结构、约定与维护流程
created: 2026-12-15
updated: 2026-12-15
status: active
---

# WIKI-SCHEMA — 论文知识库约定

## 0. 当前位置

知识库根目录：`D:\我的知识库\wiki-knowledge\`。所有路径说明以此为准；旧的用户级目录 `C:\Users\jnnne\.workbuddy\wiki-knowledge\` 仅作备份，不再作为工作目录。

本文件是这个知识库的"操作系统"。它定义目录结构、页面格式、交叉引用规则与维护流程。用户与 LLM 共同演化这份约定；每次修改都要在 `wiki/log.md` 记录。

## 1. 核心原则

1. **原始资料不可变**：`raw/` 中的论文 PDF、笔记、网页快照是事实来源，LLM 只读不写。
2. **LLM 拥有 wiki 层**：`wiki/` 下所有页面由 LLM 创建、更新、交叉引用；用户负责提供论文、提问和探索。
3. **知识复利**：每篇论文入库时，不只写一个摘要页，还要更新所有相关的概念页、作者页、主题页，把矛盾和联系显式记录下来。
4. **好答案要归档**：查询时产生的有价值分析（对比、脉络、判断）要写回 wiki，而不是留在聊天记录里。
5. **原文与我的判断分离**：论文页面必须区分"论文说了什么"与"我的批注/质疑"，不得把推论写成论文结论。

## 2. 目录结构

```
wiki-knowledge/
├── raw/                      # 只读原始资料
│   ├── assets/               # 从论文中下载的图片、表格
│   └── <论文文件.pdf|md>     # 按作者年份命名，如 vaswani2017attention.pdf
├── wiki/                     # LLM 维护层
│   ├── index.md              # 内容目录（每次 ingest 更新）
│   ├── log.md                # 追加式操作日志
│   ├── papers/               # 单篇论文摘要页
│   ├── concepts/             # 概念 / 方法 / 模型 / 架构
│   ├── authors/              # 作者 / 研究团队
│   ├── datasets/             # 数据集 / 基准
│   ├── topics/               # 主题综述与演进脉络
│   ├── analyses/             # 对比、问答沉淀、综合判断
│   └── documents/            # 非论文资料：工作总结、报告、笔记
└── WIKI-SCHEMA.md            # 本文件
```

## 3. 页面类型与模板

所有页面使用 YAML frontmatter。通用必填字段：`title`、`type`、`created`、`updated`、`sources`、`tags`。

### 3.1 论文页 `papers/<slug>.md`

```markdown
---
title: "论文原标题"
type: paper
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [raw/vaswani2017attention.pdf]
authors: [Vaswani, Shazeer, Parmar, ...]
year: 2017
venue: NeurIPS
doi: 
arxiv: "1706.03762"
tags: [nlp, architecture, attention]
read_status: read      # read | skimmed | to-read
evidence: empirical    # theoretical | empirical | survey | review
rating: 5              # 可选，1-5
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
（区分于论文原意：我的判断、怀疑、可迁移的想法）

## 关联
- 方法属于 [[concepts/...]]
- 使用/提出数据集 [[datasets/...]]
- 属于主题 [[topics/...]]

## See Also
- [[papers/...]]
```

### 3.2 概念页 `concepts/<concept>.md`

```markdown
---
title: 概念名
type: concept
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [...]
tags: []
---

# 概念名

## 定义
## 发展脉络（时间线）
## 关键论文
- [[papers/...]] — 贡献一句话
## 主要变体 / 争议
## 与其他概念的关系
## 我的理解
## See Also
```

### 3.3 作者页 `authors/<name>.md`

记录研究方向、所属机构、代表工作、与其他作者的合作网络。仅在某作者出现 ≥2 次时建页。

### 3.4 数据集页 `datasets/<name>.md`

记录任务类型、规模、评测指标、获取方式、已知偏差与使用注意事项。

### 3.5 主题页 `topics/<topic>.md`

该方向的综述性页面：演进脉络、当前共识、开放问题、代表性论文清单、我的判断。

### 3.6 分析页 `analyses/<title>.md`

对比、问答沉淀、跨论文综合。优先用表格呈现对比维度，末尾明确结论与依据。

### 3.7 其他文档页 `documents/<title>.md`

适用于工作总结、报告、会议纪要、政策文件等非论文资料。不套用论文模板，重点记录文档背景、事实要点、数据、问题与我的批注。

```markdown
---
title: 文档标题
type: document
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: [raw/filename.doc]
document_type: work-summary | report | minutes | policy | note
author: 
date: 
tags: []
---

# 文档标题

> 一句话概括：……

## 文档背景
## 主要内容
## 数据要点
## 问题与不足
## 我的批注
（区分原文事实与我的判断）

## 关联
## See Also
```

## 4. 命名规范

- 文件名使用小写英文 + 连字符（kebab-case），避免空格与特殊字符。
- 论文页：`papers/<第一作者姓氏><年份>-<短标题>.md`，如 `vaswani2017-attention-is-all-you-need.md`。
- 概念页：`concepts/<概念英文>.md`，如 `attention-mechanism.md`。
- 其他文档页：`documents/<主题>-<年份>.md`，如 `warehouse-work-summary-2025.md`。
- wiki 链接一律写成 `[[papers/vaswani2017-attention-is-all-you-need|显示文本]]`，使用相对仓库根的完整路径，避免同名歧义。
- 同一概念第一次出现只做纯文本；第二次出现时建页并改为 wiki 链接。

## 5. Ingest 工作流（每篇论文）

1. 用户把论文放到 `raw/`（PDF / Markdown / arXiv 链接 / 笔记）。
2. LLM 通读并提取元数据：标题、作者、年份、会议/期刊、研究问题、方法、结论、局限。
3. 写论文页；先与用户讨论关键 takeaways（除非用户要求直接入库）。
4. **更新相关页面**：概念页、作者页、数据集页、主题页；发现矛盾时在相关页面标记 `> [!warning] 与 [[...]] 存在冲突：...`。
5. 更新 `wiki/index.md`：在对应分类添加一行「链接 + 一句话摘要 + 日期 + 来源数」。
6. 追加 `wiki/log.md` 一条记录。
7. 向用户汇报：入库了什么、触及了哪些页面、发现了什么矛盾或空白。

> 质量要求：一篇论文通常会触及 3–15 个页面。一次只入库一篇论文；批量入库时须逐篇执行完整流程。

> 非论文资料按 `documents/` 类型入库，不套用论文模板，也不参与概念/作者联动更新；仅在与其他资料存在明确关联时建立链接。

## 6. Query 工作流

1. 读 `index.md` 定位相关页面，再读具体页面。
2. 回答时标注来源页链接，区分「wiki 中已有结论」与「基于证据的推断」。
3. 若回答产生新的对比、脉络或判断，写入 `analyses/` 并更新 index 与 log。

## 7. Lint 工作流（健康检查）

定期（建议每入库 10 篇或每月）执行，检查：

- 页面间相互矛盾的结论
- 被新论文推翻或弱化的旧说法
- 没有任何入链的孤儿页面
- 反复出现但尚无独立页面的概念
- 缺失的交叉引用与断链
- frontmatter 字段缺失
- 可以通过一次检索补齐的数据空白

检查结果写入 `wiki/analyses/lint-YYYY-MM-DD.md`，并追加 log。

## 8. 用户与 LLM 的分工

| 用户负责 | LLM 负责 |
|---|---|
| 找论文、放入 `raw/` | 读取、提取、写页面 |
| 提出好问题、指定关注方向 | 维护交叉引用、发现矛盾 |
| 审阅与纠正事实性错误 | 更新 index、写 log、执行 lint |
| 决定什么是重要的 | 把有价值的回答归档回 wiki |

## 9. 领域定制记录

当前面向**通用学术论文整理**。若用户告知具体研究领域（如 NLP、生物医学、经济学），在此补充该领域的专属分类、必填字段和术语表，并同步更新各类页面模板。

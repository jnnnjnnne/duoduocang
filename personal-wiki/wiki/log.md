# 操作日志

追加式记录，格式：`## [YYYY-MM-DD] operation_type | Title`
可用 grep 快速查看最近记录：`grep "^## \[" log.md | tail -5`

## [2026-12-16] init | 初始化个人资料库
在 `D:\我的知识库\personal-wiki\` 新建独立资料库（与论文知识库分离），按用户选择"先搭骨架"。创建 `raw/` 与 `wiki/` 各分类目录（profile/documents/roles/skills/timeline/goals/entities/analyses），编写面向个人档案场景的 `WIKI-SCHEMA.md`：确立原始资料不可变、事实与推断分离、置信度标注、隐私优先等原则，定义 9 类页面模板与 Ingest/Query/Lint 工作流。

## [2026-12-16] ingest | 复制原始资料
只读复制 `D:\我的知识库\wiki-knowledge\raw\孙征工作总结(2).doc` 至本库 `raw/`，原件未修改。该文件是当前唯一事实来源。

## [2026-12-16] create | 基于工作总结建立核心页面
依据工作总结事实，创建 8 个页面：档案总览、文档摘要、物资管理员角色、仓储技能、2025 时间线、2026 目标、阜阳分公司与啤酒小镇仓库实体。所有页面标注来源与置信度，区分原文事实/推断/待确认；建立交叉引用。修正一处无来源的姓名表述，确保不凭空编造。

## [2026-12-16] create | 综合画像与目录
新增 `analyses/profile-synthesis`（能力矩阵、可信度说明、补料清单），编写 `index.md` 目录（9 页统计与分类索引）。资料库骨架搭建完成。

## [2026-12-16] lint | 建库结构校验
校验结果：wiki 层共 9 个内容页（另含 index、log）；75 个 wiki 链接目标全部存在，0 断链；除 log.md 外所有页面 frontmatter 完整（含 title/created/updated）。无孤儿页面（每页均有入链）。敏感信息脱敏规则已写入 Schema。

## [2026-12-15] init | 初始化论文知识库（原 wiki-knowledge，已并入）
创建 `raw/`、`wiki/` 与 `WIKI-SCHEMA.md`、`index.md`、`log.md`；按学术论文场景定制页面类型（论文/概念/作者/数据集/主题/分析）、frontmatter 字段、Ingest / Query / Lint 工作流与命名规范。

## [2026-12-15] migrate | 迁移论文知识库到工作区（原 wiki-knowledge，已并入）
整套目录从 `C:\Users\jnnne\.workbuddy\wiki-knowledge\` 复制至 `D:\我的知识库\wiki-knowledge\`，并同步更新 Schema 与目录中的路径说明；旧目录保留为备份，不再使用。

## [2026-12-15] ingest-document | 2025年度仓库管理工作总结（原 wiki-knowledge，已并入）
用户放入 `raw/孙征工作总结(2).doc`（旧版 Word，非论文）。经确认按「其他文档」入库：只读提取正文，创建 `documents/sunzheng-2025-warehouse-work-summary.md`；Schema 新增 `documents/` 分类与 3.7 模板；index 同步更新。原件未修改，临时提取文件已删除。

## [2026-12-16] merge | 两库全并至统一知识库
用户要求将两个知识库全并。以本库为目标库：① 原始工作总结两份 MD5 一致（a92c26e0…），保留本库一份，不重复复制；② 同源文档页以本库更完整版本（含置信度/推断/关联）为准，原 `wiki-knowledge` 简略版不再迁入；③ 文献类分类（papers/concepts/authors/datasets/topics）并入 WIKI-SCHEMA 与 index；④ 原库三条历史日志按原日期并入本 log；⑤ 原 `wiki-knowledge/` 目录写入 `MIGRATED.md` 标记只读，保留可回滚。合并后统一库共 9 个内容页，index/log/Schema 均已同步。

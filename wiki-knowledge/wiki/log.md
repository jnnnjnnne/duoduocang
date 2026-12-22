# 操作日志

追加式记录，格式：`## [YYYY-MM-DD] operation_type | Title`
可用 grep 快速查看最近记录：`grep "^## \[" log.md | tail -5`

## [2026-12-15] init | 初始化论文知识库
创建 `raw/`、`wiki/` 与 `WIKI-SCHEMA.md`、`index.md`、`log.md`；按学术论文场景定制页面类型（论文/概念/作者/数据集/主题/分析）、frontmatter 字段、Ingest / Query / Lint 工作流与命名规范。

## [2026-12-15] migrate | 迁移知识库到工作区
整套目录从 `C:\Users\jnnne\.workbuddy\wiki-knowledge\` 复制至 `D:\我的知识库\wiki-knowledge\`，并同步更新 Schema 与目录中的路径说明；旧目录保留为备份，不再使用。

## [2026-12-15] ingest-document | 2025年度仓库管理工作总结
用户放入 `raw/孙征工作总结(2).doc`（旧版 Word，非论文）。经确认按「其他文档」入库：只读提取正文，创建 `documents/sunzheng-2025-warehouse-work-summary.md`；Schema 新增 `documents/` 分类与 3.7 模板；index 同步更新。原件未修改，临时提取文件已删除。

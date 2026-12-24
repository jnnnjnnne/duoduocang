# U 盘拷什么（家里电脑准备）

**说明**：办公室电脑 A/B 档不需要 U 盘。**只有跑定时任务（C 档）才用得上。**

**总大小**：约 17 MB

---

## 一、必须拷的（定时任务依赖，路径写死）

源位置：`D:\Users\jnnne\WorKBuddy\`

| 目录 | 文件数 | 大小 |
|---|---|---|
| `automation-2026-12-16-20-32-02` | 110 | 17 MB |
| `automation-2026-12-16-20-40-42` | 1 | 4 KB |
| `automation-2026-12-18-16-23-45` | 4 | 14 KB |
| `automation-2026-12-18-16-23-51` | 2 | 9 KB |

> **17 MB 里 8.7 MB 是原始行情 JSON**（`data/t_1221/1222/1223_klines_all.json`）。
> 拷过去是为了让任务能读到历史快照。**空间紧张的话这三个 JSON 可以不拷**，任务下次会重新抓。

---

## 二、必须拷的（旺财的身份记忆）

源位置：`C:\Users\jnnne\.workbuddy\user-6645c915-ff67-4cd4-b4a4-d982ca895568-personal\`

| 文件 | 大小 |
|---|---|
| `SOUL.md` | 1918 字节 |
| `IDENTITY.md` | 610 字节 |
| `USER.md` | 1109 字节 |
| `MEMORY.md` | 867 字节 |

**放到办公室电脑**：`C:\Users\jnnne\.workbuddy\user-6645c915-ff67-4cd4-b4a4-d982ca895568-personal\`

> **⚠️ 只拷这 4 个 md，不要拷整个 `.workbuddy` 文件夹。**
> 官方明确警告：整体拷 `.workbuddy` 会导致账号授权泄露。

---

## 三、必须拷的（项目记忆）

源位置：`D:\我的知识库\.workbuddy\memory\`

共 7 个文件（6 个日期日志 + 1 个 automation 记忆）。

**放到办公室电脑**：`D:\我的知识库\.workbuddy\memory\`

---

## 四、不用拷的

| 内容 | 为什么不用拷 |
|---|---|
| 42 个技能 zip | **在 GitHub 仓库里**，办公室 `git clone` 就有 |
| 知识库本体 | 同上 |
| `迁移包\` | 同上 |
| `两台电脑同步说明.md` | 同上 |
| `办公室电脑配置清单.md` | 同上 |
| `generated-images\` | 6 MB 图片，git 已排除，不同步 |
| 整个 `.workbuddy` 文件夹 | **含授权信息，禁止整体拷** |
| `~/.ssh\` 私钥 | **私钥不能离开这台电脑**，办公室电脑自己生成 |

---

## 五、拷完在办公室怎么放

**路径必须一字不差**，否则定时任务会静默跑空：

```
D:\Users\jnnne\WorKBuddy\automation-2026-12-16-20-32-02\
D:\Users\jnnne\WorKBuddy\automation-2026-12-16-20-40-42\
D:\Users\jnnne\WorKBuddy\automation-2026-12-18-16-23-45\
D:\Users\jnnne\WorKBuddy\automation-2026-12-18-16-23-51\
C:\Users\jnnne\.workbuddy\user-6645c915-ff67-4cd4-b4a4-d982ca895568-personal\*.md
D:\我的知识库\.workbuddy\memory\*.md
```

**如果办公室电脑的用户名不是 `jnnne`**——告诉旺财，得改定时任务的提示词。

---

## 六、提醒

**拷完 U 盘的东西，办公室电脑做 C 档之前，还有个前置动作：**

**先把家里这台电脑的炒股定时任务全部暂停。**

`ledger.json` 是单份文件，两台电脑同时跑会互相覆盖。

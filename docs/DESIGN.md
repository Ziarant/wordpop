# WordPop 设计文档

> 用更简单的英文，解释更值得记的英文。

## 1. 产品定位

WordPop 是一个面向中文英语学习者的 Windows 桌面弹窗工具。它把一次学习压缩成 10–30 秒的主动回忆：

1. 在合适的时机弹出一张卡片；
2. 给出一个目标英文单词；
3. 给出四个**英文释义**，选出意思最接近的一个；
4. 作答后看到对错、中文对照、例句和下次复习时间；
5. 答完一组看到小结，程序回到托盘等待下一轮。

### 目标

- 用**比目标词更简单的英文**解释目标词，训练“英文词形 → 英文概念”的直接连接；
- 通过同词性、不同主题的干扰项制造“需要真正理解”的辨析，而不是背选项位置；
- 背单词的启动成本尽量低：Windows 弹窗、托盘常驻、离线可用；
- 把单词来源、难度和提醒节奏做成可视化、可保存的设置；
- 所有学习数据、词库和配置都留在本机；
- 交付一个可以公开、可以复现测试、可以继续维护的仓库。

### 非目标（v0.1.0）

- 不做完整词典或在线词典聚合器；
- 不接入账号、云同步、排行榜或遥测；
- 不做移动端、浏览器扩展或语音识别；
- 不使用大模型实时生成释义——内置题目必须离线可复现；
- 不替代系统性语法或写作课程。

## 2. 核心学习闭环

```text
托盘/定时器
    │ 到期或用户点击“立即背一组”
    ▼
选择本组词条（到期旧词优先，再新词）
    │
    ▼
生成四选一英文释义题
    │
    ▼
用户在置顶弹窗中作答 ──► 立即反馈：对错 / 中文 / 例句 / 下次复习
    │
    ▼
SQLite 记录结果并更新复习盒与 due_at
    │
    ├─ 组内还有题：下一题
    └─ 组内最后一题：小结，设置下一次弹窗时间
```

用户可以通过右上角 `×` 或 `Esc` 提前关闭。已作答的题会正常保存；本组剩余题不再继续，程序在“稍后提醒”时间后再次弹出。

## 3. 出题算法

### 3.1 数据约束：让“更简单的英文”可执行

每个词条都必须包含：

| 字段 | 作用 |
| --- | --- |
| `word` | 目标单词或短语，统一小写作为主键 |
| `pos` | `noun` / `verb` / `adjective` / `adverb` |
| `level` | 目标词的 CEFR 估计等级，只能是 `A2`–`C2` |
| `gloss` | 贴近目标词含义的英文释义，8–180 字符，不允许中文 |
| `gloss_level` | 这条英文释义的 CEFR 估计等级，必须严格低于 `level` |
| `topic` | 语义主题标签，用于避免把近义主题当成干扰项 |
| `meaning_zh` | 答题后显示的中文对照（可选） |
| `example` | 答题后显示的英文例句（可选） |

允许的释义等级范围由目标等级决定：

| 目标等级 `level` | 释义必须低于 | 即 `gloss_level` 可为 |
| --- | --- | --- |
| A2 | A2 | A1 |
| B1 | B1 | A1、A2 |
| B2 | B2 | A1、A2、B1 |
| C1 | C1 | A1、A2、B1、B2 |
| C2 | C2 | A1、A2、B1、B2、C1 |

A1 不作为目标等级，因为它没有更简单的 CEFR 等级可用。`build_word_entry()` 在导入、保存与加载阶段执行校验；失败时错误信息包含词库名、第几条和原因。

### 3.2 出题池

`build_pool(packs, levels)`：

1. 只保留已启用词库中 `entry.level` 在所选等级集合里的词条；
2. 所有等级都为空时返回空池，不自动替用户选择；
3. 按“词库顺序 → 词条顺序”扫描，遇到重复的目标词只保留第一次出现的词条，保证同池主键唯一；
4. 只要池内至少 4 个不同词条，每道题都能生成四个选项（必要时按下面的降级策略放宽干扰项条件）。

### 3.3 干扰项选择

对目标词 `entry`，先排除自己以及释义文本完全相同的其他词条，然后按三个质量层级尝试：

1. **第一层**：同词性、不同主题；
2. **第二层**：任意词性、不同主题；
3. **第三层**：剩余所有其他词条。

每一层的候选按以下优先级排序：

```text
1. 释义等级是否严格低于目标词等级（是 = 0，否 = 1）
2. |候选.gloss_level - 目标.gloss_level|
3. |候选.level - 目标.level|
4. |候选.gloss 长度 - 目标.gloss 长度|
5. 随机数（让同分候选每次有变化）
```

选入时先做“主题不重复”的一轮（包括目标词的主题），不足 3 个再由严格模式放宽到允许同主题。当前层仍凑不够 3 个时，才进入下一层。

**结果**：

- 内置 112 词在完整出题池和任意单等级池中，生成的每道题都满足：干扰项来自其他词、同词性、与目标词主题不同、三个干扰项彼此主题不同、释义等级严格低于目标词；
- 小规模自定义词库（例如 4 个不同词性的词）仍能生成四选一，但会使用较低质量层级；这是可用性与题目质量之间的明确取舍；
- 选择使用 `random.Random` 实例注入随机性，测试可给定种子复现。

### 3.4 选项与判分

- 正确选项是 `entry.gloss` 原文；
- 三个干扰项是三个不同候选词条的 `gloss` 原文；
- 选项顺序随机打乱，`Question.correct_index` 指向正确项；
- `grade(question, selected_index)` 只接受 `0..3` 的整数，返回是否与正确索引相等；
- 判分只看选项索引，不比较文本相似度。正确项在数据编写时已通过人工挑选与校验确定为“最接近”。

### 3.5 作答后反馈

作答后界面立即：

1. 禁用所有选项；
2. 把正确项标绿并加 `✓`，把选错的项标红并加 `✕`，其余项置灰；
3. 调取 `storage.record_answer()`，更新该词的复习盒与下次到期时间；
4. 显示：答对/答错提示、下次复习时间、中文对照（如有）、例句（如有）；
5. 如果代码里没有中文或例句（自定义词库），就显示正确释义原文作为记忆提示。

## 4. 间隔复习

采用简化的 Leitner 盒子，同样用 SQLite 持久化：

| 盒 `box` | 何时进入 | 下次复习间隔 |
| --- | --- | --- |
| 0 | 新词答错，或任何已学词答错 | 10 分钟 |
| 1 | 新词首次答对，或盒 0 答对 | 1 天 |
| 2 | 盒 1 答对 | 3 天 |
| 3 | 盒 2 答对（达到“已掌握”） | 7 天 |
| 4 | 盒 3 及以上答对 | 14 天（封顶） |

`record_answer(word, correct, now)` 使用幂等的 `INSERT … ON CONFLICT(word) DO UPDATE` 写入，并同时更新 `times_seen`、`times_correct`、`last_seen`、`due_at`。

### 组卷顺序

`select_session(entries, limit, force, now)`：

1. 已存在且 `due_at <= now` 的词，按 `(due_at, 池内顺序)` 升序；
2. 从未学习过的新词，按池内顺序；
3. 若手动/强化 `force=True`，再按 `(due_at, 池内顺序)` 追加尚未到期的旧词，用于把一组补满；
4. 去重后取前 `limit` 个。

定时弹窗 `force=False`：没有到期词（包括新词）时不弹出；下一次检查在 `min(间隔, 15 分钟)` 后。手动“立即背一组”始终 `force=True`，即使全部未到期也能加练。

### 组结束与提前关闭

- 最后一题点“查看本组结果”后：`next_popup_at = now + interval_minutes × 60`；
- 用户提前关闭未完成的一组：`next_popup_at = now + snooze_minutes × 60`；
- 已答完最后一题但没点“查看结果”就关闭：按完成一组处理。

## 5. 数据与配置

### 5.1 本地文件

默认目录为 `%APPDATA%\WordPop\`（非 Windows 为 `~/.config/wordpop/`），可用环境变量 `WORDPOP_HOME` 覆盖：

| 文件 | 内容 |
| --- | --- |
| `settings.json` | 用户设置，JSON，UTF-8 |
| `progress.db` | SQLite 学习记录 |
| `packs/<custom-id>.json` | 导入并保存后的自定义词库副本 |

这些路径都不进入 Git；仓库只包含内置词库、示例词库、代码、测试、脚本与截图。

### 5.2 SQLite 结构

```sql
CREATE TABLE IF NOT EXISTS progress (
    word TEXT PRIMARY KEY,
    box INTEGER NOT NULL DEFAULT 0,
    times_seen INTEGER NOT NULL DEFAULT 0,
    times_correct INTEGER NOT NULL DEFAULT 0,
    last_seen REAL NOT NULL,
    due_at REAL NOT NULL
);
```

使用的是标准库 `sqlite3`，没有 ORM 或迁移框架；v0.1.0 只有一个 schema。`Storage.stats(entries, now)` 以当前出题池为范围计算：作答次数、正确率、已掌握数、待复习数，以及按目标等级的正确率。

### 5.3 Settings 字段

```json
{
  "enabled_packs": ["core", "campus", "advanced"],
  "custom_packs": [{"id": "custom-...", "name": "自定义名称", "file": "custom-....json"}],
  "levels": ["A2", "B1", "B2", "C1", "C2"],
  "session_size": 5,
  "interval_minutes": 30,
  "snooze_minutes": 10,
  "reminders_enabled": true,
  "always_on_top": true,
  "popup_position": "bottom_right",
  "sound_enabled": true,
  "launch_at_login": false,
  "schema_version": 1
}
```

校验范围：`session_size` 3–12，`interval_minutes` 1–240，`snooze_minutes` 1–120；`levels` 必须非空且只含 `A2`–`C2`；`popup_position` 为 `bottom_right` 或 `center`；自定义词库 `file` 只能是文件名，不能带路径分隔符；布尔字段必须是真正的布尔值。

`save_settings()` 使用“写 `.tmp` → `os.replace`”原子替换。`load_settings()` 在文件缺失、解析失败或校验失败时回退默认值，保证启动不崩溃。

### 5.4 自定义词库治理

- 支持 `.json` 与 `.csv`，单文件读取后在内存中校验，错误用 `PackValidationError` 指出第几条和原因；
- JSON 文件既能是含 `schema_version / name / description / words` 的对象，也能直接是词条数组（名称回退为文件名）；
- CSV 表头按 `word,pos,level,gloss,gloss_level,topic,meaning_zh,example` 解析，接受 UTF-8 BOM，前六列必填；
- 自定义词库 ID 由 `custom-` + 名称 slug + 文件内容 SHA-256 前 8 位组成，同一内容重复导入是幂等的，也不会覆盖内置词库；
- 导入先在设置窗口的草稿中生效，点击“保存设置”时才写入用户词库目录与 `settings.json`；
- 移除自定义词库需要确认，且只有保存时才删除仓库外的用户词库文件；删除函数拒绝任何带路径分隔符、试图越出 `packs/` 目录的文件名；
- 同一份草稿里“移除后又重新导入同一个词库”会取消待删除记录，避免保存时先写后删；
- 启动加载时，损坏或缺失的自定义词库被跳过并在设置窗口给出警告，不影响内置词库继续工作。

## 6. 代码架构

| 模块 | 职责 |
| --- | --- |
| `wordpop/models.py` | 数据类、CEFR/POS 常量、字段校验、`WordPack` / `WordEntry` |
| `wordpop/config.py` | `Settings` 数据类及校验、原子读写 |
| `wordpop/paths.py` | 数据目录、文件路径、打包后的资源定位 |
| `wordpop/packs.py` | 内置词库加载、JSON/CSV 导入、自定义词库保存/加载/删除 |
| `wordpop/quiz.py` | 出题池、干扰项选择、选项生成、判分 |
| `wordpop/storage.py` | SQLite 持久化、复习盒、组卷、统计 |
| `wordpop/autostart.py` | 当前用户 Windows `Run` 启动项 |
| `wordpop/app.py` | 组合根：托盘命令、定时器、答题会话、设置回调、退出 |
| `wordpop/ui/popup.py` | 答题弹窗、反馈状态、本组小结 |
| `wordpop/ui/settings_window.py` | 三标签设置后台、词库列表、统计图、保存/取消 |
| `wordpop/ui/tray.py` | 纯 `ctypes` 的 Windows 通知区域图标与原生右键菜单 |
| `wordpop/ui/theme.py` | 配色、字体、按钮/卡片工厂、工作区定位 |
| `wordpop/__main__.py` | 命令行参数与启动入口 |

```mermaid
flowchart LR
    Tray[TrayIcon] -->|queue commands| App[WordPopApp]
    App -->|make_question / grade| Quiz[quiz.py]
    App -->|record_answer / select_session / stats| Store[Storage]
    App -->|show| Popup[QuizPopup / SummaryPopup]
    App -->|open| Settings[SettingsWindow]
    Settings -->|read / validate / draft save| Packs[packs.py]
    Packs -->|load| Files[(builtin + custom JSON)]
    Quiz --> Models[models.py]
    Store --> DB[(progress.db)]
    Settings --> Store
    App --> Config[config.py]
    Config --> JSON[(settings.json)]
```

设计上让 `quiz.py`、`packs.py`、`storage.py`、`config.py` 与 Tk 解耦，因此可以在无图形界面的 CI 中直接测试；Tk 只出现在 `ui/` 与 `app.py`。

## 7. Windows 集成与降级

- **弹窗**：`Toplevel` 使用 `overrideredirect(True)` 自绘标题栏，支持拖动、`-topmost`、自定义位置、`Esc` / `Enter` 快捷键和点击选项；
- **工作区定位**：使用 `SystemParametersInfoW(SPI_GETWORKAREA)` 取得任务栏以外的可用区域，右下角弹窗不会被任务栏遮挡；
- **托盘**：后台线程注册隐藏 Win32 窗口类，使用 `Shell_NotifyIconW` 添加通知区域图标，`TrackPopupMenu` 返回命令后放入线程安全队列，由 Tk 主线程轮询处理；支持左键立即答题与右键菜单；
- **提示音**：使用 `winsound.MessageBeep`，失败时退化为 Tk `bell()`，并可用设置关闭；
- **登录自启**：`HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 写入 `WordPop` 值；源码模式指向 `pythonw.exe` + `run_wordpop.py --minimized`，冻结模式指向 `WordPop.exe --minimized`。保存设置时同步开关；不请求管理员权限；
- **降级**：`Shell_NotifyIconW` 在没有可用任务栏的桌面或 Explorer 未就绪时可能失败。此时 `WordPopApp` 不崩溃，而是把设置窗口作为控制窗口；若没有可用 Tk 图形环境，程序在创建根窗口时直接报错退出。非 Windows 平台可运行核心逻辑与 Tk 窗口，但不会注册托盘或开机自启。

## 8. 错误处理

- 配置损坏或越界：回退默认设置；
- 自定义词库损坏/缺失：跳过该词库并累积警告，在下次打开设置时提示；
- 出题池为空：不弹题；定时模式稍后重试，手动模式提示并打开设置；
- 出题池少于 4 词：`make_question` 抛出 `QuizUnavailable`，会话安全结束而不崩溃；
- 保存设置失败：保留设置窗口并显示错误；配置校验失败时不写磁盘；
- `Storage` 写入失败：冒泡到 UI 回调，由设置窗口捕获并提示；不用静默吞错；
- 退出时：取消 Tk 定时器、关闭当前弹窗/设置窗口、停止托盘线程并关闭 SQLite 连接。

## 9. 隐私与脱敏

### 运行时不外传任何数据

应用不使用 `requests`、`urllib`、socket 或任何网络 API；不登录、不埋点、不检查更新。所有词库、作答与统计都在本机。

### 公开仓库的脱敏范围

1. **数据文件**：`progress.db`、`settings.json`、用户词库副本、`.env*`、`.sanitize-denylist` 等在 `.gitignore` 中，并由审计脚本禁止公开；
2. **绝对路径**：文档使用 `%APPDATA%\WordPop` 占位路径；设置界面学习数据页也只显示 `%APPDATA%\WordPop`，不显示本机用户名；
3. **截图**：只使用临时隔离目录中的合成学习记录；不包含真实用户词库或真实学习统计；
4. **提交身份**：仓库级 `user.name` / `user.email` 使用中性维护者身份，不继承本机全局 Git 身份；
5. **凭据**：发布所需令牌只从本机凭据库在进程内存中读取，不写入仓库、不放进远程 URL、不打印；如果本机没有可用凭据，应停下发布步骤并请用户认证；
6. **自动审计**：`scripts/audit_public.py` 检查拟公开文本文件中的 GitHub/云服务令牌形态、私钥块、个人邮箱、Windows/POSIX 用户目录、私有网段 IP、URL 内嵌凭据、禁止公开的文件名；同时把当前用户主目录、仓库绝对路径、全局 Git 姓名/邮箱当作动态敏感词，只报告行号与规则而不输出匹配内容；
7. **历史审计**：`--history` 检查每个提交的作者/提交者身份是否与全局身份相同，以及历史中出现过的文件名是否违反公开规则；
8. **人工复核**：脚本不 OCR 图片、不检查 Git 远端配置，也不能证明绝对安全；发布前仍需人工查看截图、`git status`、`git log --stat` 与 Release 资产。

## 10. 验证策略

| 层级 | 工具/文件 | 覆盖 |
| --- | --- | --- |
| 数据与配置 | `tests/test_config.py`、`tests/test_packs.py` | 默认值、范围校验、原子保存、坏配置回退、内置词库计数、等级约束、重复词/不合法字段 |
| 出题 | `tests/test_quiz.py` | 等级筛选、题池去重、每个内置词的四个选项、干扰项质量、确定性、小词库降级、判分边界 |
| 存储 | `tests/test_storage.py` | 盒升级/封顶/重置、组卷顺序、强化模式、统计、持久化与重置 |
| 导入 | `tests/test_packs.py` | 示例 JSON/CSV、BOM、缺列、非法字段、保存/加载/删除、越界文件名拒绝 |
| CLI | `tests/test_cli.py` | `--version`、`--stats` JSON |
| 界面 | `tests/test_ui_smoke.py` | Windows 上真实创建 Tk 窗口：5 题会话、答错反馈、答对推进、小结、三标签设置、导入自定义词库、保存设置 |
| 发布安全 | `tests/test_audit_public.py` | 审计脚本自身对令牌、邮箱、路径、私有 IP、动态敏感词与禁止文件名的识别 |
| 真实产物 | 人工/截图 | 真实 Tk 窗口截图、PyInstaller 单文件 EXE 启动验证、公开仓库页面与 Release 核验 |

当前共 50 项 `unittest`，其中 Windows UI 冒烟测试在其他平台跳过。CI 同时运行 Ubuntu（Python 3.9 使用 22.04 镜像）/ Windows 与 Python 3.9 / 3.12。截图由 `scripts/capture_screenshots.py` 在 Windows 上从真实窗口生成；发布 EXE 由 `.github/workflows/release.yml` 在 `v*` 标签上构建。

### 关于托盘验证

在没有 Explorer 任务栏的受限/隔离桌面上，`Shell_NotifyIconW` 会失败，因此自动化与本次真实窗口验证覆盖了“无托盘 → 设置窗口兜底”和 `--quiz` 直接弹题路径；正常 Windows 桌面上的托盘命令和无托盘降级路径共用同一套命令队列与 `WordPopApp` 处理逻辑。托盘注册本身仍需在带任务栏的普通 Windows 桌面上人工看一眼图标是否出现。

## 11. 取舍与后续方向

**已做的取舍**

- 用零第三方运行依赖换取极低安装成本：界面是 Tkinter，而不是 Electron/WebView；
- 用 112 条人工编写、可校验的词条换取“离线、稳定、无版权风险”，不追求词量；
- 用规则化干扰项筛选换取可解释和可单元测试，不引入本地嵌入模型；
- 用单文件 EXE + 源码双路径发布，兼顾普通用户和贡献者；
- 用用户级启动项而不是 Windows 服务，符合“轻量后台工具”的定位。

**可继续做**

- 词库与音频：增加词族、音标、TTS 或导出 Anki；
- 语义干扰项：引入人工标注的 `confusable_with` 关系，或离线嵌入模型作为可选增强；
- 更多词源：CEFR-J、NGSL 等有明确开放许可的词表（必须保留许可与署名）；当前未引入第三方词表；
- 学习分析：按词性/主题/遗忘曲线统计、每日目标；
- 应用签名与自动更新；
- 更细的 DPI 适配与高对比度主题。

## 12. 相关文档

- [README](../README.md)
- [Skills 总结](SKILLS.md)
- [WordPop Maintainer Skill](../skills/wordpop-maintainer/SKILL.md)
- [贡献指南](../CONTRIBUTING.md)
- [变更记录](../CHANGELOG.md)

# WordPop 设计文档（v0.2.0）

> 用更简单的英文，解释更值得记的英文。

## 1. 产品定位

WordPop 是一个面向中文英语学习者的 Windows 桌面弹窗工具。它把一次学习压缩成 10–30 秒的主动回忆：

1. 在合适的时机弹出一张卡片；
2. 给出一个目标英文单词；
3. 给出四个**英文释义**，选出意思最接近的一个；
4. 如果这个词已经很熟，可以不作答，直接标记为熟词；
5. 作答后看到对错、中文对照、例句和下次复习时间；
6. 答完一组看到小结，程序回到托盘等待下一轮；
7. 在设置后台按考试或领域选题、管理熟词，并查看逐词记忆曲线。

### 目标

- 用**比目标词更简单的英文**解释目标词，训练“英文词形 → 英文概念”的直接连接；
- 通过同词性、不同主题的干扰项制造“需要真正理解”的辨析，而不是背选项位置；
- 提供四级、六级、考研与多个领域词组，让用户按目标选择题库；
- 尊重“这个词我已经会了”的真实状态：一键标熟词，不再重复打扰；
- 用透明、可解释的记忆曲线帮助用户理解“什么时候该复习、为什么会忘”；
- 所有学习数据、词库和配置都留在本机；
- 交付一个可以公开、可以复现测试、可以持续维护的仓库。

### 非目标（v0.2.0）

- 不做完整词典或在线词典聚合器；
- 不宣称内置四六级/考研词表是官方大纲全量数据；
- 不接入账号、云同步、排行榜或遥测；
- 不做移动端、浏览器扩展或语音识别；
- 不使用大模型实时生成释义——内置题目必须离线可复现；
- 不把 75% 目标保持率的指数遗忘模型包装成经过心理测量学验证的精确预测。

## 2. 核心学习闭环

```text
托盘/定时器
    │ 到期或用户点击“立即背一组”
    ▼
按所选词库 + 难度构建目标词池
    │ 到期旧词优先 → 新词 →（手动加练时）未来到期词
    ▼
生成四选一英文释义题（干扰项来自完整支持池）
    │
    ├─ 用户选择答案 → 反馈 / 更新记忆状态与复习事件 / 推进下一题
    ├─ 用户按 K 或点按钮“标为熟词” → 移出常规复习 / 记事件 / 推进下一题
    └─ 用户关闭弹窗 → 未完成则稍后提醒
    │
    ▼
本组小结（正确率按已作答题计算，熟词单列）
    │
    ▼
设置下一次弹窗时间；设置后台可查看记忆曲线、调整词库与熟词
```

已作答或已标熟词的题会正常保存；提前关闭时本组剩余题不再继续，程序在“稍后提醒”时间后再次弹出。

## 3. 题库与分类

### 3.1 词库分类

每套词库有 `category` 字段，设置后台按以下分类分组：

| 分类 | 标签 | 词库 |
| --- | --- | --- |
| `general` | 通用基础 | `core` 核心高频、`campus` 校园进阶、`advanced` 高阶表达 |
| `exam` | 考试词汇 | `cet4` 四级核心 CET-4、`cet6` 六级进阶 CET-6、`kaoyan` 考研英语 |
| `domain` | 领域词汇 | `business` 商务职场、`tech` 科技互联网、`health` 医疗健康、`environment` 环境与能源 |
| `custom` | 自定义词库 | 用户导入的 JSON / CSV 词库（始终归入此分类） |

内置 10 套共 **252** 个词条：

| 词库 | 词数 | 等级分布 |
| --- | --- | --- |
| `core` 核心高频 | 40 | A2 × 19 · B1 × 21 |
| `campus` 校园进阶 | 36 | B1 × 14 · B2 × 22 |
| `advanced` 高阶表达 | 36 | B2 × 9 · C1 × 21 · C2 × 6 |
| `cet4` 四级核心 CET-4 | 20 | B1 × 12 · B2 × 8 |
| `cet6` 六级进阶 CET-6 | 20 | B2 × 8 · C1 × 12 |
| `kaoyan` 考研英语 | 20 | B2 × 5 · C1 × 11 · C2 × 4 |
| `business` 商务职场 | 20 | B1 × 4 · B2 × 10 · C1 × 6 |
| `tech` 科技互联网 | 20 | B2 × 10 · C1 × 10 |
| `health` 医疗健康 | 20 | B1 × 4 · B2 × 7 · C1 × 9 |
| `environment` 环境与能源 | 20 | B2 × 8 · C1 × 12 |
| **合计** | **252** | A2 × 19 · B1 × 55 · B2 × 87 · C1 × 81 · C2 × 10 |

CEFR 与释义等级均为项目内的编辑估计；内置词条、释义、例句均自编，不来自版权词典抓取。考试词库挑选的是对应场景的常见词，而不是官方大纲的全量列表。

### 3.2 数据约束：让“更简单的英文”可执行

每个词条必须包含：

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

允许的释义等级范围：

| 目标等级 `level` | 即 `gloss_level` 可为 |
| --- | --- |
| A2 | A1 |
| B1 | A1、A2 |
| B2 | A1、A2、B1 |
| C1 | A1、A2、B1、B2 |
| C2 | A1、A2、B1、B2、C1 |

A1 不作为目标等级，因为它没有更简单的 CEFR 等级可用。`build_word_entry()` 在导入、保存与加载阶段执行校验；失败时错误信息包含词库名、第几条和原因。

## 4. 出题算法

### 4.1 目标词池与支持词池

v0.2.0 将两件事分开：

- **目标词池 `pool`**：由“已启用的词库 ∩ 已选目标等级”构建。用户只会被考到这些词。同一目标词在不同词库重复出现时只保留第一次。
- **支持词池 `support_pool`**：由全部已加载词库（含未启用的内置词库）在全部目标等级上构建，只用于选择干扰项的英文释义，不会成为题干目标词。

这样即使用户在快捷选题库里只选“四级”（20 词）或“商务职场”（20 词），干扰项仍可从完整的 252 词支持池里挑选，持续满足“同词性、不同主题、低等级”的质量条件。`quiz.make_question(entry, pool)` 的第二个参数在应用里传的是 `support_pool`；直接调用时可以传任意候选池，小池会走降级逻辑。

### 4.2 干扰项选择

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

- 内置 252 词完整支持池下，每个词条的全部选项都满足：四个选项文本互不相同，三个干扰项来自其他词条、同词性、与目标词主题不同、三个干扰项彼此主题不同、释义等级严格低于目标词；
- 自动化测试覆盖全部 252 个词条各 7 个随机种子（1,764 题），并有额外的“单套词库作目标 + 完整支持池”检查；开发过程中另做过 8 个种子的 2,016 题全量检查，零违规；
- 只启用单套词库且绕过应用直接把该小池传给 `make_question` 时，某些同词性候选不足，会降级；应用始终传 `support_pool`，因此正常使用不受影响；
- 选择使用 `random.Random` 实例，测试可给定种子复现。

### 4.3 选项与判分

- 正确选项是 `entry.gloss` 原文，三个干扰项是三个不同候选词条的 `gloss` 原文；
- 选项顺序随机打乱，`Question.correct_index` 指向正确项；
- `grade(question, selected_index)` 只接受 `0..3` 的整数，返回是否与正确索引相等；
- 判分不比较文本相似度；正确项在出题时已由数据编写与人工挑选确定为“最接近”。

### 4.4 作答与熟词反馈

**正常作答**：

1. 禁用所有选项与“标为熟词”按钮；
2. 正确项标绿并加 `✓`，选错的项标红并加 `✕`，其余置灰；
3. 调取 `storage.record_answer()` 更新盒子、个人记忆系数、失误次数、到期时间，并写入一条 `answer` 复习事件；
4. 显示答对/答错、下次复习时间、中文对照、例句；如果自定义词条没有中文/例句，显示正确释义原文。

**标为熟词**（弹窗按钮或快捷键 `K`）：

1. 不需要作答，直接调用 `storage.mark_known()`；
2. 写入 `known = 1`、`known_at = now`、`box = 4`、`ease = max(ease, 1.3)`、`due_at = now + 30 天`，保留既有 `times_seen / times_correct / lapses`，并写入 `known` 事件；
3. 弹窗反馈“已标为熟词 / 已移出常规复习”，同时仍展示中文与例句；
4. 本组 `answered` 加一、`known` 加一；小结的正确率分母为 `total - known`，熟词单列；
5. 熟词不会进入此后的定时组卷或手动“立即背一组”。

**移回学习**：在“设置 → 记忆曲线”里可把熟词移回。`unmark_known()` 清除熟词状态，置 `box = 1`、`ease = 1.0`、`due_at = now`、`last_seen = now`，立即进入待复习队列，并写入 `unmark` 事件。

## 5. 复习调度与记忆曲线

### 5.1 基准间隔与个人记忆系数

仍采用五个复习盒，但实际间隔加入个人化系数 `ease`：

| 盒 `box` | 何时进入 | 基准间隔 |
| --- | --- | --- |
| 0 | 新词答错，或任何学习中词答错 | 10 分钟 |
| 1 | 新词首次答对，或盒 0 答对 | 1 天 |
| 2 | 盒 1 答对 | 3 天 |
| 3 | 盒 2 答对（达到“已掌握”） | 7 天 |
| 4 | 盒 3 及以上答对 | 14 天（封顶） |

`ease` 初始为 `1.0`，范围 `[0.7, 1.6]`：

- 答对：`ease = min(1.6, ease + 0.10)`；
- 答错：`ease = max(0.7, ease - 0.15)`，`box = 0`，`lapses += 1`；
- 新词首次答对：`box = 1`，`ease = 1.10`，实际间隔约 1.1 天；
- 新词首次答错：`box = 0`，`ease = 0.85`，实际间隔约 8.5 分钟。

`due_at = now + round(基准间隔[new_box] × ease)`。旧版迁移记录没有 `ease` 时按 `1.0` 处理，首次继续作答后按新规则调整。标为熟词单独使用 30 天长期间隔（`KNOWN_INTERVAL_SECONDS`）。

### 5.2 记忆曲线数学模型

记复习后经过的时间为 `t`（天），保持率为：

```text
R(t) = 0.5 ^ (t / 半衰期)
```

对于学习中词：

```text
计划间隔 = 基准间隔[box] × ease
半衰期 = (计划间隔 / 86400) / log2(1 / 0.75)
```

这样当 `t = 计划间隔` 时，`R = 0.75`，即到期点正好对应目标保持率 75%。对于熟词，计划间隔取 30 天，因此它的半衰期约 72.3 天，当前保持率从 1.0 缓慢衰减。对 `t < 0`（上次复习之前）保持率截断为 1.0；界面绘制时只从上次复习时刻开始（最多回看 5 天），不虚构更早的曲线。

`storage.memory_curve(progress, now, ...)` 返回按天偏移与保持率组成的采样点、当前保持率、半衰期、到期天数、目标保持率。`memory_snapshot(entries, now, days=7)` 汇总：

- 学习中平均保持率（不含熟词）；
- 保持率低于 60% 的风险词数；
- 已到期需复习词数（不含新词与熟词）；
- 熟词数；
- 未来 7 天的到期预测（今天/24 小时内，以及后续每天的桶；不计新词与熟词）。

### 5.3 组卷顺序

`select_session(entries, limit, force, now)`：

1. 跳过所有 `known = 1` 的词；
2. 已存在且 `due_at <= now` 的学习词，按 `(due_at, 池内顺序)` 升序；
3. 从未学习过的新词，按池内顺序；
4. 若手动/强化 `force=True`，再按 `(due_at, 池内顺序)` 追加尚未到期的学习词；
5. 去重后取前 `limit` 个。

定时弹窗 `force=False`：没有到期词或新词时不弹出；空闲检查间隔取 `min(interval, 15 分钟)`。手动“立即背一组”始终 `force=True`；若目标词池全部是熟词，则给出提示，引导到“设置 → 记忆曲线”移回。

### 5.4 组结束、提前关闭与统计口径

- 最后一题点“查看本组结果”后：`next_popup_at = now + interval_minutes × 60`；
- 用户提前关闭未完成的一组：`next_popup_at = now + snooze_minutes × 60`；
- 已答完/标完最后一题但没点“查看结果”就关闭：按完成一组处理；
- `answered` 包含普通作答和标熟词的题；`correct` 只统计答对；`known` 统计本组标熟词数；
- 本组正确率 = `correct / (total - known)`；若全组都是熟词，显示“全组熟词 / 已收入熟词本”；
- 全局学习统计：
  - `attempts`、`correct`、`accuracy` 只来自实际作答，标熟词不计入作答次数；
  - `mastered = (box ≥ 3 且非熟词) + 熟词数`；
  - `due_now` 包含未学习的新词与已到期的学习词，不包含熟词；
  - `seen_count` 包含已学习的词与熟词。

## 6. 数据与配置

### 6.1 本地文件

默认目录为 `%APPDATA%\WordPop\`（非 Windows 为 `~/.config/wordpop/`），可用 `WORDPOP_HOME` 覆盖：

| 文件 | 内容 |
| --- | --- |
| `settings.json` | 用户设置，JSON，UTF-8 |
| `progress.db` | SQLite 学习记录与复习事件 |
| `packs/<custom-id>.json` | 导入并保存后的自定义词库副本 |

### 6.2 SQLite 表与 v0.1 → v0.2 迁移

```sql
CREATE TABLE IF NOT EXISTS progress (
    word TEXT PRIMARY KEY,
    box INTEGER NOT NULL DEFAULT 0,
    times_seen INTEGER NOT NULL DEFAULT 0,
    times_correct INTEGER NOT NULL DEFAULT 0,
    last_seen REAL NOT NULL,
    due_at REAL NOT NULL,
    known INTEGER NOT NULL DEFAULT 0,
    known_at REAL,
    ease REAL NOT NULL DEFAULT 1.0,
    lapses INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS review_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL,
    at REAL NOT NULL,
    kind TEXT NOT NULL,               -- answer / known / unmark
    correct INTEGER,                  -- 1 / 0 / NULL
    box_after INTEGER NOT NULL,
    ease_after REAL NOT NULL,
    due_after REAL NOT NULL
);
```

打开 `Storage(path)` 时先 `CREATE TABLE IF NOT EXISTS`，再读取 `PRAGMA table_info(progress)`，如果旧库缺少 `known / known_at / ease / lapses` 就逐列 `ALTER TABLE ... ADD COLUMN`（默认值分别为 `0 / NULL / 1.0 / 0`），然后创建 `review_events` 与索引。迁移不删除、不重置旧行，因此 v0.1.0 的盒子与到期时间完整保留。该路径有独立的旧表结构迁移测试。

`Storage.reset_progress()` 同时清空 `progress` 与 `review_events`，不影响设置或词库。

### 6.3 Settings 字段

```json
{
  "enabled_packs": [
    "core", "campus", "advanced",
    "cet4", "cet6", "kaoyan",
    "business", "tech", "health", "environment"
  ],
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

新安装默认启用全部 10 套内置词库。旧版设置文件按原样加载（不会强行打开新词库）。

校验范围：`session_size` 3–12，`interval_minutes` 1–240，`snooze_minutes` 1–120；`levels` 必须非空且只含 `A2`–`C2`；`popup_position` 为 `bottom_right` 或 `center`；自定义词库 `file` 只能是文件名，不能带路径分隔符；布尔字段必须是真正的布尔值。`save_settings()` 写 `.tmp` 后 `os.replace` 原子替换；`load_settings()` 在文件缺失、解析失败或校验失败时回退默认值。

### 6.4 自定义词库治理

- 支持 `.json` 与 `.csv`，单文件读取后在内存中校验，错误用 `PackValidationError` 指出第几条和原因；
- JSON 对象支持 `schema_version / name / description / category / words`；内置 `category` 只能是 `general / exam / domain`，自定义导入始终归为 `custom`；也接受直接的词条数组（名称回退为文件名）；
- CSV 表头按 `word,pos,level,gloss,gloss_level,topic,meaning_zh,example` 解析，接受 UTF-8 BOM，前六列必填；
- 自定义词库 ID 由 `custom-` + 名称 slug + 文件内容 SHA-256 前 8 位组成，同一内容重复导入幂等，也不会覆盖内置词库；
- 导入先在设置窗口草稿中生效，保存时才写入用户词库目录与 `settings.json`；
- 移除自定义词库需确认，保存时才删除文件；删除函数拒绝任何带路径分隔符、试图越出 `packs/` 目录的文件名；
- 同一次草稿里“移除后又重新导入同一词库”会取消待删除记录；
- 加载时损坏或缺失的自定义词库被跳过并告警，不影响内置词库启动。

## 7. 代码架构

| 模块 | 职责 |
| --- | --- |
| `wordpop/models.py` | 数据类、CEFR/POS/词库分类常量、字段校验、`WordPack` / `WordEntry` |
| `wordpop/config.py` | `Settings` 数据类及校验、原子读写、默认启用词库 |
| `wordpop/paths.py` | 数据目录、文件路径、打包后的资源定位 |
| `wordpop/packs.py` | 10 套内置词库加载、JSON/CSV 导入、分类、自定义词库保存/加载/删除 |
| `wordpop/quiz.py` | 目标/支持词池、干扰项选择、选项生成、判分 |
| `wordpop/storage.py` | SQLite 迁移、熟词、个人化间隔、复习事件、记忆曲线、组卷、统计 |
| `wordpop/autostart.py` | 当前用户 Windows `Run` 启动项 |
| `wordpop/app.py` | 组合根：托盘命令、定时器、答题会话、目标池/支持池、设置回调、退出 |
| `wordpop/ui/popup.py` | 答题弹窗、标熟词、反馈状态、本组小结 |
| `wordpop/ui/settings_window.py` | 四标签设置后台、分类词库、快捷选题、统计图、记忆曲线页、保存/取消 |
| `wordpop/ui/tray.py` | 纯 `ctypes` 的 Windows 通知区域图标与原生右键菜单 |
| `wordpop/ui/theme.py` | 配色、字体、按钮/卡片工厂、工作区定位 |
| `wordpop/__main__.py` | 命令行参数与启动入口 |

```mermaid
flowchart LR
    Tray[TrayIcon] -->|queue commands| App[WordPopApp]
    App -->|target pool + support pool| Quiz[quiz.py]
    App -->|record_answer / mark_known / select_session / memory| Store[Storage]
    App -->|show| Popup[QuizPopup / SummaryPopup]
    App -->|open| Settings[SettingsWindow]
    Settings -->|read / validate / draft save| Packs[packs.py]
    Packs -->|load| Files[(10 builtin + custom JSON)]
    Quiz --> Models[models.py]
    Store --> DB[(progress.db + review_events)]
    Settings --> Store
    App --> Config[config.py]
    Config --> JSON[(settings.json)]
```

`quiz.py`、`packs.py`、`storage.py`、`config.py` 与 Tk 解耦，可在无图形界面的 CI 中直接测试；Tk 只出现在 `ui/` 与 `app.py`。

## 8. Windows 集成与降级

- **弹窗**：`Toplevel` 使用 `overrideredirect(True)` 自绘标题栏，支持拖动、`-topmost`、自定义位置、`Esc` / `Enter` / `K` 快捷键和点击选项；
- **工作区定位**：`SystemParametersInfoW(SPI_GETWORKAREA)` 取得任务栏以外区域；弹窗高度随选项换行、反馈面板与新增的熟词按钮自适应，保持底部锚定；
- **托盘**：后台线程注册隐藏 Win32 窗口类，`Shell_NotifyIconW` 添加通知区域图标，`TrackPopupMenu` 返回命令后进入线程安全队列，由 Tk 主线程轮询；左键立即答题，右键菜单提供立即答题 / 设置 / 暂停或继续提醒 / 退出；
- **提示音**：`winsound.MessageBeep`，失败时退化为 Tk `bell()`，可在设置关闭；
- **登录自启**：写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 的 `WordPop` 值；源码模式指向 `pythonw.exe` + `run_wordpop.py --minimized`，冻结模式指向 `WordPop.exe --minimized`，不需要管理员权限；
- **降级**：无任务栏/Explorer 未就绪时 `Shell_NotifyIconW` 可能失败；`WordPopApp` 不崩溃，转为把设置窗口作为控制入口。非 Windows 可运行核心逻辑与 Tk 窗口，但不会注册托盘或开机自启；
- **退出**：取消 Tk 定时器、关闭当前弹窗/设置窗口、停止托盘线程并关闭 SQLite 连接。

## 9. 错误处理

- 配置损坏或越界：回退默认设置；
- 自定义词库损坏/缺失：跳过该词库并累积警告，下次打开设置时提示；
- 目标词池为空：不弹题；定时模式稍后重试，手动模式提示并打开设置；
- 目标词全部是熟词且手动加练：不弹题，提示到“设置 → 记忆曲线”移回；
- 目标词池少于 4 词：`make_question` 抛出 `QuizUnavailable`，会话安全结束而不崩溃；
- 保存设置失败：保留设置窗口并显示错误；配置校验失败不写盘；
- 旧数据库迁移：逐列检查，存在则跳过；异常向上抛出，不悄悄重置用户进度；
- 退出时取消定时器、销毁窗口、停止托盘、关闭数据库。

## 10. 隐私与脱敏

### 运行时不外传任何数据

应用不使用 `requests`、`urllib`、socket 或任何网络 API；不登录、不埋点、不检查更新。词库、作答、复习事件与统计都在本机。

### 公开仓库的脱敏范围

1. **数据文件**：`progress.db`、`settings.json`、用户词库副本、`.env*`、`.sanitize-denylist` 等在 `.gitignore` 中，并由审计脚本禁止公开；
2. **绝对路径**：文档使用 `%APPDATA%\WordPop` 占位路径；设置界面学习数据页仅显示 `%APPDATA%\WordPop`，不显示本机用户名；
3. **截图**：由 `scripts/capture_screenshots.py` 在临时隔离目录中生成合成答题与记忆记录；不包含真实用户词库、真实学习统计或本机路径；
4. **提交身份**：仓库级 `user.name` / `user.email` 使用中性维护者身份，不继承本机全局 Git 身份；
5. **凭据**：发布所需令牌只在进程内存中从系统凭据库读取，不写入仓库、不放进远程 URL、不打印；凭据缺失时停下发布并请用户认证；
6. **自动审计**：`scripts/audit_public.py` 检查拟公开文本文件中的 GitHub/云服务令牌形态、私钥块、个人邮箱、Windows/POSIX 用户目录、私有网段 IP、URL 内嵌凭据、禁止公开的文件名；同时把当前用户主目录、仓库绝对路径、全局 Git 姓名/邮箱当作动态敏感词，只报告位置与规则；
7. **历史审计**：`--history` 检查所有提交的作者/提交者身份是否与全局身份相同，以及历史文件名是否违反公开规则；
8. **人工复核**：脚本不 OCR 图片、不检查 Git 远端配置，也不能证明绝对安全；发布前仍需人工查看截图、`git status`、`git log --stat` 与 Release 资产。

## 11. 验证策略

| 层级 | 工具/文件 | 覆盖 |
| --- | --- | --- |
| 数据与配置 | `tests/test_config.py`、`tests/test_packs.py` | 默认值、范围校验、原子保存、坏配置回退；10 套词库计数/分类/等级约束/唯一性；JSON/CSV 导入、删除、越界文件名拒绝 |
| 出题 | `tests/test_quiz.py` | 等级筛选、题池去重、全部内置词的干扰项质量、释义等级、单套词库 + 完整支持池、确定性、小池降级、判分边界 |
| 存储与迁移 | `tests/test_storage.py` | 个人化间隔与 ease 边界、答错重置、组卷顺序、熟词排除与移回、复习事件、记忆曲线公式（到期 R=0.75）、记忆快照/预测、旧库原地迁移、重置 |
| CLI | `tests/test_cli.py` | `--version`、`--stats` JSON |
| 界面 | `tests/test_ui_smoke.py` | Windows 上真实 Tk：5 题会话、答错反馈、答对推进、小结；导入自定义词库并保存；标为熟词、熟词在记忆曲线页移回、搜索/筛选、快捷选题库计数 |
| 发布安全 | `tests/test_audit_public.py` | 审计脚本对令牌、邮箱、路径、私有 IP、动态敏感词与禁止文件名的识别 |
| 真实产物 | 截图、PyInstaller 单文件 EXE、GitHub | 真实 Tk 截图人工查看；EXE 实际启动并弹题；公开仓库文件与 Release 资产/校验和核对 |

当前共 **58 项** `unittest`；Windows UI 冒烟测试在其他平台跳过。CI 运行 Ubuntu（3.9 使用 22.04 镜像）/ Windows 与 Python 3.9 / 3.12。截图由 `scripts/capture_screenshots.py` 在 Windows 上从真实窗口生成；发布 EXE 由 `.github/workflows/release.yml` 在 `v*` 标签上构建。

### 关于托盘验证

在没有 Explorer 任务栏的受限/隔离桌面上，`Shell_NotifyIconW` 会失败，因此自动化与真实窗口验证覆盖了“无托盘 → 设置窗口兜底”和 `--quiz` 直接弹题路径；正常 Windows 桌面上的托盘命令与无托盘路径共用同一套命令队列与 `WordPopApp` 逻辑。托盘图标本身仍需在带任务栏的普通 Windows 桌面上人工看一眼是否出现。

## 12. 取舍与后续方向

**已做的取舍**

- 用零第三方运行依赖换取极低安装成本：界面是 Tkinter，而不是 Electron/WebView；
- 用 252 条人工编写、可校验的词条覆盖通用/考试/领域，追求质量与版权清晰，不追求完整词量；
- 用“目标池 / 支持池分离”同时满足自由选题与干扰项质量，而不是让用户为了凑干扰项被迫启用额外题库；
- 用透明的指数遗忘模型与可解释的 ease，而不是黑盒预测；曲线用于指导节奏，不做科学化过度承诺；
- 用规则化干扰项筛选换取可解释和可单元测试，不引入本地嵌入模型；
- 用用户级启动项而不是 Windows 服务，符合“轻量后台工具”的定位。

**可继续做**

- 扩充更多考试/领域词库（建议保持每个词性至少 4 个不同主题），并加入词族、音标、TTS 或导出 Anki；
- 语义干扰项：增加人工标注的 `confusable_with` 关系，或离线嵌入模型作为可选增强；
- 记忆模型演进：可考虑 FSRS 等更复杂的调度，但必须保留旧库迁移与可解释视图；
- 学习分析：按词性/主题/遗忘曲线统计、每日目标、导出复习事件；
- 应用签名、自动更新、高对比度主题与更细的 DPI 适配。

## 13. 相关文档

- [README](../README.md)
- [Skills 总结](SKILLS.md)
- [WordPop Maintainer Skill](../skills/wordpop-maintainer/SKILL.md)
- [贡献指南](../CONTRIBUTING.md)
- [变更记录](../CHANGELOG.md)

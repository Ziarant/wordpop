<div align="center">
  <img src="assets/wordpop-256.png" width="112" alt="WordPop 应用图标">
  <h1>WordPop · 弹窗背单词</h1>
  <p><strong>用更简单的英文，解释更值得记的英文。</strong></p>
  <p>
    <a href="https://github.com/Ziarant/wordpop/actions/workflows/ci.yml"><img src="https://github.com/Ziarant/wordpop/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/Ziarant/wordpop/releases/latest"><img src="https://img.shields.io/github/v/release/Ziarant/wordpop?display_name=tag&sort=semver" alt="最新 Release"></a>
    <img src="https://img.shields.io/badge/python-3.9%2B-0E6B5C" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/license-MIT-D5963D" alt="MIT License">
  </p>
  <p>Windows 原生弹窗 · 四选一英文释义 · 四级 / 六级 / 考研 / 领域词库 · 熟词 · 记忆曲线 · 本地离线</p>
</div>

> **v0.2.0 更新**：题库扩充至 **252 词 / 10 套词库**，新增四级、六级、考研以及商务、科技、医疗、环境词库与“快速选题库”；答题弹窗新增“一键标为熟词”；新增逐词**记忆曲线**、个人化复习间隔和熟词管理。旧版进度会自动迁移，详见 [CHANGELOG](CHANGELOG.md)。

---

**WordPop 是一个 Windows 桌面背单词工具。** 它会在你工作或学习的间隙弹出一张小卡片：上面是一个目标单词，下面是四个英文释义，你要选出**意思最接近**的那一个。

它和常见的“单词 → 中文”选择题不同：四个选项全部是英文，而且释义用词刻意比目标词**至少低一个 CEFR 级别**。例如给 `exhausted` 的选项里会出现 `very tired`，而不是同等级的 `fatigued`。答完后才显示中文对照、例句和下次复习时间；如果这个词你已经很熟，也可以不答，直接点“我熟悉这个词 · 直接标为熟词”。

| 答题：四个低阶英文释义 + 一键标熟词 | 答后反馈：对错、中文、例句与下次复习 |
| --- | --- |
| ![答题界面](docs/screenshots/quiz-question.png) | ![反馈界面](docs/screenshots/quiz-feedback.png) |

| 我熟悉这个词：直接标为熟词 | 记忆曲线：逐词保持率、半衰期与到期点 |
| --- | --- |
| ![标为熟词](docs/screenshots/quiz-known.png) | ![记忆曲线](docs/screenshots/settings-memory.png) |

<details>
<summary>查看词库快捷选择、学习数据与弹窗节奏截图</summary>

| 词库与难度（分类 + 快速选题库） | 学习数据 |
| --- | --- |
| ![词库与难度设置](docs/screenshots/settings-packs.png) | ![学习数据](docs/screenshots/settings-stats.png) |

![弹窗节奏设置](docs/screenshots/settings-schedule.png)

</details>

## 核心设计

1. **先保证“释义真的更简单”**：每个词条同时声明目标等级 `level` 和释义等级 `gloss_level`，导入与启动时都会校验 `gloss_level < level`，不满足就不能进入词库。
2. **四个选项都必须是英文释义**：正确项是目标词的低阶英文解释；三个干扰项来自其他词条的释义，优先同词性、不同主题、彼此不同主题，且释义等级同样低于目标词。内置 252 词全池的 2,016 道随机抽题检查零违规。
3. **题干选词与干扰项分离**：**题目只会考你勾选的词库与难度**；干扰项释义则可以从完整已加载词库中挑选。这样即使只选“四级”或“商务职场”，也仍然有足够多合适的低阶干扰项。只有自定义词库可选候选不足时才会逐级降级。
4. **答完再揭晓**：中文对照和例句只在作答后出现，避免中文或例句提前泄露答案。
5. **熟词直接跳过**：弹窗底部有“我熟悉这个词 · 直接标为熟词”按钮（快捷键 `K`）。标为熟词后不再进入定时/手动组卷，不参与正确率分母，但会保留长期记忆曲线，可在“设置 → 记忆曲线”中一键移回。
6. **透明、可解释的记忆曲线**：每答一次都会更新该词的记忆状态；到期时间由基准间隔 × 个人记忆系数决定，曲线按 `R(t) = 0.5^(t / 半衰期)` 预测保持率，到期时保持率为 75%。
7. **词源、难度、节奏全部可配置**：全部在设置窗口完成；学习数据只保存在本机，不登录、不联网。

更完整的架构、算法与取舍见 [设计文档](docs/DESIGN.md)。

## 下载与运行

### 方式 A：下载 Windows 可执行文件

前往 [Releases](https://github.com/Ziarant/wordpop/releases/latest) 下载 `WordPop.exe`（约 12 MB，64 位 Windows 10/11，单文件、免安装、无需 Python）。

> 可执行文件没有购买代码签名证书，首次运行时 Windows SmartScreen 可能提示“未知发布者”。请只从本仓库的 Releases 页面下载，并用同页提供的 `.sha256` 文件核对校验值。

### 方式 B：从源码运行

要求 **Python 3.9+**（Windows 官方安装包默认包含 Tkinter），运行时不需要安装任何第三方 Python 包。

```powershell
# 启动应用：常驻系统托盘，约 2 秒后弹出第一组
py -3 run_wordpop.py

# 也可以直接打开设置，或立刻来一组
py -3 run_wordpop.py --settings
py -3 run_wordpop.py --quiz
```

也可以双击 [run-wordpop.cmd](run-wordpop.cmd)。它会优先使用 `pyw` / `pythonw` 启动，不保留控制台窗口。

其他命令：

```powershell
py -3 -m wordpop --stats    # 输出学习统计 JSON 后退出
py -3 -m wordpop --version
```

首次运行没有配置时，默认启用全部 10 套内置词库和 A2–C2 五个难度。若系统托盘不可用（例如非 Windows 或受限桌面），程序会自动打开设置窗口作为可见的控制入口；设置窗口关闭后程序退出。

### 从 v0.1.0 升级

- 直接覆盖 EXE 或更新源码即可；打开旧版 `progress.db` 时会自动补列并新建复习事件表，**已有答题记录、盒子和到期时间全部保留**；
- 旧版的 `settings.json` 会继续沿用其中已启用的词库（通常是 `core / campus / advanced`），所以升级后默认不会自动把新题库混进你的复习计划。到“设置 → 词库与难度”点“四级 / 六级 / 考研 / 某个领域”的快捷按钮，或手动勾选即可；
- 旧记录没有个人记忆系数时按 `1.0` 处理，下一次作答开始按新的记忆表现调整间隔。

## 怎么用

- **选择答案**：点击选项，或按 `1–4` / `A–D`。
- **标为熟词**：点击选项下方的“我熟悉这个词 · 直接标为熟词”，或按 `K`。该词会立即移出常规复习，并在本组小结中单独列出；它不会计入正确率。
- **查看反馈**：答对会显示绿色，答错时正确项标绿、你的选择标红；下方显示中文、例句和下次复习时间。
- **继续**：答完后按 `Enter`、空格或点击“下一题”；整组结束后弹出小结，可按 `R` 再来一组。
- **稍后再说**：按 `Esc` 或点右上角 `×` 关闭未完成的弹窗，程序默认在 10 分钟后（可调）再提醒。
- **后台常驻**：Windows 托盘图标右键菜单提供“立即背一组 / 设置… / 暂停或继续提醒 / 退出 WordPop”。左键单击托盘图标也会立即来一组。
- **提醒间隔**：完成一组后，下一组默认在 30 分钟后（可调）出现；关闭“启用定时提醒”后只保留手动开始。

### 间隔复习与记忆曲线

| 状态 | 基准间隔 | 新词首次作答后的实际间隔（记忆系数 1.10 / 0.85） |
| --- | --- | --- |
| 新词 · 答错 | 约 10 分钟 | 约 8.5 分钟 |
| 首次答对 / 连续答对 1 次 | 1 天 | 约 1.1 天 |
| 连续答对 2 次 | 3 天 | 约 3.3 天 |
| 连续答对 3 次（达到“已掌握”） | 7 天 | 约 7.7 天 |
| 连续答对 4 次及以上 | 14 天 | 约 15.4 天 |

**个人化规则**：实际间隔 = 基准间隔 × 记忆系数 `ease`。答对时 `ease + 0.10`（上限 1.6），答错时 `ease - 0.15`（下限 0.7）并回到最短间隔。因此同样答对，记得牢的词会更快拉开复习距离，常错的词会更频繁回来。“已掌握”包含连续答对进入第 3 盒及以上的词，也包含手动标为熟词的词（统计页会单独显示熟词数）。

**熟词**：标为熟词时，该词直接进入“熟词”状态，30 天内不再常规提醒，且不参与任何组卷；可在“设置 → 记忆曲线”中点“移回学习”，它会立即回到待复习队列。

**记忆曲线**：设 `R(t)` 为复习后经过 `t` 天时的预测保持率。系统用 `R(t) = 0.5^(t / 半衰期)` 计算，并让半衰期满足“到计划复习时刻保持率恰好为 75%”。在“设置 → 记忆曲线”中，你可以：

- 查看当前出题池的**学习中平均保持率、低于 60% 的词数、到期需复习词数、熟词数与未来 7 天复习总量**；
- 按“全部 / 待复习 / 学习中 / 熟词 / 未学习”筛选，或直接搜索单词；
- 选中任意词，查看当前保持率、记忆半衰期、下次复习、答对/作答、累计失误与最近记录；
- 查看从上次复习开始、向未来 14–45 天延伸的衰减曲线，以及 75% 目标线与到期点；
- 直接标记熟词或移回学习。

> 这是一个透明、可解释的指数遗忘模型，适合指导个人复习节奏；它不是经过心理测量学验证的精确记忆预测，也不应被当作医学或认知评估结论。

## 词库与快捷选择

三套通用词库加三套考试词库、四套领域词库，共 **252** 个词条，全部为本项目自编的常见英语词汇、英文释义、中文对照和例句，不来自版权词典抓取。

| 分类 | 词库 | ID | 词数 | 适用等级与数量 |
| --- | --- | --- | --- | --- |
| 通用 | 核心高频 | `core` | 40 | A2 × 19 · B1 × 21 |
| 通用 | 校园进阶 | `campus` | 36 | B1 × 14 · B2 × 22 |
| 通用 | 高阶表达 | `advanced` | 36 | B2 × 9 · C1 × 21 · C2 × 6 |
| 考试 | 四级核心 CET-4 | `cet4` | 20 | B1 × 12 · B2 × 8 |
| 考试 | 六级进阶 CET-6 | `cet6` | 20 | B2 × 8 · C1 × 12 |
| 考试 | 考研英语 | `kaoyan` | 20 | B2 × 5 · C1 × 11 · C2 × 4 |
| 领域 | 商务职场 | `business` | 20 | B1 × 4 · B2 × 10 · C1 × 6 |
| 领域 | 科技互联网 | `tech` | 20 | B2 × 10 · C1 × 10 |
| 领域 | 医疗健康 | `health` | 20 | B1 × 4 · B2 × 7 · C1 × 9 |
| 领域 | 环境与能源 | `environment` | 20 | B2 × 8 · C1 × 12 |

合计：A2 × 19、B1 × 55、B2 × 87、C1 × 81、C2 × 10。CEFR 等级是项目内的编辑估计，不是官方认证数据。

在“设置 → 词库与难度 → 单词来源”中：

- **快速选题库**：点“四级 / 六级 / 考研 / 商务 / 科技 / 医疗 / 环境”会只启用对应词库；“通用”启用三套通用词库；“全部内置”启用全部 10 套；
- 也可以在任何快捷选择之后继续用复选框自由组合多个词库，并选择目标等级或使用“基础 / 均衡 / 挑战 / 全部”难度预设；
- 目标词只来自当前勾选的词库与等级；干扰项则从完整已加载词库的支持池挑选。设置页实时显示“当前出题池”词数。

## 设置后台

右键托盘图标 → **设置…**，或启动时加 `--settings`。设置窗口有四个标签页：

- **词库与难度**：CEFR 多选与快捷预设；按“通用基础 / 考试词汇 / 领域词汇 / 自定义词库”分组的词库列表；快捷选题库；导入 `.json` / `.csv` 或移除自定义词库；实时题池计数。
- **弹窗节奏**：每轮题数 `3–12`、提醒间隔 `1–240 分钟`、提前关闭后的稍后提醒 `1–120 分钟`；弹窗位置（右下角 / 屏幕中央）、始终置顶、提示音、启用定时提醒；“登录 Windows 后自动启动”（写入当前用户启动项，无需管理员权限；移动程序目录后需重新勾选保存）。
- **学习数据**：累计作答、总正确率、已掌握（含熟词）、当前待复习；各目标难度正确率柱状图；打开本地数据目录；重置学习进度（会二次确认，不影响词库与设置）。
- **记忆曲线**：整体记忆健康度、搜索/筛选、逐词记忆曲线、复习记录、熟词标定与移回学习。

所有更改在点击“保存设置”后生效，配置采用“写临时文件再原子替换”的方式保存。

## 自定义词库格式

可直接导入 [JSON 示例](examples/custom-pack.json) 或 [CSV 示例](examples/custom-pack.csv) 查看效果。导入后会复制到 `%APPDATA%\WordPop\packs\`，并在保存设置后生效；所有自定义词库都归入“自定义词库”分组。

### JSON

```json
{
  "schema_version": 1,
  "name": "旅行补充词",
  "description": "一句话说明",
  "words": [
    {
      "word": "commute",
      "pos": "verb",
      "level": "B1",
      "gloss": "travel to and from work or school every day",
      "gloss_level": "A2",
      "meaning_zh": "通勤；上下班往返",
      "example": "She commutes to the office by train.",
      "topic": "travel"
    }
  ]
}
```

### CSV

首行表头固定为：

```text
word,pos,level,gloss,gloss_level,topic,meaning_zh,example
```

前六列必填，`meaning_zh`、`example` 可留空。文件需为 UTF-8（可带 BOM）。

### 校验规则

| 字段 | 规则 |
| --- | --- |
| `word` | 以英文字母开头的英文单词或短语，2–40 个字符；同一词库内不重复 |
| `pos` | `noun` / `verb` / `adjective` / `adverb`，也接受 `n` / `v` / `adj` / `adv` |
| `level` | `A2`–`C2`；不能是 A1，因为 A1 没有更简单的释义等级 |
| `gloss` | 8–180 个字符的英文释义，不能包含中文 |
| `gloss_level` | `A1`–`C2`，且必须严格低于目标词的 `level` |
| `topic` | 2–30 个字符的主题标签，如 `travel`、`feelings`；用于让干扰项避开同一主题 |
| `meaning_zh` / `example` | 可选；中文不超过 80 字符，例句不超过 300 字符 |

提示：题目生成器希望启用后的目标词池至少 **4 个不同的词**。干扰项会优先从完整支持池（含未启用的内置词库）中挑选，所以只选四级或某一个领域时通常仍能保持同词性、主题隔离和低等级；如果整个支持池都过小或候选不够，会逐级放宽“同词性、不同主题”的限制，仍然能出题，但选项质量会下降。跨词库重复的单词在构建出题池时会自动去重。

## 项目结构

```text
wordpop/
  app.py                 # 托盘、调度、答题会话、设置保存与支持词池
  quiz.py                # 出题池、干扰项选择、四选一题目与判分
  packs.py               # 内置/自定义词库读取、校验、分类、导入与安全删除
  storage.py             # SQLite 迁移、熟词、记忆曲线、Leitner + ease 调度、统计
  config.py              # 设置模型、校验与原子保存
  models.py              # 词条/词库模型、CEFR/POS/分类规则
  autostart.py           # Windows 当前用户启动项
  paths.py               # 数据目录与资源定位
  builtin_packs/         # 10 套内置 JSON 词库（252 词）
  ui/
    popup.py             # 答题弹窗、标熟词、反馈、本组小结
    settings_window.py   # 四标签设置后台、记忆曲线、统计图、词库快捷选择
    tray.py              # 纯 ctypes 的 Windows 托盘图标
    theme.py             # 配色、字体、控件与窗口定位
tests/                   # 58 项 unittest：规则、存储/迁移/记忆曲线、词库、CLI、审计、UI 冒烟
examples/                # 可直接导入的 JSON / CSV 示例词库
scripts/
  audit_public.py        # 公开前的脱敏扫描
  build_exe.py           # PyInstaller 单文件 Windows 构建
  capture_screenshots.py # 从真实 Tk 窗口重新生成文档截图
docs/
  DESIGN.md              # 产品与技术设计
  SKILLS.md              # 这次交付沉淀的 skills 总结
  screenshots/           # README 与设计文档截图
skills/wordpop-maintainer/SKILL.md  # 给代码 Agent 的仓库维护 Skill
assets/                  # 图标
```

## 开发与测试

```powershell
# 58 项测试；Windows 上包含真实 Tk 窗口的端到端冒烟（答题、标熟词、记忆曲线、词库预设、保存）
py -3 -m unittest discover -s tests -v

# 语法编译检查
py -3 -m compileall -q wordpop run_wordpop.py scripts

# 公开前脱敏审计（可加 --history 检查 Git 提交身份与历史文件名）
py -3 scripts/audit_public.py --history
```

GitHub Actions 的 [CI 工作流](.github/workflows/ci.yml) 会在 Ubuntu（3.9 使用 22.04）/ Windows 与 Python 3.9 / 3.12 上运行测试；[发布工作流](.github/workflows/release.yml) 在推送 `v*` 标签时运行测试并构建 Windows 发布资产。

### 构建 Windows 可执行文件

```powershell
py -3 -m pip install pyinstaller==6.22.3
py -3 scripts/build_exe.py
# 产物：dist\WordPop.exe 和 dist\WordPop.exe.sha256
```

如果旧版程序还在运行并占用了 `dist\WordPop.exe`，不要强行结束它，可改为 `py -3 scripts/build_exe.py --dist-dir dist-next`，把新版本构建到另一目录。

### 重新生成 README 截图

截图由真实 Tk 窗口生成，数据目录隔离在临时目录中，学习数据页显示的是脱敏后的 `%APPDATA%\WordPop`。

```powershell
py -3 -m pip install pillow
py -3 scripts/capture_screenshots.py
```

## Skills 总结

这次交付沉淀的不只是代码，还包括一套可复用的工作方法：

- [docs/SKILLS.md](docs/SKILLS.md)：**6 项能力总结**——低阶释义四选一出题、间隔复习与记忆曲线、Windows 桌面集成、词库与设置治理、隐私优先发布、可复现验证，以及每项能力的边界。
- [skills/wordpop-maintainer/SKILL.md](skills/wordpop-maintainer/SKILL.md)：可直接交给代码 Agent 的 **WordPop Maintainer Skill**，说明新增词条、调整出题/调度、扩展界面、迁移旧数据、跑测试、脱敏与发布时的固定流程和红线。

v0.2.0 的三个关键经验：

1. 题库分类与干扰项供应可以解耦：目标词按用户选择题库，选项质量由完整支持池兜底；
2. 把“熟词”做成独立状态而不是高盒子：不参与组卷和正确率，但仍保留可管理的记忆曲线；
3. 记忆模型若改动了复习间隔，旧数据库必须原地迁移，曲线、到期时间和统计口径必须用同一组公式。

## 隐私与脱敏

- 运行时完全离线：不登录、不联网、无遥测、无第三方依赖。
- 学习进度、设置、复习事件和自定义词库只保存在本机 `%APPDATA%\WordPop\`；设置 `WORDPOP_HOME` 可切换到隔离目录。数据文件已写入 [.gitignore](.gitignore)。
- 文档与截图使用合成词条和 `%APPDATA%\WordPop` 占位路径，不包含本机用户名、个人邮箱或访问令牌。
- Git 提交使用仓库级中性身份，不继承本机全局 Git 姓名、邮箱。
- [scripts/audit_public.py](scripts/audit_public.py) 扫描所有拟公开文件中的令牌形态、私钥块、个人邮箱、用户目录路径、私有 IP 和禁止公开的文件名；只报告位置与规则，不打印匹配内容。`--history` 额外检查提交身份与历史文件名。

详细说明见 [设计文档的隐私章节](docs/DESIGN.md#隐私与脱敏)。

## 已知限制

- 当前内置 252 词，覆盖四六级、考研与四个常见领域，但不是完整词表；CEFR 与释义等级是编辑估计。
- 干扰项筛选是规则算法（同词性 + 主题 + 等级），不使用语义向量模型；极小自定义词库的选项质量可能下降。
- 记忆曲线是指数遗忘模型，参数（75% 目标保持率、基准间隔、ease 步长）是透明的经验设定，不是个性化心理测量。
- 目前只有 Windows 桌面弹窗与系统托盘；其他平台可用源码以 Tk 窗口模式运行，但没有托盘和开机自启。
- 没有云同步、语音朗读、图片释义或移动端。
- 发布用 EXE 未做代码签名。

## 参与贡献

欢迎补充词条、修正英文释义或改进界面。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并运行测试与脱敏审计。变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## License

[MIT](LICENSE) © 2026 WordPop contributors
*** End Patch

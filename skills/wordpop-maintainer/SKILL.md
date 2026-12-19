---
name: wordpop-maintainer
description: Maintain and extend WordPop, a zero-dependency Python/Tkinter Windows vocabulary popup trainer with simpler-English multiple-choice glosses, exam/domain word packs, one-click known-word marking, spaced repetition with memory curves, custom word packs, settings, and a sanitized GitHub release process. Use when editing word packs, distractor generation, SRS/memory curves, known-word state, popup or settings UI, SQLite migrations, tests, packaging, screenshots, privacy audits, or releases in this repository.
---

# WordPop Maintainer

## 何时使用

在 WordPop 仓库中做以下任一工作时使用本 Skill：

- 新增、改写或审核内置/示例词条；
- 调整词库分类、快捷选题预设、目标词池/支持词池、干扰项、判分或反馈；
- 调整复习盒、个人记忆系数、记忆曲线、熟词、组卷、统计或设置；
- 修改 Tk 弹窗、四标签设置窗口、记忆曲线页、托盘或启动行为；
- 修改 SQLite 结构或从旧版本迁移用户进度；
- 跑测试、重新生成截图、构建 Windows EXE、审计或发布。

## 不可破坏的不变量

1. **等级**：每个词条必须有 `A2–C2` 的 `level` 和严格更低的 `gloss_level`；A1 不能作为目标等级。
2. **选项**：每题恰好四个不同的英文释义，正确项是目标词的 `gloss` 原文。
3. **内置题质量**：完整支持池（252 词）与任意单等级池中，干扰项必须与目标词同词性、主题不同、三个干扰项彼此主题不同，且 `gloss_level < entry.level`；只启用一套词库时，`WordPopApp` 用完整 `support_pool` 生成干扰项，题干词仍只来自 `pool`。
4. **数据**：10 套内置词库共 252 词；同一词库内单词不重复；整个内置池的 `word` 和 `gloss` 不重复；所有内置词条含中文、例句、主题、合法 `category`（`general / exam / domain`，自定义为 `custom`）。
5. **零第三方运行依赖**：`wordpop/` 运行时代码只用 Python 标准库。Pillow、PyInstaller 只能出现在开发脚本/工作流依赖里。
6. **本地优先**：运行时不发起网络请求；用户数据只在 `%APPDATA%\WordPop` 或 `WORDPOP_HOME`，绝不提交 `settings.json`、`progress.db`、自定义词库副本或截图里的真实路径。
7. **语义一致**：实际间隔 = 基准间隔 × `ease`（0.7–1.6），答对 +0.10、答错 -0.15；记忆曲线 `R=0.5^(t/半衰期)` 的半衰期由计划间隔导出，到期点保持率必须为 0.75；`MASTERED_BOX = 3` 对应 7 天及以上基准间隔；熟词单独使用 30 天长期曲线，不计入学习保持率/常规组卷。
8. **公开安全**：任何提交、文档、截图、发布说明不得包含真实姓名/邮箱、本机用户目录、访问令牌、带凭据的 URL。
9. **旧库兼容**：打开旧 `progress.db` 必须保留所有已有行；新增列用 `PRAGMA table_info` 检查后 `ALTER TABLE ... ADD COLUMN`，不要清库或要求用户手动重建。

## 工作流 A：新增或修改词条

1. 编辑 `wordpop/builtin_packs/*.json` 或 `examples/` 下的示例；新增内置词库 ID 时必须同步 `models.BUILTIN_PACK_IDS`、`builtin_packs` 文件、`README` 词库表、词库数量/分类断言与 `PACK_PRESETS`（如需要快捷入口）；
2. 目标等级与释义等级都要是真实的编辑判断：释义优先用更短、更常见的词，不要把同等级词换成罕见面孔；
3. `topic` 要能区分容易混淆的近义概念；同一词性下至少保留 4 个可用主题；
4. 若新增内置词，同步更新这些数字与断言：
   - `tests/test_packs.py`：词库数量/长度/名称/分类、总词数、等级计数、唯一性；
   - `tests/test_quiz.py`：`test_level_filter_counts`、总数与单套词库 + 支持池质量测试；
   - `tests/test_storage.py`：`pool_size` / `due_now` / 等级词数 / 大上限组卷数 / 空库快照的 unseen 数；
   - `tests/test_cli.py`：`pool_size`；
   - `README.md` 与 `docs/DESIGN.md` 中的数量、等级表、示例统计截图。
5. 运行：

```powershell
py -3 -m unittest tests.test_packs tests.test_quiz -v
py -3 scripts/audit_public.py
```

如果只是想扩充个人词表，优先教用户用自定义 JSON/CSV 导入，不要为了个人词表改内置题池与测试计数。

## 工作流 B：出题、熟词、判分、SRS 或记忆曲线变更

1. 先改纯逻辑模块 `quiz.py` / `storage.py`，不要在 UI 里堆算法；
2. 保持随机性可注入：`random.Random(seed)`；
3. 保持时间可注入：`now` 参数；
4. 更新/新增不变量测试：
   - 题库质量断言不能删弱；目标词池 / 支持池分别测试；小池降级要单独测试；
   - 盒升级、封顶、ease 上下限与步长、答错重置、组卷排序与 `force` 填充；
   - 熟词：不计入组卷、`known` 事件、`mastered`/`due_now` 口径、移回学习立即到期、全熟词手动加练提示；
   - 记忆曲线：到期点 `retention_at(progress, due_at) ≈ 0.75`、半衰期处为 0.5、曲线 API、`memory_snapshot` 与 7 天预测；
   - 旧版表结构迁移、复习事件表、`reset_progress` 同时清事件；
   - 提前关闭、完成一组、最后一题后关闭的调度差异（必要时在 UI 冒烟中验证）。
5. 运行完整 `py -3 -m unittest discover -s tests -v`。

## 工作流 C：修改界面

1. 配色/字体/窗口定位先改 `wordpop/ui/theme.py`，不要在多个文件散落新颜色；
2. 弹窗布局注意：
   - 选项 `wraplength` 与窗体宽度匹配；
   - 底部的熟词按钮和四个选项都计入高度；正常作答后把熟词按钮置灰禁用；
   - 作答/标熟词后调用 `_relayout()` 让反馈面板和按钮不被裁切；
   - 关闭/销毁路径区分用户关闭（触发 `on_close`）与程序销毁（不触发）；
   - 记忆曲线画布不要放会与到期标记重叠的冗余文字，曲线从上次复习开始；
3. 设置窗口纵向空间有限（960×684）：用 `winfo_reqheight()` 与实际高度核验；每个标签页 `winfo_reqheight()` 必须低于笔记本可用高度，底部保存/取消按钮必须完整可见；新增卡片时优先压缩画布/列表高度；
4. 运行 `py -3 -m unittest tests.test_ui_smoke -v`（需 Windows），并重新生成截图：

```powershell
py -3 scripts/capture_screenshots.py
```

截图脚本会使用临时 APPDATA 隔离数据，不要把它改成读取真实用户数据目录。

## 工作流 D：构建与发布

1. 版本号在 `wordpop/__init__.py`、`tests/test_cli.py`、`CHANGELOG.md`、README、设计文档与标签间保持一致；
2. 完整检查：

```powershell
py -3 -m compileall -q wordpop run_wordpop.py scripts
py -3 -m unittest discover -s tests -v
py -3 scripts/audit_public.py --history
git status --short
git log --format="%h %an <%ae> %s"
```

3. 仓库级身份必须是中性的，例如：

```powershell
git config user.name "WordPop Maintainer"
git config user.email "wordpop-maintainer@users.noreply.github.com"
```

不要写回全局 Git 配置。

4. 构建 EXE：

```powershell
py -3 -m pip install pyinstaller==6.22.3
py -3 scripts/build_exe.py
```

产物在 `dist/`，被 `.gitignore` 忽略；作为 GitHub Release 资产上传，**不要提交到 Git 历史**。用 `dist/WordPop.exe.sha256` 提供校验值，并在发布说明里注明未签名可能触发 SmartScreen。

5. 推送前确认远程与分支：`main` 是默认分支，标签 `vX.Y.Z` 触发 `.github/workflows/release.yml`；
6. 凭据只能从本机凭据库临时读入进程内存或使用 `gh auth`，不要写入远程 URL、文件或日志；如果凭据缺失，停止发布并向用户要登录授权；
7. 发布后从外部核对：仓库为 public、默认分支内容与本地 HEAD 一致、CI 通过、Release 有 EXE 与校验文件、README 链接可用。
8. 若到 `github.com` 的 git 推送网络不可用但 API 可用：可通过 Git Data API 创建注释标签对象与 ref（身份保持中性），并核对本地 tag 对象 SHA 与远端一致；不要为了绕过网络把令牌写进远程 URL。

## 常用命令

```powershell
py -3 run_wordpop.py                 # 启动应用
py -3 run_wordpop.py --settings      # 打开设置
py -3 run_wordpop.py --quiz          # 立即来一组
py -3 -m wordpop --stats             # 终端统计 JSON
py -3 -m unittest discover -s tests -v
py -3 scripts/audit_public.py --history
py -3 scripts/capture_screenshots.py
py -3 scripts/build_exe.py
```

## 完成定义

- [ ] 所有测试通过（Windows 上包含 UI 冒烟）；
- [ ] `audit_public.py --history` 零发现；
- [ ] 没有未预期的未跟踪文件/构建产物进入暂存区；
- [ ] 若改了界面，已查看新截图且无裁切、重叠、占位路径泄露；
- [ ] 若改了词库，README、DESIGN 与测试计数一致；
- [ ] 若改了调度或数据库，旧库迁移、到期点 75%、ease 边界与事件记录测试通过；
- [ ] 若改了设置窗口，四标签页 `winfo_reqheight()` 均不溢出、截图已更新且无个人路径；
- [ ] 若做发布，公共仓库、CI、Release 资产均已从外部验证，并且没有把令牌或个人身份带入公开内容。

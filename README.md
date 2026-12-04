# Cenver · AI 应用工程

个人官网：<https://cenver-ai.github.io/> · 学习记录：<https://cenver-ai.github.io/notes/>

从 Go / Java 后端出发，记录 AI 应用工程化的学习、实验和实践。原稿保存在 [学习仓库](https://github.com/Cenver-AI/Cenver-AI) 的 `content/entries/*/index.md`，本仓库维护官网和内容生成器。

## 更新学习记录

1. 在学习仓库写 Markdown，沿用现有问题模板的 YAML 元数据。
2. 核对正文和摘要后，将 `status: draft` 改为 `status: published`。
3. 提交并推送学习仓库的 `main` 分支。
4. 官网仓库的 [Sync learning records and deploy](https://github.com/Cenver-AI/Cenver-AI.github.io/actions/workflows/publish-learning.yml) 约每 15 分钟拉取学习仓库的 `main`，自动校验并生成网页。
5. 校验成功后，GitHub Pages 部署生成结果。

不需要手动复制正文或编辑官网文章列表，也不需要任何个人 token、SSH deploy key 或跨仓库写权限。首页展示最新 5 条，`/notes/` 按日期排列全部记录，`/notes/modules/<module>/` 按模块阅读，`/notes/<原稿目录名>/` 是稳定文章网址。

- 草稿、模板、私人目录及仓库管理文档不生成文章。
- 删除原稿或改回 `draft` 后，下次同步移除对应网页和图片。
- 日期、元数据或本地链接校验失败时，同步失败，保留上次成功发布的内容。
- 同目录引用的图片随文章复制，其他仓库文件链接回 GitHub；发布文章不能链接到草稿。
- Markdown 支持标题、列表、表格、引用、代码块和图片；原始 HTML 作为文字显示，不执行。

## 本地开发与预览

页面使用静态 HTML/CSS/JavaScript，无运行时依赖。

- `index.html`：个人主页；`learning:start/end` 标记之间的内容由生成器更新。
- `styles.css`、`theme.js`、`assets/`：双主题、响应式排版、头像和图标。
- `scripts/build_site.py`：校验并生成已发布文章；`notes/` 为生成目录，请勿手改。

构建需要 Python 3.13 和两个构建用包（具体版本见 `requirements-build.txt`）。两个仓库并排克隆后，在本仓库运行：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python -m unittest discover -s scripts -p 'test_*.py'
.venv/bin/python scripts/build_site.py --source ../Cenver-AI
python3 -m http.server 4173 --bind 127.0.0.1
```

访问 <http://127.0.0.1:4173/>。文章使用站点根路径，请通过本地服务预览。

修改官网布局或生成器后，推送本仓库 `main` 即触发重建发布。学习记录更新则由定时检查自动接入；需要立即同步时，在本仓库 Actions 页面手动运行 `Sync learning records and deploy`。

## 发布权限与排查

GitHub Pages 的 Source 使用 **GitHub Actions**。工作流只读两个仓库，生成网页后仅上传 `index.html`、样式、主题脚本、网站图片和 `notes/`，通过 GitHub 官方 Pages 动作部署；不把原稿、构建脚本或测试文件打包到站点。生成结果不回写任何仓库。

构建任务仅有 `contents: read`。部署任务使用 GitHub 自动签发、任务结束后失效的本仓库 `pages: write` 与 `id-token: write` 权限。没有新增或保存跨仓库密钥。

同步失败先查看本仓库的 Actions 日志，修复对应元数据或链接后重新运行。失败时不进入部署任务，线上保持上一次成功版本。

定时检查采用每小时第 7、22、37、52 分钟，GitHub 排队可能推迟执行。公开仓库若 60 天无活动，GitHub 可能停用定时任务，届时需在 Actions 页面重新启用。[GitHub 定时任务说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

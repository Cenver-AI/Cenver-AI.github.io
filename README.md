# Cenver · AI 应用工程

个人官网：<https://cenver-ai.github.io/>

从 Go / Java 后端出发，记录 AI 应用工程化的学习、实验和实践。学习资料与问题清单在 [Cenver-AI/Cenver-AI](https://github.com/Cenver-AI/Cenver-AI)。

## 修改与预览

官网后续在本仓库维护。纯静态 HTML/CSS/JavaScript，无依赖、无构建步骤。

- `index.html`：介绍、内容索引和联系入口。
- `styles.css`：响应式排版及浅色、深色配色；头像为 56px。
- `theme.js`：首次跟随系统主题，手动选择后记住偏好；存储不可用时仍可切换。
- `assets/`：头像及网站图标。

在本仓库根目录运行：

```sh
python3 -m http.server 4173 --bind 127.0.0.1
```

打开 <http://127.0.0.1:4173/> 预览，也可以直接用浏览器打开 `index.html`。

## 发布

GitHub Pages 使用 `main` 分支根目录，提交并推送到 `main` 后自动发布。`.nojekyll` 让 GitHub 直接发布静态文件，无需 Jekyll 构建。

```sh
git add index.html styles.css theme.js assets README.md
git commit -m "Update personal website"
git push origin main
```

发布进度可在仓库的 Actions 和 Settings → Pages 查看。首页的内容索引目前链接到学习仓库，尚未自动生成文章页。

# 🎓 ClassMateAI - 留学生智能听课助手

帮助国际留学生更好地理解英文课堂内容的 AI 辅助工具。

## 功能

- **PPT 中英对照**：上传 PPTX 文件，左侧显示英文原版，右侧显示 AI 翻译版本
- **AI 知识助手**：结合 PPT 内容的智能问答，用通俗语言讲解知识点
- **课堂录音**：本地 Whisper 分段转写 + 保存录音
- **AI 勘误**：结合 PPT 上下文，智能校正语音识别错误
- **灵活存储**：可单独保存文本或同时保存录音文件

## 快速开始

```bash
npm install
npm run dev
```

打开 http://localhost:3000，点击右上角 ⚙️ 配置 AI API Key。

### 可选：本地管理后台与埋点

仓库内 **`admin-panel/`** 为本地 Next 后台（默认端口 `3001`），用于汇总匿名使用数据（不含课件与 Key）。主应用埋点步骤：

1. 另开终端：`cd admin-panel && cp .env.example .env.local`，设置 `ADMIN_PASSWORD` / `ADMIN_SECRET`，并取消注释 `ALLOW_ORIGIN=http://localhost:3000`。
2. 启动后台：`npm install && npm run dev`。
3. 在仓库根目录：`cp .env.example .env`，按需保留 `VITE_ADMIN_ORIGIN=http://localhost:3001`。
4. 再运行主应用 `npm run dev`，在 `/admin` 查看事件。

未配置 `VITE_ADMIN_ORIGIN` 时主应用**不会**发送任何埋点请求。

若主应用已部署到 **Vercel**（例如线上地址 `https://class-mate-ai-dusky.vercel.app/`），默认构建产物里**没有**本地 Admin 地址，访问你链接的朋友**不会**向你的后台发埋点。若要在生产环境也统计：

1. 将 **`admin-panel/`** 单独作为一个 Vercel 项目部署，得到后台域名（如 `https://xxx.vercel.app`）。
2. 在 **主应用** 的 Vercel 项目 → Environment Variables 中设置 **`VITE_ADMIN_ORIGIN`** = 该后台根地址（无末尾 `/`），并重新部署主应用（Vite 在**构建时**注入该变量）。
3. 在 **Admin** 项目的 `ALLOW_ORIGIN` 中填写主站精确 Origin：`https://class-mate-ai-dusky.vercel.app`（多个用英文逗号分隔）。

说明：当前 Admin 使用服务器本地 **`data/store.json`**，适合本机或自有服务器；若 Admin 也部署在 Vercel Serverless，无持久磁盘，需再改为 **Supabase** 等数据库（见 `docs/ADMIN_ZERO_COST_LATEST_PROMPT.md`）。

## API 配置

支持以下 AI 服务商（均有免费或试用额度）：

| 服务商 | 获取 Key | 说明 |
|--------|----------|------|
| **Google Gemini（默认）** | [Google AI Studio](https://aistudio.google.com/apikey) | 在美使用方便，免费额度以官网为准 |
|硅基流动 SiliconFlow | [cloud.siliconflow.cn](https://cloud.siliconflow.cn) | 国内备选 |
| DeepSeek | [platform.deepseek.com](https://platform.deepseek.com) | 注册赠送 |
| OpenAI | [platform.openai.com](https://platform.openai.com) | 需绑卡等 |
| 自定义 | 兼容 OpenAI Chat Completions 的端点 | - |

## 技术栈

- **前端框架**：Vanilla JS + Vite（零依赖，极简高效）
- **PPT 解析**：JSZip（CDN 加载，解析 PPTX 中的 XML）
- **语音识别**：Whisper（浏览器本地运行，首次从 Hugging Face 下载模型并缓存，音频不上传）
- **录音**：MediaRecorder API（浏览器原生）
- **AI 服务**：用户自带 API Key，数据不经过第三方

## 浏览器兼容性

推荐使用 Chrome / Edge / Firefox（需支持 WebAssembly）。首次录音会下载 Whisper 模型，之后缓存在本机。

## 隐私说明

- 所有数据处理在浏览器本地完成
- 课堂录音与 Whisper 转写都在本机进行；首次使用会从 Hugging Face 下载模型权重并缓存，音频本身不会上传
- API Key 仅存储在本地 localStorage
- PPT 文件不会上传到任何服务器
- AI 对话直接发送到你配置的 API 端点

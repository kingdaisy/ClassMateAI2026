# ClassMateAI 后台系统 · 最新版 Prompt（可复制）

> 目标：**可落地 MVP**；**默认零云费用**（本地 Next + JSON/SQLite）；需要云端时再迁 **Supabase Free**。

---

我正在开发 Web 产品 **ClassMateAI**（留学生课堂学习助手）。请实现一个**轻量级 Admin**，满足早期测试与产品数据查看。

## 技术栈（按优先级）

1. **零费用 MVP（本地）**：Next.js App Router + 本地 **`data/store.json`** 或 SQLite + Route Handler `POST /api/track`；管理员密码登录（HttpOnly Cookie），**不**把任何密钥暴露给浏览器。
2. **云端零月费（可选）**：Supabase **Free** + Next 部署在 **Vercel Hobby**；RLS 与 service role 仅服务端使用。

## 路由与安全

- 后台路径：`/admin`、`/admin/login`
- 仅一种管理员：`ADMIN_PASSWORD` + `ADMIN_SECRET` 生成会话；middleware 保护 `/admin`（登录页除外）。

## 数据前提

- 主应用可无登录：使用 **`anonymous_id`**（UUID 存 localStorage）；`email` 可后续再接 Supabase Auth。
- **禁止**存：用户 API Key、课件全文、聊天原文（除非单独合规）；错误信息 **截断**（如 500 字）。
- **PPT**：用事件 `ppt.parse`（含 `page_count`、`file_type`）与 `ppt.view`（访问）表达；不必上传文件。
- **AI**：`ai.call` 的 `data.feature` 枚举：`translate | chat | summary | correct`；`tokens` 可 null。

## 功能清单

1. Dashboard：总事件、独立设备数、24h 事件、PPT 解析次数、按 feature 的 AI 次数、错误数、反馈数。
2. 表格：最近事件、分 kind 列表（ppt / ai / error / feedback）。
3. `POST /api/track` + CORS（`ALLOW_ORIGIN`）供 Vite 主应用异步上报。

## 交付

- SQL（若用 Supabase 才需要；本地 JSON 则给 **store 形状与事件枚举**）。
- API 契约与主应用 `track()` 示例。
- `/admin` 页面（Tailwind，表格 + 卡片，朴素即可）。
- **不过度设计**（无复杂 RBAC）。

---

## 当前仓库已实现（本地 JSON 版）

见 **`admin-panel/`**：克隆后 `cd admin-panel && npm i && cp .env.example .env.local && npm run dev`，打开 http://localhost:3001/admin 。

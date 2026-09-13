# ClassMateAI Admin Panel（零云费用 MVP）

本地 **Next.js** 后台 + **`data/store.json`** 存所有事件。无需 Supabase / 无需付费托管即可在笔记本上跑通。

## 快速开始

```bash
cd admin-panel
cp .env.example .env.local
# 编辑 .env.local：务必修改 ADMIN_SECRET；密码见下「访问控制」
npm install
npm run dev
```

浏览器打开 **http://localhost:3001/admin** ，用你配置的密码登录。

## 访问控制（只有你能看 / 少数授权人）

- **只有你自己**：把 **`ADMIN_PASSWORD`** 设成足够长的随机串（密码管理器生成），**不要**把 `.env.local` 提交到 Git；生产环境务必开启 **HTTPS**（Vercel 默认有）。
- **你 + 少数协作者**：使用 **`ADMIN_PASSWORDS`**（逗号或换行分隔多个独立密码）。收回某人时从列表删掉对应密码并重新部署即可；每人仍只看到同一套数据，无法区分「是谁点的登录」（若要按人审计，需以后接 **Google 登录 + 邮箱白名单**）。
- **不要**把 Admin 的公网地址写进主站 README 或公开仓库的显眼位置；链接只私发。
- `/api/track` 为匿名上报接口，**不包含**后台登录能力；真正敏感的是 **能读 aggregate 的 `/admin` 页面**，靠上述密码 + Cookie 保护。

主应用（本仓库 Vite 默认 **http://localhost:3000**）若要跨域上报，在 admin 的 `.env.local` 增加：

```env
ALLOW_ORIGIN=http://localhost:3000
```

## 埋点 API

`POST http://localhost:3001/api/track`

```json
{
  "kind": "ai.call",
  "anonymous_id": "本地生成的 UUID",
  "data": {
    "feature": "translate",
    "tokens": null,
    "duration_ms": 1200
  }
}
```

允许的 `kind`：`session.start` · `ppt.parse` · `ppt.view` · `ai.call` · `api.error` · `feedback.submit`

主应用内可封装（示例）：

```js
const ADMIN_ORIGIN = 'http://localhost:3001'
const AID = localStorage.getItem('cm_anon_id') || crypto.randomUUID()
localStorage.setItem('cm_anon_id', AID)

export function track(kind, data = {}) {
  const body = JSON.stringify({ kind, anonymous_id: AID, data })
  if (navigator.sendBeacon) {
    navigator.sendBeacon(`${ADMIN_ORIGIN}/api/track`, new Blob([body], { type: 'application/json' }))
  } else {
    fetch(`${ADMIN_ORIGIN}/api/track`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    }).catch(() => {})
  }
}
```

生产环境请把 `ADMIN_ORIGIN` 换成你的 Admin 公网地址，并配置 `ALLOW_ORIGIN` 为你的主站 Origin。

## 数据文件

`admin-panel/data/store.json`（首次上报后自动生成）。**不要**把含真实数据的 `data/` 提交到公开仓库。

## 与「云端零费用」说明

- **金钱**：本方案不强制任何云服务 = **\$0**。
- **局限**：数据在单机文件；若部署到 Vercel Serverless，**无持久磁盘**，需改用 Supabase 等。升级指引见仓库根目录 `docs/ADMIN_ZERO_COST_LATEST_PROMPT.md`。

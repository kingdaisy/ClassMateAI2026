import { computeDashboardStats, getAllEvents, type StoredEvent } from '@/lib/store'
import { LogoutButton } from './logout-button'

function Card({
  title,
  value,
  hint,
}: {
  title: string
  value: string | number
  hint?: string
}) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">{title}</p>
      <p className="mt-1 text-2xl font-semibold text-white">{value}</p>
      {hint ? <p className="mt-1 text-xs text-zinc-500">{hint}</p> : null}
    </div>
  )
}

function JsonCell({ v }: { v: unknown }) {
  const s = v === undefined || v === null ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v)
  const short = s.length > 120 ? s.slice(0, 120) + '…' : s
  return <span className="font-mono text-xs text-zinc-400">{short}</span>
}

function EventTable({ title, rows }: { title: string; rows: StoredEvent[] }) {
  if (rows.length === 0) {
    return (
      <section className="mt-10">
        <h2 className="text-lg font-medium text-white">{title}</h2>
        <p className="mt-2 text-sm text-zinc-500">暂无数据（等待主应用上报）</p>
      </section>
    )
  }
  return (
    <section className="mt-10">
      <h2 className="text-lg font-medium text-white">{title}</h2>
      <div className="mt-3 overflow-x-auto rounded-lg border border-zinc-800">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="bg-zinc-900 text-xs uppercase text-zinc-500">
            <tr>
              <th className="px-3 py-2">时间</th>
              <th className="px-3 py-2">设备 ID</th>
              <th className="px-3 py-2">数据</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {rows.map((e) => (
              <tr key={e.id} className="bg-zinc-950/50">
                <td className="whitespace-nowrap px-3 py-2 text-zinc-300">{e.ts}</td>
                <td className="whitespace-nowrap px-3 py-2 text-zinc-400">
                  {e.anonymous_id || '—'}
                </td>
                <td className="px-3 py-2">
                  <JsonCell v={e.data} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default async function AdminDashboardPage() {
  const [stats, all] = await Promise.all([computeDashboardStats(), getAllEvents()])

  const byKind = (k: StoredEvent['kind']) => all.filter((e) => e.kind === k).slice(0, 100)
  const recent = all.slice(0, 80)

  const aiLines = Object.entries(stats.aiByFeature)
    .sort((a, b) => b[1] - a[1])
    .map(([k, v]) => `${k}: ${v}`)
    .join(' · ')

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="mt-1 text-sm text-zinc-500">
            本地 JSON 存储 · 零云费用 · 端口默认 <code className="text-violet-400">3001</code>
          </p>
        </div>
        <LogoutButton />
      </header>

      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card title="上报事件总数" value={stats.totalEvents} />
        <Card title="独立设备 (anonymous_id)" value={stats.uniqueDevices} />
        <Card title="近 24h 事件" value={stats.last24hEvents} />
        <Card title="PPT 解析次数" value={stats.pptParseCount} hint="kind = ppt.parse" />
      </div>

      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card title="AI 调用 (按 feature)" value={Object.keys(stats.aiByFeature).length || 0} hint={aiLines || '无'} />
        <Card title="API 错误条数" value={stats.errorCount} />
        <Card title="用户反馈条数" value={stats.feedbackCount} />
        <Card title="—" value="—" hint="后续可接 Supabase" />
      </div>

      <EventTable title="最近事件（全部 kind，最多 80 条）" rows={recent} />
      <EventTable title="PPT · ppt.parse" rows={byKind('ppt.parse')} />
      <EventTable title="PPT 访问 · ppt.view" rows={byKind('ppt.view')} />
      <EventTable title="AI · ai.call" rows={byKind('ai.call')} />
      <EventTable title="错误 · api.error" rows={byKind('api.error')} />
      <EventTable title="反馈 · feedback.submit" rows={byKind('feedback.submit')} />
    </div>
  )
}

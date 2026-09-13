import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'ClassMateAI Admin',
  description: '本地 MVP 数据后台',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen">{children}</body>
    </html>
  )
}

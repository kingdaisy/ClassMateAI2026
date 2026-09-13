import type { NextConfig } from 'next'
import path from 'path'

const nextConfig: NextConfig = {
  // 避免与仓库根目录另一份 lockfile 混淆 tracing 根目录
  outputFileTracingRoot: path.join(__dirname),
}

export default nextConfig

// 构建对账凭据：把源 commit sha 烙进 dist/build-stamp.json（仿 VENDOR.md 版本凭据思路）
// CVM git pull 后可拿 stamp 与源仓库对账——dist 是从哪个 commit 长出来的，一目了然
import { execSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'

const sha = execSync('git rev-parse HEAD', { encoding: 'utf-8' }).trim()
const stamp = { source_commit: sha, built_at: new Date().toISOString() }
const out = new URL('../dist/build-stamp.json', import.meta.url)
writeFileSync(out, JSON.stringify(stamp, null, 2) + '\n')
console.log(`📦 build-stamp.json：${sha.slice(0, 8)} @ ${stamp.built_at}`)

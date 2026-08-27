#!/usr/bin/env bash
# 本地开发一键双开：后端 FastAPI(127.0.0.1:9100) + 前端 vite dev(127.0.0.1:5173)
# vite 已配好 /api、/preview 代理到 9100，浏览器只开 http://127.0.0.1:5173 即可
# 用法：仓库根目录 ./dev.sh ——Ctrl+C 两个进程一起收尸
set -euo pipefail
cd "$(dirname "$0")"

# 后端丢后台跑（dev.sh 内部 exec python，$! 拿到的就是 python 本体）
service/dev.sh &
BACK_PID=$!

# 后端秒挂（缺 .env.local / 端口被占）就别白起前端了
sleep 1
if ! kill -0 "$BACK_PID" 2>/dev/null; then
  echo "❌ 后端没起来，看上面的报错" >&2
  exit 1
fi

# 前端退出或被 Ctrl+C，顺手把后端带走，不留孤儿进程
trap 'kill "$BACK_PID" 2>/dev/null || true' EXIT INT TERM

echo "🚀 后端 127.0.0.1:9100 / 前端 127.0.0.1:5173，Ctrl+C 全停"
npm --prefix workbench run dev

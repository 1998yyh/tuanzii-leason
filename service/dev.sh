#!/usr/bin/env bash
# 本地调试一键起服务：从 .env.local 读环境变量（真值文件 gitignore，不落仓库）。
# 用法：cd service && ./dev.sh
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env.local ]; then
  echo "❌ 缺 service/.env.local——先 cp .env.local.example .env.local 再填值" >&2
  exit 1
fi

# set -a：source 进来的 KEY=VALUE 全部自动 export 进环境
set -a; source .env.local; set +a

# 必填预检：与其让服务构造期炸 traceback，不如提前说人话
if [ -z "${JWT_SECRET:-}" ]; then
  echo "❌ .env.local 里 JWT_SECRET 为空（随便编一个，如 dev-local-secret）" >&2
  exit 1
fi

# 关 stdout 块缓冲：nohup/重定向场景 print 的 ❌ 报错实时落盘，不攒缓冲区
export PYTHONUNBUFFERED=1

exec .venv/bin/python -m app

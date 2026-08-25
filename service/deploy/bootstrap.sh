#!/usr/bin/env bash
# 团子课堂 · 一次性装机脚本（在 CVM 上以 root 跑一次；从已退休的 deploy.sh 劈出装机职责）
# 职责：装 Nginx → 注释默认 80 server → 装门户/反代站点 → 放行 firewalld·SELinux
#      → 服务 venv 建依赖装 → systemd unit 安装启用 → 输出人工待办
# 用法：bash bootstrap.sh [SERVICE_DIR]
#   SERVICE_DIR 默认 /opt/tuanzii-leason/service（repo 在 CVM 的 clone 位置）

set -euo pipefail

SERVICE_DIR="${1:-/opt/tuanzii-leason/service}"
PORTAL_PORT=9000        # 门户静态站（Nginx 直出 web 根）
GEN_PUBLIC_PORT=9200    # 生成服务公网端口（Nginx 反代 → 127.0.0.1:9100）
WEB_ROOT=/var/www/tuanzii
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"   # repo 内 service/deploy/

echo "=== 团子课堂 · 一次性装机（SERVICE_DIR=$SERVICE_DIR）==="

# ---- 0. 前提 ----
if ! command -v dnf >/dev/null 2>&1; then
  echo "✖ 当前系统没有 dnf，本脚本面向 OpenCloudOS 9 / RHEL 系" >&2
  exit 1
fi
if [ ! -f "$SERVICE_DIR/app/main.py" ]; then
  echo "✖ $SERVICE_DIR 不是服务目录（先 git clone 仓库再跑本脚本）" >&2
  exit 1
fi

# ---- 1. 装 Nginx ----
if ! command -v nginx >/dev/null 2>&1; then
  dnf install -y nginx
  echo "✅ 已安装 Nginx"
else
  echo "↷ Nginx 已存在"
fi

# ---- 2. 注释默认 80 server（整段注释，保留 tuanzii-default-server-disabled 标记）----
# 只注释 listen 不行：无 listen 的 server 会回落 80 仍冲突，必须整段注释。
if grep -qE 'root\s+/usr/share/nginx/html' /etc/nginx/nginx.conf \
   && ! grep -q 'tuanzii-default-server-disabled' /etc/nginx/nginx.conf; then
  cp -a /etc/nginx/nginx.conf "/etc/nginx/nginx.conf.bak.$(date +%Y%m%d%H%M%S)"
  python3 - <<'PYEOF'
from pathlib import Path
import re

p = Path("/etc/nginx/nginx.conf")
text = p.read_text(encoding="utf-8")
# nginx.conf 只有一个内嵌 server 块；按大括号配对整段注释
match = re.search(r"server\s*\{", text)
if match:
    depth, i = 0, match.start()
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    block = text[match.start():i + 1]
    if "/usr/share/nginx/html" in block:
        commented = ["\n# tuanzii-default-server-disabled\n"]
        commented += ["# " + ln for ln in block.splitlines()]
        text = text[:match.start()] + "\n".join(commented) + text[i + 1:]
        p.write_text(text, encoding="utf-8")
        print("✅ 已注释默认 80 server（带 tuanzii-default-server-disabled 标记）")
PYEOF
else
  echo "↷ 默认 80 server 已处理过"
fi

# ---- 3. 门户静态站 + 生成服务反代站点 ----
mkdir -p "$WEB_ROOT" /etc/nginx/conf.d
sed -e "s|__LISTEN_PORT__|$PORTAL_PORT|g" -e "s|__WEB_ROOT__|$WEB_ROOT|g" \
    "$SCRIPT_DIR/../deploy/nginx-tuanzii.conf" \
    > /etc/nginx/conf.d/tuanzii.conf
sed -e "s|__GEN_PUBLIC_PORT__|$GEN_PUBLIC_PORT|g" \
    "$SCRIPT_DIR/nginx-tuanzii-gen.conf" \
    > /etc/nginx/conf.d/tuanzii-gen.conf
echo "✅ 站点配置已装：门户 :$PORTAL_PORT 直出 $WEB_ROOT，服务 :$GEN_PUBLIC_PORT 反代 127.0.0.1:9100"

# ---- 4. firewalld / SELinux 放行 ----
for port in "$PORTAL_PORT" "$GEN_PUBLIC_PORT"; do
  if command -v firewall-cmd >/dev/null 2>&1 && systemctl is-active --quiet firewalld; then
    firewall-cmd --permanent --add-port="${port}/tcp" || true
    firewall-cmd --reload || true
  fi
  if command -v semanage >/dev/null 2>&1; then
    semanage port -a -t http_port_t -p tcp "$port" 2>/dev/null \
      || semanage port -m -t http_port_t -p tcp "$port" 2>/dev/null \
      || true
  fi
done
echo "✅ firewalld/SELinux 已放行 $PORTAL_PORT $GEN_PUBLIC_PORT（若组件在用）"

# ---- 5. 服务 venv 与依赖（不碰系统 Python）----
cd "$SERVICE_DIR"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt
echo "✅ venv 依赖就绪"

# ---- 6. systemd unit ----
if [ ! -f /etc/tuanzii-gen.env ]; then
  cat > /etc/tuanzii-gen.env <<'ENVEOF'
# 生成服务密钥（chmod 600，不进仓库）。填好后再 systemctl start。
ANTHROPIC_API_KEY=
JWT_SECRET=
# 登录代理目标：tuanzi-server-base 地址（不带尾斜杠；本机 Nginx 反代 + 全局 /api 前缀）
TUANZI_AUTH_BASE=http://43.140.214.49/api
ENVEOF
  chmod 600 /etc/tuanzii-gen.env
  echo "⚠️ 已生成 /etc/tuanzii-gen.env 骨架——请填入 ANTHROPIC_API_KEY 与 JWT_SECRET（与 tuanzi-server-base 共享）"
fi
sed -e "s|__SERVICE_DIR__|$SERVICE_DIR|g" \
    "$SCRIPT_DIR/tuanzii-gen.service" \
    > /etc/systemd/system/tuanzii-gen.service
systemctl daemon-reload
systemctl enable tuanzii-gen >/dev/null 2>&1 || true
if grep -q '^ANTHROPIC_API_KEY=..' /etc/tuanzii-gen.env && grep -q '^JWT_SECRET=..' /etc/tuanzii-gen.env; then
  systemctl restart tuanzii-gen
  sleep 2
  systemctl --no-pager --lines=5 status tuanzii-gen || true
else
  echo "↷ 密钥未填全，服务未启动——填好 /etc/tuanzii-gen.env 后执行：systemctl start tuanzii-gen"
fi
echo "✅ systemd unit 已安装并启用（崩溃重拉/开机自启；日志 journalctl -u tuanzii-gen -f）"

# ---- 7. 人工待办 ----
cat <<'TODOEOF'

====================== 人工待办（机器办不了的）======================
1. 腾讯云控制台 → 安全组：放行入站 TCP ${PORTAL_PORT} 与 ${GEN_PUBLIC_PORT}（firewalld 只管机内）
2. 填 /etc/tuanzii-gen.env 的两个密钥（若上面提示未填），然后 systemctl start tuanzii-gen
3. 生产演练（24 号票验收）：
   - 手机公网打开 http://<CVM公网IP>:${GEN_PUBLIC_PORT}/course/new 登录开课
   - 或直接 http://<CVM公网IP>:${GEN_PUBLIC_PORT}/health 探活
====================================================================
TODOEOF
echo "=== 装机完成。deploy.sh 已退休：发课走服务发布口，更新代码走 git pull + systemctl restart ==="

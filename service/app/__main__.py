"""命令行启动入口：python -m app（在 service/ 目录下执行）。

绑定写死 127.0.0.1:9100——「只绑回环、公网走 Nginx 反代」是安全不变量，
进代码、不进配置，杜绝环境变量把监听地址改出去的口子。
"""

import uvicorn

from app.main import create_app

if __name__ == "__main__":
    uvicorn.run(create_app(), host="127.0.0.1", port=9100)

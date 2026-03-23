
# gunicorn 配置文件示例

# 服务器地址
bind = "0.0.0.0:8000"

# 工作进程数（建议 = CPU核心数 * 2 + 1）
workers = 4

# 工作模式
worker_class = "uvicorn.workers.UvicornWorker"

# 每个工作进程的线程数（仅在使用 sync 或 gevent 时有效）
threads = 1

# 超时时间（秒）
timeout = 120

# 保持连接时间
keepalive = 5

# 日志
accesslog = "-"
errorlog = "-"
loglevel = "info"

# 最大请求数后重启 worker（防止内存泄漏）
max_requests = 1000
max_requests_jitter = 50

# 预加载应用（共享内存，减少内存使用）
preload_app = True

# 进程名
proc_name = "xiaozixi-api"

# 钩子函数
def on_starting(server):
    print("Gunicorn 启动中...")

def on_reload(server):
    print("Gunicorn 重新加载...")

def when_ready(server):
    print(f"Gunicorn 已就绪，监听 {server.cfg.bind}")

def on_exit(server):
    print("Gunicorn 关闭...")

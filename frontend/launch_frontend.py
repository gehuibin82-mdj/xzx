import subprocess, sys, time

log_file = open(r"D:\xiaozixi\frontend\vite.log", "w", encoding="utf-8")

proc = subprocess.Popen(
    ["npm", "run", "dev"],
    cwd=r"D:\xiaozixi\frontend",
    stdout=log_file,
    stderr=log_file,
    shell=True
)

print(f"PID={proc.pid}")
time.sleep(8)
log_file.flush()

with open(r"D:\xiaozixi\frontend\vite.log", encoding="utf-8", errors="replace") as f:
    content = f.read()

# 只打印 ASCII 安全内容
safe = content.encode("gbk", errors="replace").decode("gbk", errors="replace")
print(safe)

import subprocess
import sys
import time

print("Starting backend on port 8001...")
process = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--log-level", "info"],
    cwd=r"D:\xiaozixi\backend",
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    bufsize=1
)

# 读取前 30 秒输出
start_time = time.time()
while time.time() - start_time < 30:
    line = process.stdout.readline()
    if line:
        print(line, end='')
        if "Application startup complete" in line:
            print("\n[OK] Backend started successfully!")
            break
    if process.poll() is not None:
        print("\n[ERROR] Backend process exited!")
        break

# 保持运行
print("\nBackend is running. Press Ctrl+C to stop.")
try:
    for line in process.stdout:
        print(line, end='')
except KeyboardInterrupt:
    process.terminate()
    print("\nBackend stopped.")

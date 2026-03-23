import subprocess, sys
result = subprocess.run(
    [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"],
    capture_output=True, text=True, timeout=10,
    cwd=r"D:\xiaozixi\backend"
)
print("STDOUT:", result.stdout)
print("STDERR:", result.stderr)
print("RC:", result.returncode)

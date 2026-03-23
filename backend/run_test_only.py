"""运行测试"""
import subprocess
import sys
import os
os.chdir(os.path.dirname(__file__))

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=line", "-x"],
    capture_output=True,
    text=True
)
print(result.stdout)
print(result.stderr)

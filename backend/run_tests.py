"""
测试运行脚本
"""
import subprocess
import sys
import os
from pathlib import Path

# 确保在 backend 目录运行
backend_dir = Path(__file__).parent
os.chdir(backend_dir)


def run_tests(verbose: bool = False, coverage: bool = False):
    """运行测试"""
    pytest_args = ["pytest", "tests/"]
    
    if verbose:
        pytest_args.append("-v")
    
    if coverage:
        pytest_args.extend([
            "--cov=.",
            "--cov-report=html",
            "--cov-report=term"
        ])
    
    # 排除不需要测试的文件
    pytest_args.extend([
        "--ignore=tests/__pycache__",
        "-x"  # 遇到第一个失败就停止
    ])
    
    result = subprocess.run(pytest_args)
    return result.returncode


def show_help():
    """显示帮助"""
    print("""
小自习室系统 - 测试运行脚本

使用方法:
    python run_tests.py [选项]

选项:
    -h, --help         显示帮助
    -v, --verbose      详细输出
    -c, --coverage    运行覆盖率报告
    -w, --watch        监视模式（文件变化自动重测）

示例:
    python run_tests.py              # 运行所有测试
    python run_tests.py -v           # 详细输出
    python run_tests.py -c          # 带覆盖率
    python run_tests.py tests/test_auth.py  # 只运行认证测试
""")


if __name__ == "__main__":
    args = sys.argv[1:]
    
    if "-h" in args or "--help" in args:
        show_help()
        sys.exit(0)
    
    verbose = "-v" in args or "--verbose" in args
    coverage = "-c" in args or "--coverage" in args
    
    # 过滤掉选项参数
    test_paths = [arg for arg in args if not arg.startswith("-")]
    
    pytest_args = ["pytest"]
    
    if verbose:
        pytest_args.append("-v")
    
    if coverage:
        pytest_args.extend([
            "--cov=main",
            "--cov-report=html",
            "--cov-report=term-missing"
        ])
    
    # 添加测试路径
    if test_paths:
        pytest_args.extend(test_paths)
    else:
        pytest_args.append("tests/")
    
    # 排除特定文件
    pytest_args.extend(["--ignore=tests/__pycache__"])
    
    print(f"运行: {' '.join(pytest_args)}")
    result = subprocess.run(pytest_args)
    sys.exit(result.returncode)

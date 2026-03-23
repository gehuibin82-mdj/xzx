"""测试服务器 - 验证备份API"""
import uvicorn
import sys
sys.path.insert(0, ".")

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8003, reload=False)

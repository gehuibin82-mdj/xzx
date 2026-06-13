from fastapi import FastAPI
import uvicorn

app = FastAPI()

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "后端服务正常"}

if __name__ == "__main__":
    print("启动简单的测试服务...")
    uvicorn.run(app, host="0.0.0.0", port=8003)
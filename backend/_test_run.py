import traceback
import sys
sys.path.insert(0, '.')
try:
    import main
    print("App created, trying to run uvicorn...")
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="info")
except Exception as e:
    traceback.print_exc()

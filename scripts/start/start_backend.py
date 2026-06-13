
import os
import sys
import subprocess
import time

# Change to backend directory
backend_dir = r'd:\xiaozixi\backend'
os.chdir(backend_dir)
print(f'Current directory: {os.getcwd()}')
print()

# Check Redis
print('Checking Redis...')
try:
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2)
    try:
        s.connect(('127.0.0.1', 6379))
        print('  Redis is running')
    except:
        print('  Redis not running, starting...')
        redis_exe = r'd:\xiaozixi\redis\redis-server.exe'
        redis_conf = r'd:\xiaozixi\redis\redis.windows-service.conf'
        subprocess.Popen([redis_exe, redis_conf])
        time.sleep(3)
    finally:
        s.close()
except Exception as e:
    print(f'  Check failed: {e}')

print()
print('Starting backend...')
print()
print('=' * 45)
print('  Backend URL: http://localhost:8002')
print('  API Docs:   http://localhost:8002/docs')
print('  Press Ctrl+C to stop')
print('=' * 45)
print()

# Start backend
try:
    subprocess.run([
        sys.executable, '-m', 'uvicorn', 'main:app',
        '--host', '0.0.0.0', '--port', '8002', '--reload'
    ])
except KeyboardInterrupt:
    print()
    print('Backend stopped by user')
except Exception as e:
    print()
    print(f'Error: {e}')
    input('Press Enter to exit...')

"""测试登录功能"""
import sys
sys.path.insert(0, '.')

# 测试导入
import auth
print("auth.JWT_SECRET_KEY: %s..." % auth.JWT_SECRET_KEY[:20])

import main
print("main.JWT_SECRET_KEY: %s..." % main.JWT_SECRET_KEY[:20])

# 检查密钥是否一致
if auth.JWT_SECRET_KEY == main.JWT_SECRET_KEY:
    print("[OK] JWT 密钥一致！")
else:
    print("[ERROR] JWT 密钥不一致！")
    print("  auth: %s" % auth.JWT_SECRET_KEY)
    print("  main: %s" % main.JWT_SECRET_KEY)

# 测试创建 token
from auth import create_access_token
token = create_access_token(1, "admin", "admin")
print("\n生成的 Token: %s..." % token[:50])

print("\n[OK] 登录模块测试完成！")

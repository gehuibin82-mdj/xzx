import traceback
try:
    import main
    print("IMPORT SUCCESS")
except Exception as e:
    traceback.print_exc()
    print(f"ERROR: {e}")

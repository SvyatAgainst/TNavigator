import os

# Must run before test modules import app: the engine binds DATABASE_URL at import time.
os.environ["APP_ENV"] = "test"
os.environ["DEMO_ENABLED"] = "true"
os.environ["DEMO_ADMIN_SECRET"] = "test-demo-admin-key"
os.environ["MONITOR_INTERVAL_SECONDS"] = "0"
os.environ["LLM_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./test_tnavigation.db"

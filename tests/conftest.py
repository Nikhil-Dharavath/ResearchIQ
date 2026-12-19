"""Give every test run placeholder model settings.

The app reads these at import time. Setting them here lets the suite run from
a clean clone, and means a test can never spend money with a real key.
"""
import os

os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["OPENAI_MODEL"] = "test-model"

import os
import sys

# The app refuses to start without a secret key; tests don't need a real one.
os.environ.setdefault("SECRET_KEY", "test-secret-key")

# Make app.py and commons.py importable.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

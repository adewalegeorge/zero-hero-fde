"""Pytest setup shared by every lab.

Pytest runs in importlib mode (see pytest.ini) so that every lab can name its
test file test_lab.py. Importlib mode doesn't add the project root to
sys.path, so this file adds it, which lets tests import labs.common.
"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

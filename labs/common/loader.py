"""Loads the module a lab's tests run against.

By default, tests run against exercise.py, the file you edit. To check the
reference implementation instead, set FDE_TARGET=solution.
"""

import importlib.util
import os
import sys


def load_target(test_file):
    """Imports exercise.py (or solution.py) from the same folder as test_file."""
    lab_dir = os.path.dirname(os.path.abspath(test_file))
    target = os.environ.get("FDE_TARGET", "exercise")
    path = os.path.join(lab_dir, target + ".py")
    if not os.path.exists(path):
        raise FileNotFoundError("Lab target not found: " + path)
    # A unique module name per lab stops one lab's module from shadowing another's.
    name = "fde_" + os.path.basename(lab_dir) + "_" + target
    if lab_dir not in sys.path:
        sys.path.insert(0, lab_dir)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def live_enabled():
    """Returns True when the learner opted in to real API calls."""
    return os.environ.get("FDE_LIVE") == "1"

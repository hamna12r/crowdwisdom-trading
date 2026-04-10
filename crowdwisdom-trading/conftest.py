"""conftest.py — pytest config."""
import importlib, pytest

def _ok(m):
    try: importlib.import_module(m); return True
    except: return False

def pytest_collection_modifyitems(items):
    for item in items:
        if "VectorStore" in item.nodeid or "APIEndpoints" in item.nodeid:
            item.add_marker(pytest.mark.skipif(not _ok("chromadb"),reason="chromadb not installed"))

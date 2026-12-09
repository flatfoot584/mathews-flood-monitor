"""Shared per-source availability record. Mutated in place by fetch_json and read when building status;
import the objects, never rebind them."""
import threading



SOURCE_HEALTH = {}
_HEALTH_LOCK = threading.Lock()

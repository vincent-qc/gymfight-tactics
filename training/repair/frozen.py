"""Reuse file digests only while a worker's source tree is immutable."""
from contextlib import contextmanager
from functools import lru_cache
import json
from unittest.mock import patch

from env.lib.version import model_manifest


@contextmanager
def frozen_manifests():
    @lru_cache(maxsize=128)
    def manifest(encoded):
        return model_manifest(json.loads(encoded))

    with patch('env.combat.engine.model_manifest', lambda config: manifest(json.dumps(config, sort_keys=True))):
        yield

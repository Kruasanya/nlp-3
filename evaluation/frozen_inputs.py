"""Resolve frozen historical data by its expected hash, never silently accept changed input."""
from pathlib import Path
import hashlib


def resolve_frozen(root, relative, expected):
    root=Path(root)
    current=root/relative
    candidates=[current]
    if relative.startswith('data/'):
        candidates.append(root/'data/snapshots/corpus_20261202'/relative)
    for path in candidates:
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==expected:
            return path
    raise ValueError('Frozen input changed and no matching snapshot exists: '+relative)

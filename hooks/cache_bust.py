"""Add a content hash to extra CSS links (style.css?v=1a2b3c4d).

When the file changes, the link changes, so browsers load the new
stylesheet instead of a cached old one.
"""

import hashlib
from pathlib import Path


def on_config(config):
    docs = Path(config.docs_dir)
    links = []
    for path in config.extra_css:
        file = docs / path
        if "?" not in path and file.is_file():
            digest = hashlib.sha256(file.read_bytes()).hexdigest()[:8]
            path = f"{path}?v={digest}"
        links.append(path)
    config.extra_css = links
    return config

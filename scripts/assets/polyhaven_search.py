"""Print popular Poly Haven assets within one category."""
import urllib.parse
from polyhaven_config import API_BASE_URL
from web_files import read_json


def search(kind, category, top):
    """Print the most-downloaded assets matching a kind and category."""
    d = read_json(f"{API_BASE_URL}/assets?t={kind}&c={urllib.parse.quote(category)}")
    for k, v in sorted(d.items(), key=lambda kv: -kv[1].get("download_count", 0))[:top]:
        print(f"{k:40s} {v['name']}")

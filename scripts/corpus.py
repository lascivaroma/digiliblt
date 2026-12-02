"""Per-repository settings, read from `corpus.json` at the repository root (defaults = this repository).

    {"namespace": "latinLit",                        # CTS namespace: urn:cts:<namespace>:...
     "catalog": "canonical-latinLit.xml",            # root catalog written by build_collections.py
     "catalog_title": "Canonical Latin Literature (Perseus latinLit, Dapytains edition)",
     "upstream": "https://github.com/PerseusDL/canonical-latinLit",
     "catalog_data": "https://github.com/PerseusDL/catalog_data",
     "collective": {"Appendix Vergiliana": "Appendix Vergiliana"}}   # groups that are not authors: name -> French name
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {
    "namespace": "latinLit",
    "catalog": "canonical-latinLit.xml",
    "catalog_title": "Canonical Latin Literature (Perseus latinLit, Dapytains edition)",
    "upstream": "https://github.com/PerseusDL/canonical-latinLit",
    "catalog_data": "https://github.com/PerseusDL/catalog_data",
    "collective": {"Appendix Vergiliana": "Appendix Vergiliana", "Scriptores Historiae Augustae": "Histoire Auguste"},
}


def load():
    cfg = dict(DEFAULTS)
    path = ROOT / "corpus.json"
    if path.exists():
        cfg.update(json.loads(path.read_text(encoding="utf-8")))
    return cfg


if __name__ == "__main__":  # `python scripts/corpus.py key` prints one setting (used by the shell scripts)
    import sys
    v = load()[sys.argv[1]]
    print(v if isinstance(v, str) else json.dumps(v))

"""Parameter loading. All scoring values live in config/params.json."""
import hashlib, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_params(path=None):
    path = path or os.path.join(ROOT, "config", "params.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def params_sha256(params):
    """Stable hash of the parameter set, recorded in every report so a run can be reproduced."""
    blob = json.dumps(params, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def load_templates(directory=None):
    directory = directory or os.path.join(ROOT, "templates")
    out = []
    for name in sorted(os.listdir(directory)):
        if name.endswith(".json"):
            with open(os.path.join(directory, name), encoding="utf-8") as f:
                out.append(json.load(f))
    return out

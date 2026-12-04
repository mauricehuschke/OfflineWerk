"""Allowlisted original field illustrations shared by text guides and optional 3D."""
import json
from pathlib import Path

ILLUSTRATIONS = json.loads(Path(__file__).with_name("field-scenes.json").read_bytes())
PLATES = {value["plate"]["id"] for value in ILLUSTRATIONS.values() if "plate" in value}
PICTURES = {f"/field/{key}.jpg": f"field/{key}.jpg" for key in ILLUSTRATIONS}
PICTURES.update({f"/field/plate-{key}.jpg": f"field/plate-{key}.jpg" for key in PLATES})

"""Only the three curated, private Cubism bundles are addressable."""
from pathlib import Path


SKINS = {"rose": "beierfasite_2", "wind": "qiye_7", "tide": "qiye_9"}
MOTIONS = ("idle", "login", "home", "mail", "main_1", "main_2", "main_3",
           "mission", "mission_complete", "complete", "touch_head", "touch_body")
LIBRARIES = ("core.js", "pixi.js", "pixi-csp.js", "display.js")
MODEL_FILES = ("model3.json", "model.moc3", "physics3.json", "portrait.jpg",
               "textures/texture_00.png", *(f"motions/{key}.motion3.json" for key in MOTIONS))
FILES = {f"vendor/{lib}" for lib in LIBRARIES} | {
    f"{skin}/{name}" for skin in SKINS for name in MODEL_FILES}


def allowed(directory, name):
    if not directory or name not in FILES:
        return False
    path = Path(directory)
    for part in name.split("/"):
        path = path / part
        if path.is_symlink():
            return False
    return path.is_file()


def available(directory):
    if not all(allowed(directory, f"vendor/{lib}") for lib in LIBRARIES):
        return []
    return [skin for skin in SKINS if all(allowed(directory, f"{skin}/{f}") for f in MODEL_FILES)]

"""Install the supplied starter ZIP, existing covers and Pixi's CSP adapter privately."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from study_art import MOTIONS, SKINS, available

PRIVATE = ROOT / "private"
STARTER = "0d03f840d594ebe62c645cb4b7ea0945d03187e5984e467bbf11c8b654a36662"
CSP = "94bb4bfdbd015087772ee03bc4117e253c326e8ca73a61646bd331b22f6847ad"


def prepare(source, covers):
    dest = PRIVATE / "study-art"
    if dest.exists():
        raise SystemExit("已存在 private/study-art，请先将旧目录另存。")
    plugin = PRIVATE / "node_modules/@pixi/unsafe-eval"
    adapter = (plugin / "dist/browser/unsafe-eval.min.js").read_bytes()
    # These files run as scripts on the application's origin. Only install the
    # reviewed local archive and the CSP-compatible adapter for this Pixi build.
    if source.stat().st_size != 28531009 or sha256(source.read_bytes()).hexdigest() != STARTER:
        raise SystemExit("请选择已核对的 azurlane-starter.zip 轻量包。")
    if sha256(adapter).hexdigest() != CSP:
        raise SystemExit("请安装 @pixi/unsafe-eval@6.5.10。")
    with TemporaryDirectory(dir=PRIVATE) as temp, ZipFile(source) as package:
        stage = Path(temp) / "study-art"
        vendor = stage / "vendor"
        vendor.mkdir(parents=True)
        (vendor / "pixi-csp.js").write_bytes(adapter)
        (vendor / "pixi-csp.LICENSE").write_bytes((plugin / "LICENSE").read_bytes())
        for lib in ("core.js", "display.js", "pixi.js", "pixi.LICENSE", "display.LICENSE"):
            (vendor / lib).write_bytes(package.read("azurlane/vendor/" + lib))
        for key, model in SKINS.items():
            prefix = f"azurlane/models/{model}/"
            target = stage / key
            (target / "textures").mkdir(parents=True)
            (target / "motions").mkdir()
            (target / "portrait.jpg").write_bytes((covers / (key + ".jpg")).read_bytes())
            config = json.loads(package.read(prefix + "model3.json"))
            refs = config["FileReferences"]
            for prop, filename in (("Moc", "model.moc3"), ("Physics", "physics3.json")):
                (target / filename).write_bytes(package.read(prefix + refs[prop]))
                refs[prop] = filename
            texture = "textures/texture_00.png"
            (target / texture).write_bytes(package.read(prefix + texture))
            groups = ["Idle" if name == "idle" else name for name in MOTIONS]
            refs["Motions"] = {group: refs["Motions"][group] for group in groups}
            for group in groups:
                filename = refs["Motions"][group][0]["File"]
                (target / filename).write_bytes(package.read(prefix + filename))
            (target / "model3.json").write_text(json.dumps(config), encoding="utf-8")
        if available(stage) != list(SKINS):
            raise SystemExit("素材不完整，已停止安装。")
        stage.rename(dest)
    print(f"已安装 {len(SKINS)} 款皮肤，每款 {len(MOTIONS)} 个动作。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("starter", type=Path)
    parser.add_argument("--covers", type=Path, default=PRIVATE / "login-art")
    args = parser.parse_args()
    prepare(args.starter, args.covers)

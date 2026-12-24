"""Compare a reference PNG with a normal source-over layer stack in memory."""

import argparse
import json
import sys
import warnings
from pathlib import Path, PureWindowsPath

try:
    from PIL import Image, ImageChops
    from PIL.Image import DecompressionBombError
except ImportError:
    Image = None
    DecompressionBombError = ImportError


class Invalid(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid("命令参数有误，运行 --help 查看用法。")


def options():
    p = Parser(prog="check_layers.py", description="只读检查原位普通叠加图层，输出 JSON。")
    p.add_argument("manifest", help="包含 reference 和 layers 的本地 JSON 清单")
    p.add_argument("--tolerance", type=int, default=0, help="忽略不超过此值的通道差异，默认 0")
    p.add_argument("--allow-pixels", type=int, default=0, help="允许超差的像素数，默认 0")
    args = p.parse_args()
    if not 0 <= args.tolerance <= 255 or args.allow_pixels < 0:
        raise Invalid("通道容差范围为 0 到 255，允许像素数不能为负。")
    return args


def read_png(root, name):
    if not isinstance(name, str) or not name or ":" in name:
        raise Invalid("文件名须为相对 PNG 路径。")
    path = PureWindowsPath(name)
    if path.anchor or ".." in path.parts or path.suffix.lower() != ".png":
        raise Invalid("PNG 文件必须位于清单目录内。")
    file = root.joinpath(*path.parts).resolve(strict=True)
    if not file.is_relative_to(root) or not file.is_file():
        raise Invalid("PNG 路径超出清单目录或不是文件。")
    with file.open("rb") as source:
        header = source.read(25)
        if len(header) != 25 or header[24] != 8:
            raise Invalid("请提供每通道 8 位的 PNG。")
    with Image.open(file, formats=["PNG"]) as im:
        if im.mode not in ("RGB", "RGBA") or im.is_animated:
            raise Invalid("请使用单帧 RGB 或 RGBA PNG。")
        return im.convert("RGBA")


def composite(root, data):
    if not isinstance(data, dict) or set(data) != {"reference", "layers"}:
        raise Invalid("清单仅支持 reference 和 layers。")
    layers = data["layers"]
    if not isinstance(layers, list) or not layers:
        raise Invalid("至少需要一个图层。")
    reference = read_png(root, data["reference"])
    canvas = Image.new("RGBA", reference.size)
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or not set(layer) <= {"file", "x", "y"}:
            raise Invalid(f"第 {i + 1} 层只支持 file、x、y。特殊混合请先在原工具中复合。")
        x, y = layer.get("x", 0), layer.get("y", 0)
        if type(x) is not int or type(y) is not int:
            raise Invalid(f"第 {i + 1} 层偏移必须是整数像素。")
        part = read_png(root, layer.get("file"))
        if x >= canvas.width or y >= canvas.height or x + part.width <= 0 or y + part.height <= 0:
            raise Invalid(f"第 {i + 1} 层完全落在画布外，请核对偏移。")
        canvas.alpha_composite(part, dest=(x, y))
    return reference, canvas


def compare(a, b, args):
    # Check alpha separately and ignore hidden RGB by comparing both mattes.
    delta = ImageChops.difference(a.getchannel("A"), b.getchannel("A"))
    for value in (0, 255):
        bg = Image.new("RGBA", a.size, (value, value, value, 255))
        left = Image.alpha_composite(bg, a).convert("RGB")
        right = Image.alpha_composite(bg, b).convert("RGB")
        for channel in ImageChops.difference(left, right).split():
            delta = ImageChops.lighter(delta, channel)
    hist = delta.histogram()
    bad = sum(hist[args.tolerance + 1:])
    bounds = delta.point(lambda v: 255 if v > args.tolerance else 0).getbbox()
    return dict(status="issues" if bad > args.allow_pixels else "ok",
                size=a.size, max_delta=delta.getextrema()[1],
                over_tolerance=bad, bbox=bounds, tolerance=args.tolerance,
                allow_pixels=args.allow_pixels)


def main():
    try:
        args = options()
        if Image is None:
            raise Invalid("需要 Pillow。请在可用的图像处理环境中运行。")
        path = Path(args.manifest).resolve(strict=True)
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            ref, result = composite(path.parent, data)
            report = compare(ref, result, args)
    except Invalid as exc:
        report = dict(status="error", message=str(exc))
    except (OSError, ValueError, RuntimeError, SyntaxError, OverflowError, Warning,
            DecompressionBombError):
        report = dict(status="error", message="请检查清单格式、文件可读性及 PNG 格式与尺寸。")
    print(json.dumps(report, allow_nan=False))
    return {"ok": 0, "issues": 1, "error": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())

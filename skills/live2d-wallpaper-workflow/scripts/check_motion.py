"""离线检查二维网格与具名测段的采样姿态。"""

import argparse
import json
import math
import sys
from pathlib import Path


class Invalid(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid("请用 --help 检查参数、文件名和阈值。")


def options():
    parser = Parser(prog="check_motion.py", add_help=False,
                    description="读取网格或测段采样，输出 JSON。返回码 0 通过，1 有异常，2 输入无效。")
    parser.add_argument("-h", "--help", action="help", help="显示说明并退出")
    parser.add_argument("source", metavar="输入", help="UTF-8 JSON 文件，传入 - 从标准输入读取")
    parser.add_argument("--loop", action="store_true", help="比较首尾姿态，采样须包含周期终点")
    parser.add_argument("--min-ratio", type=float, default=0.05, help="面积比下限，默认 0.05")
    parser.add_argument("--area-eps", type=float, default=1e-8, help="基准退化面积上限，默认 1e-8")
    parser.add_argument("--seam-tol", type=float, default=0.1, help="接缝距离容差，默认 0.1")
    parser.add_argument("--loop-tol", type=float, default=0.1, help="首尾距离容差，默认 0.1")
    args = parser.parse_args()
    for value in (args.area_eps, args.seam_tol, args.loop_tol):
        if not math.isfinite(value) or value < 0:
            raise Invalid("容差须为非负有限数。")
    if not 0 < args.min_ratio <= 1:
        raise Invalid("面积比下限须大于零且不超过一。")
    return args


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def coordinates(points, minimum):
    if not isinstance(points, list) or len(points) < minimum:
        raise Invalid(f"每组坐标至少需要 {minimum} 个点。")
    for p in points:
        if not isinstance(p, list) or len(p) != 2 or not all(map(number, p)):
            raise Invalid("每个点必须是两个有限数构成的数组。")
    return points


def valid_indices(row, size, point_count):
    return (isinstance(row, list) and len(row) == size and
            all(type(i) is int and 0 <= i < point_count for i in row))


def prepare_segments(segments, rest):
    names = set()
    results = []
    for i, spec in enumerate(segments):
        if not isinstance(spec, dict) or set(spec) != {"name", "points", "min_ratio", "max_ratio"}:
            raise Invalid(f"segments[{i}] 须包含且仅包含 name、points、min_ratio、max_ratio。")
        name, pair = spec["name"], spec["points"]
        if not isinstance(name, str) or not name.strip() or name.strip() in names:
            raise Invalid(f"segments[{i}] 的名称须为非空且不重复的字符串。")
        names.add(name.strip())
        if not valid_indices(pair, 2, len(rest)) or pair[0] == pair[1]:
            raise Invalid(f"segments[{i}] 需要两个不同且有效的点索引。")
        low, high = spec["min_ratio"], spec["max_ratio"]
        if not (number(low) and number(high) and 0 < low <= 1 <= high):
            raise Invalid(f"segments[{i}] 的长度比范围须为有限数，且满足 0 < min_ratio <= 1 <= max_ratio。")
        length = math.dist(rest[pair[0]], rest[pair[1]])
        if not math.isfinite(length) or length <= 0:
            raise Invalid(f"segments[{i}] 的静止长度须为正的有限数。")
        results.append(dict(spec, rest_length=length, min_seen=None, max_seen=None, errors=0))
    return results


def validate(data, loop):
    if not isinstance(data, dict):
        raise Invalid("顶层须为 JSON 对象。")
    if set(data) - {"rest", "triangles", "frames", "seams", "segments"}:
        raise Invalid("顶层仅支持 rest、triangles、frames、seams 和 segments，请检查字段拼写。")
    triangles = data.get("triangles", [])
    seams = data.get("seams", [])
    segments = data.get("segments", [])
    frames = data.get("frames")
    if not isinstance(segments, list):
        raise Invalid("segments 须为数组。")
    if not triangles and not segments:
        raise Invalid("至少提供一个三角形或一条测段。")
    minimum = 3 if triangles else 2
    rest = coordinates(data.get("rest"), minimum)
    for items, size in ((triangles, 3), (seams, 2)):
        if not isinstance(items, list):
            raise Invalid("triangles 和 seams 须为数组。")
        for row in items:
            if not valid_indices(row, size, len(rest)):
                raise Invalid("三角形或接缝的索引数量、类型或范围有误。")
            if size == 2 and row[0] == row[1]:
                raise Invalid("接缝需要两个不同的点索引。")
    if not isinstance(frames, list) or len(frames) < (2 if loop else 1):
        raise Invalid("至少提供一帧，检查循环时至少提供首尾两帧。")
    previous = -math.inf
    for frame in frames:
        if not isinstance(frame, dict) or not number(frame.get("t")) or frame["t"] <= previous:
            raise Invalid("帧时间 t 须为严格递增的有限数。")
        if len(coordinates(frame.get("points"), minimum)) != len(rest):
            raise Invalid("帧与基准的点数不一致。")
        previous = frame["t"]
    return rest, triangles, seams, frames, prepare_segments(segments, rest)


def area(points, triangle):
    (x, y), (u, v), (s, t) = (points[i] for i in triangle)
    return ((u - x) * (t - y) - (s - x) * (v - y)) / 2


def exceeds(value, limit):
    # Preserve a strict zero tolerance without flagging tiny rounding errors at a positive limit.
    return value > limit and not math.isclose(value, limit, rel_tol=1e-12)


def check(data, args):
    rest, triangles, seams, frames, segments = validate(data, args.loop)
    counts = dict(degenerate_rest=0, flipped=0, collapsed=0, open_seams=0, loop_errors=0)
    worst = dict(rest_area=None, area_ratio=None, seam_distance=None, loop_distance=None)

    def record(key, value, index, t=None, *, minimum=False):
        if not math.isfinite(value):
            raise Invalid("计算结果超出范围，请调整坐标单位。")
        old = worst[key]
        if old is None or (value < old["value"] if minimum else value > old["value"]):
            worst[key] = dict(value=value, index=index, t=t)

    def check_seams(points, t=None):
        for i, (a, b) in enumerate(seams):
            distance = math.dist(points[a], points[b])
            record("seam_distance", distance, i, t)
            if exceeds(distance, args.seam_tol):
                counts["open_seams"] += 1

    valid = []
    for i, triangle in enumerate(triangles):
        base = area(rest, triangle)
        record("rest_area", abs(base), i, minimum=True)
        if not exceeds(abs(base), args.area_eps):
            counts["degenerate_rest"] += 1
        else:
            valid.append((i, triangle, base))
    check_seams(rest)
    for frame in frames:
        points, t = frame["points"], frame["t"]
        check_seams(points, t)
        for i, segment in enumerate(segments):
            a, b = segment["points"]
            ratio = math.dist(points[a], points[b]) / segment["rest_length"]
            if not math.isfinite(ratio):
                raise Invalid(f"segments[{i}] 长度比超出范围，请检查坐标单位和静止长度。")
            if segment["min_seen"] is None or ratio < segment["min_seen"]["value"]:
                segment["min_seen"] = dict(value=ratio, t=t)
            if segment["max_seen"] is None or ratio > segment["max_seen"]["value"]:
                segment["max_seen"] = dict(value=ratio, t=t)
            if exceeds(segment["min_ratio"], ratio) or exceeds(ratio, segment["max_ratio"]):
                segment["errors"] += 1
        for i, triangle, base in valid:
            ratio = area(points, triangle) / base
            record("area_ratio", ratio, i, t, minimum=True)
            if ratio < 0:
                counts["flipped"] += 1
            elif exceeds(args.min_ratio, ratio):
                counts["collapsed"] += 1
    if args.loop:
        for i, (start, end) in enumerate(zip(frames[0]["points"], frames[-1]["points"])):
            distance = math.dist(start, end)
            record("loop_distance", distance, i, frames[-1]["t"])
            if exceeds(distance, args.loop_tol):
                counts["loop_errors"] += 1
    if segments:
        counts["segment_errors"] = sum(segment["errors"] for segment in segments)
    status = "issues" if any(counts.values()) else "ok"
    result = dict(status=status, frames=len(frames), points=len(rest), seam_pairs=len(seams),
                  triangles=len(triangles), counts=counts, worst=worst)
    if segments:
        result["segments"] = segments
    return result


def main():
    try:
        args = options()
        raw = sys.stdin.buffer.read() if args.source == "-" else Path(args.source).read_bytes()
        result = check(json.loads(raw.decode("utf-8-sig")), args)
    except Invalid as exc:
        result = dict(status="error", message=str(exc))
    except (OSError, ValueError, OverflowError, RecursionError):
        result = dict(status="error", message="无法读取输入，请检查文件、UTF-8 编码、JSON 格式和数值范围。")
    print(json.dumps(result, allow_nan=False))
    return {"ok": 0, "issues": 1, "error": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

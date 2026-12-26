#!/usr/bin/env python3
"""Offline checks for editable Wallpaper Engine 2D puppet sources. No code execution."""
import argparse
from collections import Counter
import json
import math
import ntpath
import stat
from pathlib import Path, PureWindowsPath
import sys


def integer(x):
    return type(x) is int


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def numbers(seq):
    if isinstance(seq, str):
        seq = seq.split()
    if not isinstance(seq, list) or not seq or any(isinstance(x, bool) for x in seq):
        raise ValueError()
    values = [float(x) for x in seq]
    if not all(map(math.isfinite, values)):
        raise ValueError()
    return values


def entries(obj, field):
    items = obj.get(field)
    if items is None:
        return []
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise ValueError()
    return items


class Audit:
    def __init__(self, folder, require_animation):
        self.root = folder.resolve(strict=True)
        self.required = require_animation
        self.models = {}
        self.clips = {}
        self.unkeyed = set()
        self.stats = Counter(objects=0, puppets=0, bones=0, vertices=0, clips=0,
                             bindings=0, verified_bindings=0)
        self.issues = Counter()
        self.first = {}
        self.status = 0

    def flag(self, code, at, level=2):
        self.status = max(self.status, level)
        key = (level, code)
        self.issues[key] += 1
        self.first.setdefault(key, at)

    def result(self):
        return {"exit": self.status, "stats": dict(self.stats),
                "findings": [{"severity": "stop" if level == 2 else "review",
                              "code": code, "count": self.issues[level, code], "first": at}
                             for (level, code), at in self.first.items()]}

    def path(self, name):
        # Never follow references to another project, UNC path or device.
        if not isinstance(name, str) or not name.strip():
            raise ValueError()
        win = PureWindowsPath(name)
        if win.anchor or ".." in win.parts or ":" in name or "\0" in name:
            raise ValueError()
        file = self.root
        for part in win.parts:
            reserved = (ntpath.isreserved(part) if hasattr(ntpath, "isreserved")
                        else PureWindowsPath(part).is_reserved())
            if part.endswith((" ", ".")) or reserved:
                raise ValueError()
            file /= part
            try:
                info = file.lstat()
            except FileNotFoundError:
                continue
            if (stat.S_ISLNK(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError()
        if not file.resolve().is_relative_to(self.root):
            raise ValueError()
        return file

    @staticmethod
    def read(f):
        if f.suffix.lower() != ".json" or f.stat().st_size > 64 * 1024 * 1024:
            raise ValueError()
        obj = json.loads(f.read_text(encoding="utf-8-sig"))
        if not isinstance(obj, dict):
            raise ValueError()
        return obj

    def ids(self, items, at):
        seen = set()
        for i, item in enumerate(items):
            k = item.get("id")
            if not integer(k) or k in seen:
                self.flag("invalid-or-duplicate-id", f"{at}[{i}]")
            else:
                seen.add(k)
        return seen

    def skeleton(self, rig, at):
        bones = entries(rig, "bones")
        ids = self.ids(bones, at + ".bones")
        self.stats["bones"] += len(bones)
        if not bones:
            self.flag("empty-skeleton", at, 1)
        # Parent is an array offset. Weights and tracks use bone IDs instead.
        visited = set()
        for i in range(len(bones)):
            chain = set()
            index = i
            while index is not None and index != -1:
                if not integer(index) or not 0 <= index < len(bones):
                    self.flag("parent-index", f"{at}.bones[{i}]")
                    break
                if index in visited:
                    break
                if index in chain:
                    self.flag("parent-cycle", f"{at}.bones[{i}]")
                    break
                chain.add(index)
                index = bones[index].get("parent")
            visited.update(chain)
        for i, pose in enumerate(entries(rig, "referencepose")):
            if not integer(pose.get("id")) or pose["id"] not in ids:
                self.flag("reference-bone", f"{at}.referencepose[{i}]")
        weights = entries(rig, "weights")
        self.stats["vertices"] += len(weights)
        if not weights:
            self.flag("no-weights", at, 1)
        for i, item in enumerate(weights):
            loc = f"{at}.weights[{i}]"
            try:
                idx, w = numbers(item.get("indices")), numbers(item.get("weights"))
                if len(idx) != len(w) or min(w) < 0 or abs(sum(w) - 1) > 0.001:
                    raise ValueError()
                if any(value > 0 and (not k.is_integer() or k not in ids)
                       for k, value in zip(idx, w)):
                    self.flag("weight-bone", loc)
            except (TypeError, ValueError, OverflowError):
                self.flag("invalid-weights", loc)
        return ids

    def animation(self, clip, ids, at):
        length, fps = clip.get("length"), clip.get("fps")
        if not finite(length) or not finite(fps) or min(fps, length) <= 0:
            self.flag("clip-timing", at, 1)
            length = None
        keyed = False
        for i, track in enumerate(entries(clip, "bones")):
            loc = f"{at}.bones[{i}]"
            if not integer(track.get("id")) or track["id"] not in ids:
                self.flag("track-bone", loc)
            for kind in ("origin", "angles", "scale", "alpha", "priorityoffset"):
                data = track.get(kind)
                if data is None:
                    continue
                curves = data.values() if isinstance(data, dict) else [data]
                for axis, curve in enumerate(curves):
                    if curve is None:
                        continue
                    if not isinstance(curve, list):
                        self.flag("unknown-curve", loc, 1)
                        continue
                    prev = -1
                    for j, key in enumerate(curve):
                        frame = key.get("frame") if isinstance(key, dict) else None
                        pos = f"{loc}.{kind}.curve[{axis}][{j}]"
                        if not finite(frame) or not finite(key.get("value")) or frame < 0 or frame < prev:
                            self.flag("invalid-key", pos)
                            break
                        if frame == prev or (length is not None and frame > length):
                            self.flag("key-range", pos, 1)
                        keyed = True
                        prev = frame
                        for side in ("front", "back"):
                            handle = key.get(side)
                            if isinstance(handle, dict) and any(
                                    k in handle and not finite(handle[k]) for k in ("x", "y")):
                                self.flag("invalid-handle", pos)

        return keyed

    def puppet(self, mdl, at):
        if mdl in self.clips:
            return self.clips[mdl]
        self.stats["puppets"] += 1
        self.clips[mdl] = None
        if mdl.suffix.lower() != ".mdl":
            self.flag("unknown-puppet-format", at, 1)
            return None
        runtime = mdl.is_file() and mdl.stat().st_size > 0
        if not runtime:
            self.flag("missing-runtime-model", at)
        source = self.path(mdl.with_suffix(".json").relative_to(self.root).as_posix())
        if not source.is_file():
            self.flag("missing-editor-source", at, 1)
            return None
        # A single save may write either file first. Dates are only a triage hint.
        if runtime and source.stat().st_mtime - mdl.stat().st_mtime > 2:
            self.flag("source-newer-than-model", at, 1)
        doc = self.read(source)
        if not isinstance(doc.get("puppet"), dict):
            self.flag("unknown-puppet-source", at, 1)
            return None
        ids = self.skeleton(doc["puppet"], at + ".puppet")
        clips = entries(doc, "animations")
        self.stats["clips"] += len(clips)
        self.clips[mdl] = self.ids(clips, at + ".animations")
        for i, clip in enumerate(clips):
            keyed = self.animation(clip, ids, f"{at}.animations[{i}]")
            if not keyed and integer(clip.get("id")):
                self.unkeyed.add((mdl, clip["id"]))
        return self.clips[mdl]

    def image(self, obj, at):
        if (not isinstance(obj["image"], str) or
                (obj.get("animationlayers") is not None and
                 not isinstance(obj["animationlayers"], list))):
            self.flag("unknown-image-format", at, 1)
            return
        layers = entries(obj, "animationlayers")
        self.stats["bindings"] += len(layers)
        model = self.path(obj["image"])
        if model not in self.models:
            if not model.is_file():
                self.flag("missing-or-built-in-image", at, 1)
                return
            self.models[model] = self.read(model).get("puppet")
        ref = self.models[model]
        if not ref:
            if layers:
                self.flag("no-puppet-reference", at, 1)
            return
        if not isinstance(ref, str):
            self.flag("unknown-puppet-reference", at, 1)
            return
        mdl = self.path(ref)
        clips = self.puppet(mdl, at)
        if not layers:
            if clips:
                self.flag("clips-not-mounted", at, 1)
            return
        self.ids(layers, at + ".animationlayers")
        names = set()
        for i, layer in enumerate(layers):
            loc = f"{at}.animationlayers[{i}]"
            name = layer.get("name")
            if isinstance(name, str) and name:
                if name in names:
                    self.flag("duplicate-layer-name", loc, 1)
                names.add(name)
            if clips is not None:
                key = layer.get("animation")
                if not integer(key) or key not in clips:
                    self.flag("missing-clip", loc)
                else:
                    self.stats["verified_bindings"] += 1
                    if (mdl, key) in self.unkeyed:
                        self.flag("no-known-bone-keys", loc, 1)
        if obj.get("visible") is False or all(
                layer.get("visible") is False or layer.get("blend") == 0 or layer.get("rate") == 0
                for layer in layers):
            self.flag("check-default-playback", at, 1)

    def run(self, object_id=None):
        at = "project"
        try:
            project = self.read(self.path("project.json"))
            if str(project.get("type")).lower() != "scene":
                self.flag("not-scene", at)
                return self.result()
            at = "scene"
            scene = self.read(self.path(project.get("file")))
            if not isinstance(scene.get("objects"), list):
                raise ValueError()
            objects = entries(scene, "objects")
            self.stats["objects"] = len(objects)
            self.ids(objects, "objects")
            if object_id is not None and not any(o.get("id") == object_id for o in objects):
                self.flag("unknown-object-id", "scene")
                return self.result()
            for i, obj in enumerate(objects):
                if object_id is not None and obj.get("id") != object_id:
                    continue
                at = f"objects[{i}]"
                if "image" in obj:
                    try:
                        self.image(obj, at)
                    except (OSError, ValueError, TypeError, OverflowError, RuntimeError):
                        self.flag("invalid-input-or-path", at)
            if (self.required or object_id is not None) and not self.stats["verified_bindings"]:
                self.flag("no-verifiable-animation", "scene")
        except (OSError, ValueError, TypeError, OverflowError, RuntimeError):
            self.flag("invalid-input-or-path", at)
        return self.result()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", type=Path, help="Local source directory or project.json")
    ap.add_argument("--require-animation", action="store_true",
                    help="Require at least one image layer bound to a known puppet clip")
    ap.add_argument("--object-id", type=int,
                    help="Check bindings on this scene object only and require an animation on it")
    args = ap.parse_args()
    p = args.project
    if p.name.lower() == "project.json" and p.is_file():
        p = p.parent
    try:
        result = Audit(p, args.require_animation).run(args.object_id)
    except (OSError, ValueError, RuntimeError):
        result = {"exit": 2, "findings": [{"severity": "stop", "code": "invalid-project-path"}]}
    print(json.dumps(result, indent=2))
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())

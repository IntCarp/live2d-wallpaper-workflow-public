"""Read-only, offline review of an unpacked Wallpaper Engine project. Python 3.10+."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import unicodedata

GUIDE = "https://store.steampowered.com/news/app/431960/view/686398872497422522"
CHANNEL = "Publish and update only through Wallpaper Engine. No external uploader."
EXECUTABLE = {".exe", ".msi", ".scr", ".dll", ".sys", ".com", ".bat", ".cmd",
              ".ps1", ".vbs", ".hta", ".url", ".lnk", ".jar", ".reg", ".appx"}
JSON_EXTENSIONS = {".json", ".tex-json"}
TEXT = JSON_EXTENSIONS | {".js", ".mjs", ".html", ".htm", ".css", ".frag", ".vert", ".txt", ".svg"}
ID_FIELDS = {"workshopid", "publishedfileid", "publishfileid", "authorsteamid", "workshopurl"}
LIMIT = 64 * 1024 * 1024
# Static hints only. Never execute code, resolve URLs or include matched text in reports.
HINTS = {
    "external-upload": r"\b(?:steamcmd|workshop_build_item|ISteamUGC::SubmitItemUpdate)\b",
    "web-navigation": r"<\s*iframe\b|(?:window|document|parent|top)\.location\b|"
                      r"\blocation\s*(?:=|\.\s*(?:replace|href|assign)\b)|http-equiv\s*=\s*['\"]?refresh",
    "review-code": r"\b(?:eval|Function|fetch|require|XMLHttpRequest|WebSocket|executeUserShortcut|openURL)\s*\("
                   r"|<\s*(?:object|embed|script|svg)\b|\bon\w+\s*=\s*['\"]",
    "review-address": r"(?:https?|steam|file)://|javascript:|(?<!\w)[A-Za-z]:[\\/]|/(?:home|Users)/",
    "check-rating-request": r"(?i:rate\s+for\s+rate|fav\s+for\s+fav|positive\s+rating|互赞|互评|好评)",
    "possible-secret": r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:api[_-]?key|access[_-]?token|"
                       r"password|secret)\s*['\"]?\s*[:=]|\b(?:gh[pousr]_|github_pat_)[a-zA-Z0-9_]{20,}",
}
PATTERNS = {key: re.compile(pattern, re.I) for key, pattern in HINTS.items()}


def normalized(key):
    return unicodedata.normalize("NFKC", key).casefold()


def invalid(*_):
    raise ValueError("invalid JSON")


def unique(pairs):
    seen = set()
    for key, _ in pairs:
        tag = normalized(key)
        if tag in seen:
            invalid()
        seen.add(tag)
    return dict(pairs)


def decimal(s):
    x = float(s)
    if not math.isfinite(x):
        invalid()
    return x


def parse(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid, parse_float=decimal)


def linked(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400


def layout_stats(props):
    # Group counts only. Never echo custom identifiers or imported texts.
    known = {"bool", "slider", "color", "combo", "group", "groupend", "text",
             "file", "directory", "usershortcut", "title", "description", "divider", "image"}
    types = {}
    conditions = html = 0
    for item in props.values():
        if not isinstance(item, dict):
            continue
        typ = str(item.get("type"))
        group = typ if typ in known else "other"
        types[group] = types.get(group, 0) + 1
        conditions += int(bool(item.get("condition")))
        html += int(bool(re.search(r"<[a-zA-Z][^>]*>", str(item.get("text", "")))))
    return {"properties": len(props), "types": types, "conditions": conditions, "html_labels": html}


def properties(doc):
    general = doc.get("general", {})
    return general.get("properties", {}) if isinstance(general, dict) else None


class Review:
    def __init__(self):
        self.files = {}
        self.issues = set()
        self.stats = {"files": 0}

    def flag(self, code, where="project.json", severity="review"):
        self.issues.add((severity, code, where))

    def block(self, code, where="project.json"):
        self.flag(code, where, "stop")

    def inventory(self, root):
        if linked(root) or not root.is_dir():
            self.block("invalid-root")
            return
        for folder, dirs, names in os.walk(root, followlinks=False,
                                            onerror=lambda _: self.block("unreadable-folder")):
            for name in sorted(dirs + names):
                path = Path(folder, name)
                rel = path.relative_to(root).as_posix()
                if linked(path):
                    if name in dirs:
                        dirs.remove(name)
                    self.block("linked-path", rel)
                    continue
                info = path.lstat()
                if (name.startswith(".") or getattr(info, "st_file_attributes", 0) & 2
                        or path.suffix.lower() in {".bak", ".zip", ".7z", ".psd", ".pem", ".key", ".log", ".pfx"}
                        or name.lower() in {"thumbs.db", "desktop.ini", "credentials", "id_rsa"}):
                    self.flag("check-private-files", rel)
                if name in dirs:
                    continue
                if not stat.S_ISREG(info.st_mode):
                    self.block("non-regular-file", rel)
                    continue
                key = normalized(rel)
                if key in self.files:
                    self.block("ambiguous-filename", rel)
                self.files[key] = path
                self.stats["files"] += 1
                with path.open("rb") as handle:
                    head = handle.read(16)
                if path.suffix.lower() in EXECUTABLE or head.startswith((b"MZ", b"\x7fELF", b"#!")):
                    self.block("executable-or-launcher", rel)
                elif head.startswith(b"PK\x03\x04"):
                    self.flag("embedded-archive", rel)
                elif path.suffix.lower() not in TEXT | {
                    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".tex", ".ttf", ".otf", ".woff", ".woff2",
                    ".ogg", ".wav", ".mp3", ".mp4", ".webm", ".mpkg", ".mdl", ".bik", ".dds", ".hdr"
                }:
                    self.flag("unclassified-file", rel)

    def asset(self, name, context, builtin=False):
        if not isinstance(name, str) or not name:
            self.block("invalid-reference", context)
            return
        key = normalized(name).replace("\\", "/")
        if ":" in key or any(part.rstrip(" .") == "" for part in key.split("/")):
            self.block("unsafe-reference", context)
            return
        if key not in self.files:
            self.flag("confirm-built-in" if builtin else "missing-reference", context,
                      "review" if builtin else "stop")
        return self.files.get(key)

    def metadata(self, doc, mode, expected_id):
        fields = {normalized(k): v for k, v in doc.items()}
        for k in {"approved", "official", "verified"} & fields.keys():
            self.flag("check-platform-marker-" + k, severity="stop" if mode == "new" else "review")
        ids = {str(fields[k]) for k in ID_FIELDS - {"authorsteamid", "workshopurl"} if k in fields}
        if mode == "new" and ID_FIELDS.intersection(fields):
            self.block("existing-publishing-identity")
        if mode == "auto" and ID_FIELDS.intersection(fields):
            self.flag("confirm-existing-item")
        if mode == "update":
            if len(ids) != 1 or not next(iter(ids)).isdigit() or "0" in ids:
                self.block("ambiguous-update-target")
            elif expected_id and ids != {str(expected_id)}:
                self.block("update-target-mismatch")
            elif not expected_id:
                self.flag("verify-update-target-in-editor")
        if "tags" in fields:
            tags = fields["tags"]
            if not isinstance(tags, list) or len(tags) != 1 or not all(isinstance(x, str) and x.strip() for x in tags):
                self.flag("unusual-tags")
            elif tags[0].strip().casefold() == "unspecified":
                self.flag("select-genre-in-editor")
            elif mode != "update":
                self.flag("verify-genre-in-editor")
        if {"contentrating", "ratingsex", "ratingviolence"}.intersection(fields):
            self.flag("confirm-rating-in-editor")
        kind = str(doc.get("type", "")).lower()
        if kind not in {"scene", "web", "video"}:
            self.block("unsupported-project-type")
        if kind == "scene" and not str(doc.get("file")).lower().endswith(".json"):
            self.block("scene-entry-type")
        self.asset(doc.get("file"), "project.json")
        if not doc.get("preview"):
            self.flag("choose-preview-in-editor")
            return
        cover = self.asset(doc["preview"], "project.json")
        if not cover:
            return
        size = cover.stat().st_size
        self.stats["preview_bytes"] = size
        if size > 1_000_000 or size == 0:
            self.block("preview-size")
        elif size >= 500_000:
            self.flag("preview-over-recommended-size")
        with cover.open("rb") as handle:
            header = handle.read(24)
            if header[:6] in (b"GIF87a", b"GIF89a"):
                if len(header) < 13 or cover.suffix.lower() != ".gif":
                    self.block("gif-header")
                    return
                w, h = struct.unpack_from("<HH", header, 6)
                handle.seek(-1, 2)
                if w != h or not 0 < w <= 256 or handle.read(1) != b";":
                    self.block("gif-dimensions-or-trailer")
            elif not ((cover.suffix.lower() == ".png" and header.startswith(b"\x89PNG\r\n\x1a\n"))
                      or (cover.suffix.lower() in {".jpg", ".jpeg"} and header.startswith(b"\xff\xd8\xff"))):
                self.flag("check-preview-format")

    def controls(self, props):
        if not isinstance(props, dict):
            self.block("invalid-properties")
            return
        self.stats.update(layout_stats(props))
        seen = set()
        for index, (key, item) in enumerate(props.items(), 1):
            where = "property #" + str(index)
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                self.block("invalid-property", where)
                continue
            for field in ("order", "index"):
                if field in item:
                    marker = field, str(item[field])
                    if marker in seen:
                        self.flag("duplicate-" + field, where)
                    seen.add(marker)
            kind, val = item["type"], item.get("value")
            if kind == "bool" and type(val) is not bool:
                self.block("bool-default", where)
            if kind == "slider":
                lo, hi, step = item.get("min"), item.get("max"), item.get("step", 1)
                if not (all(type(x) in (int, float) for x in [lo, val, hi, step])
                        and lo <= val <= hi and lo < hi and step > 0):
                    self.block("slider-range", where)
                elif "step" in item and not math.isclose((val-lo)/step, round((val-lo)/step), abs_tol=1e-6):
                    self.flag("slider-step", where)
            label = item.get("text")
            if isinstance(label, str) and ("```" in label or "~~~" in label):
                self.flag("check-pasted-code-block", where)
            if kind == "usershortcut":
                self.flag("check-shortcut", where)
            expr = item.get("condition", "")
            if not isinstance(expr, str):
                self.flag("check-condition", where)
            elif expr:
                stripped = re.sub(r"""'[^']*'|\x22[^\x22]*\x22""", "", expr)
                refs = re.findall(r"([\w]+)\s*\.\s*value\b", stripped)
                if not refs or key in refs or set(refs) - props.keys():
                    self.flag("check-condition", where)

    def inspect_text(self, content, label, scene):
        # Avoid applying regexes repeatedly to large encoded animation arrays.
        if len(content) > 1024 * 1024:
            content = re.sub(r"[a-zA-Z0-9+/]{512,}", " ", content)
        for code, pattern in PATTERNS.items():
            if pattern.search(content):
                self.flag(code, label, "stop" if code in {"possible-secret", "external-upload"} else "review")
        if scene:
            if re.search(r"\bwallpaperPropertyListener\b|\bdocument\.getElementById\b", content):
                self.flag("check-web-api-in-scene", label)
            for module in re.findall(r"""\bimport\s+[^;]*?\bfrom\s*['"]([^'"]+)['"]""", content):
                self.asset("scripts/jsmodules/" + module.removesuffix(".js") + ".js", label, True)
            for ref in re.findall(r"""engine\.registerAsset\s*\(\s*['"]([^'"]+)['"]""", content):
                self.asset(ref, label, True)

    def inspect_file(self, name, path, entry, scene):
        if path.suffix.lower() not in TEXT:
            return
        if path.stat().st_size > LIMIT:
            self.flag("manual-check-large-file", name)
            return
        text = path.read_text(encoding="utf-8-sig")
        if path.suffix.lower() not in JSON_EXTENSIONS:
            self.inspect_text(text, name, scene)
            return
        data = parse(text)
        if name == entry and scene:
            if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
                self.block("invalid-scene-objects", name)
            else:
                for obj in data["objects"]:
                    if isinstance(obj, dict) and isinstance(obj.get("image"), str):
                        self.asset(obj["image"], name, True)
                    if not isinstance(obj, dict):
                        self.block("invalid-layer", name)
        if scene and name.startswith("models/") and isinstance(data, dict) and "material" in data:
            self.asset(data["material"], name, True)
        if scene and name.startswith("materials/") and isinstance(data, dict):
            for render_pass in data.get("passes") or []:
                if isinstance(render_pass, dict):
                    for tex in render_pass.get("textures") or []:
                        if isinstance(tex, str) and tex and not tex.startswith("_"):
                            self.asset("materials/" + tex.removesuffix(".tex") + ".tex", name, True)
        # Scan decoded values too, so JSON escapes do not hide a URL or a script.
        self.inspect_text(json.dumps(data, ensure_ascii=False), name, False)
        stack = [data]
        while stack:
            part = stack.pop()
            if isinstance(part, list):
                stack.extend(part)
            elif isinstance(part, dict):
                stack.extend(part.values())
            elif isinstance(part, str) and len(part) > 5:
                self.inspect_text(part, name, scene)

    def run(self, root, mode, expected_id=None):
        self.inventory(root)
        project = self.files.get("project.json")
        if not project:
            self.block("missing-project")
            return
        if project.stat().st_size > LIMIT:
            self.block("project-too-large-to-inspect")
            return
        info = parse(project.read_text(encoding="utf-8-sig"))
        if not isinstance(info, dict):
            self.block("invalid-project")
            return
        self.metadata(info, mode, expected_id)
        self.controls(properties(info))
        entry = normalized(str(info.get("file", ""))).replace("\\", "/")
        for key, path in self.files.items():
            try:
                self.inspect_file(key, path, entry, str(info.get("type", "")).lower() == "scene")
            except (ValueError, OSError, TypeError, OverflowError, RecursionError):
                self.block("unreadable-or-invalid-content", key)

    def compare(self, ref):
        # Only compare counts. No transfer of labels, settings, ratings, asset names or IDs.
        src = Path(ref)
        if linked(src):
            raise ValueError()
        if src.is_dir():
            src = src / "project.json"
        if linked(src) or not src.is_file() or src.stat().st_size > LIMIT:
            raise ValueError()
        other = parse(src.read_text(encoding="utf-8-sig"))
        if not isinstance(other, dict) or not isinstance(properties(other), dict):
            raise ValueError()
        self.stats.setdefault("references", []).append(layout_stats(properties(other)))


def review(root, mode="auto", expected_id=None, references=()):
    audit = Review()
    try:
        audit.run(Path(root), mode, expected_id)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError):
        audit.block("invalid-project-or-incomplete-scan")
    for ref in references:
        try:
            audit.compare(ref)
        except (ValueError, OSError, TypeError, RecursionError):
            audit.flag("unavailable-reference", "reference")
    code = 2 if any(x[0] == "stop" for x in audit.issues) else int(bool(audit.issues))
    return {"exit": code, "mode": mode, "stats": audit.stats, "findings": sorted(audit.issues),
            "notice": CHANNEL, "policy": GUIDE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--mode", choices=["auto", "new", "update"], default="auto")
    parser.add_argument("--expected-id", help="Existing item's numeric ID, with --mode update only")
    parser.add_argument("--reference", action="append", default=[], type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.expected_id is not None and (args.mode != "update" or not re.fullmatch(r"[1-9][0-9]*", args.expected_id)):
        parser.error("--expected-id requires --mode update and a positive numeric ID")
    result = review(args.folder, args.mode, args.expected_id, args.reference)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(CHANNEL, GUIDE)
        print("Local checks only. No platform approval.", result["stats"])
        for severity, code, location in result["findings"]:
            print(severity, code, ascii(location))
        print(["No static flags", "Review needed", "Stop and verify"][result["exit"]])
    return result["exit"]


if __name__ == "__main__":
    raise SystemExit(main())

import base64
import io
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
TEXT_EXTS = {
    ".txt", ".md", ".py", ".js", ".ts", ".html", ".css", ".json",
    ".csv", ".xml", ".yml", ".yaml", ".ini", ".log", ".c", ".cpp", ".java",
}
DOC_EXTS = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls"}
MEDIA_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".mp3", ".wav", ".flac"}


def _human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} TB"


def _make_thumbnail(path: Path, max_size=(260, 170)) -> str:
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")
            img.thumbnail(max_size)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=72)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""


def _read_text_snippet(path: Path, max_chars: int = 320) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars).strip()
    except Exception:
        return ""


def _folder_preview(folder: Path) -> Dict[str, Any]:
    """Peek inside a folder to render a literal visual preview (thumbnails + child names)."""
    sub_count = 0
    file_count = 0
    thumbs: List[str] = []
    sample_names: List[str] = []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    sub_count += 1
                    if len(sample_names) < 4:
                        sample_names.append(f"📁 {entry.name}")
                elif entry.is_file(follow_symlinks=False):
                    file_count += 1
                    p = Path(entry.path)
                    if len(sample_names) < 4:
                        sample_names.append(p.name)
                    if p.suffix.lower() in IMAGE_EXTS and len(thumbs) < 4:
                        t = _make_thumbnail(p, max_size=(120, 90))
                        if t:
                            thumbs.append(t)
                if sub_count + file_count > 120:
                    break
    except (PermissionError, OSError):
        pass
    return {
        "subfolder_count": sub_count,
        "file_count": file_count,
        "thumbs": thumbs,
        "sample_names": sample_names,
    }


def list_directory_visual(folder_path: str) -> Dict[str, Any]:
    target = Path(folder_path)
    if not target.exists() or not target.is_dir():
        target = Path.home()

    # Build clickable breadcrumbs
    breadcrumbs = []
    parts = target.parts
    accum = Path(parts[0]) if parts else target
    for i, part in enumerate(parts):
        if i > 0:
            accum = accum / part
        breadcrumbs.append({"label": part, "path": str(accum)})

    folders: List[Dict[str, Any]] = []
    files: List[Dict[str, Any]] = []

    try:
        with os.scandir(target) as scan:
            entries = sorted(
                list(scan),
                key=lambda e: (
                    not e.is_dir(follow_symlinks=False),
                    e.name.lower(),
                ),
            )
    except PermissionError:
        return {"ok": False, "error": "Permission denied for this folder."}
    except OSError as exc:
        return {"ok": False, "error": f"Could not read this folder: {exc}"}

    for entry in entries[:150]:
        if entry.name.startswith("."):
            continue
        try:
            stat = entry.stat(follow_symlinks=False)
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        except OSError:
            continue

        if entry.is_dir(follow_symlinks=False):
            preview = _folder_preview(Path(entry.path))
            folders.append(
                {
                    "name": entry.name,
                    "path": entry.path,
                    "kind": "folder",
                    "modified": modified,
                    **preview,
                }
            )
        elif entry.is_file(follow_symlinks=False):
            p = Path(entry.path)
            ext = p.suffix.lower()
            category = "other"
            thumbnail = ""
            snippet = ""

            if ext in IMAGE_EXTS:
                category = "image"
                thumbnail = _make_thumbnail(p)
            elif ext in TEXT_EXTS:
                category = "text"
                snippet = _read_text_snippet(p)
            elif ext in DOC_EXTS:
                category = "document"
            elif ext in MEDIA_EXTS:
                category = "media"

            files.append(
                {
                    "name": entry.name,
                    "path": entry.path,
                    "kind": "file",
                    "ext": ext.lstrip(".").upper() or "FILE",
                    "category": category,
                    "size": _human_size(stat.st_size),
                    "modified": modified,
                    "thumbnail": thumbnail,
                    "snippet": snippet,
                }
            )

    parent = str(target.parent) if target.parent != target else None
    return {
        "ok": True,
        "current_path": str(target),
        "parent_path": parent,
        "breadcrumbs": breadcrumbs,
        "folders": folders,
        "files": files,
    }


def open_native(path_str: str) -> Dict[str, Any]:
    p = Path(path_str)
    if not p.exists():
        return {"ok": False, "error": "File or folder no longer exists."}
    try:
        if sys.platform == "win32":
            os.startfile(str(p))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

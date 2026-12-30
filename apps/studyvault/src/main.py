import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import webview

# Ensure sibling imports work in both source and PyInstaller --onefile
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from folder_browser import list_directory_visual, open_native
from pomodoro import speak_async
from vault_storage import EncryptedVault
from vision_guard import VisionGuard


def resource_path(relative_path: str) -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return str(Path(sys._MEIPASS) / relative_path)
    return str(Path(__file__).resolve().parent.parent / relative_path)


def _get_dialog_const(kind: str):
    fd = getattr(webview, "FileDialog", None)
    if fd is not None:
        return getattr(fd, kind)
    return getattr(webview, f"{kind}_DIALOG")


class StudyAPI:
    def __init__(self) -> None:
        self.vault = EncryptedVault()
        self.vision = VisionGuard()
        self._window = None

    def attach_window(self, window) -> None:
        self._window = window

    # --- Auth & Vault ---
    def auth_status(self) -> Dict[str, Any]:
        return {
            "initialized": self.vault.is_initialized(),
            "unlocked": self.vault.is_unlocked(),
            "vault_path": self.vault.get_vault_path_str(),
        }

    def setup_password(self, password: str) -> Dict[str, Any]:
        return self.vault.setup_password(password)

    def unlock(self, password: str) -> Dict[str, Any]:
        return self.vault.unlock(password)

    def lock(self) -> Dict[str, Any]:
        self.vision.stop()
        self.vault.lock()
        return {"ok": True}

    def change_password(self, old_pw: str, new_pw: str) -> Dict[str, Any]:
        return self.vault.change_password(old_pw, new_pw)

    def get_state(self) -> Dict[str, Any]:
        if not self.vault.is_unlocked():
            return {"ok": False, "error": "Locked"}
        return {
            "ok": True,
            "data": self.vault.data,
            "vault_path": self.vault.get_vault_path_str(),
        }

    # --- Subjects & Tasks ---
    def add_subject(self, name: str, color: str) -> Dict[str, Any]:
        return self.vault.add_subject(name, color)

    def delete_subject(self, subject_id: str) -> Dict[str, Any]:
        return self.vault.delete_subject(subject_id)

    def edit_subject(self, subject_id: str, name: str, color: str) -> Dict[str, Any]:
        return self.vault.edit_subject(subject_id, name, color)

    def add_task(self, subject_id: str, title: str, paired_files: List[str] = None) -> Dict[str, Any]:
        return self.vault.add_task(subject_id, title, paired_files)

    def toggle_task(self, subject_id: str, task_id: str) -> Dict[str, Any]:
        return self.vault.toggle_task(subject_id, task_id)

    def delete_task(self, subject_id: str, task_id: str) -> Dict[str, Any]:
        return self.vault.delete_task(subject_id, task_id)

    def edit_task(self, subject_id: str, task_id: str, title: str) -> Dict[str, Any]:
        return self.vault.edit_task(subject_id, task_id, title)

    def pair_file_to_task(self, subject_id: str, task_id: str, file_path: str) -> Dict[str, Any]:
        return self.vault.pair_file_to_task(subject_id, task_id, file_path)

    def unpair_file_from_task(self, subject_id: str, task_id: str, file_path: str) -> Dict[str, Any]:
        return self.vault.unpair_file_from_task(subject_id, task_id, file_path)

    # --- Visual Folder Browser & Native Pickers ---
    def browse_folder(self, folder_path: str = "") -> Dict[str, Any]:
        target = folder_path or self.vault.data["settings"]["root_folder"]
        return list_directory_visual(target)

    def pick_root_folder(self) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(_get_dialog_const("FOLDER"))
        if res and len(res) > 0:
            self.vault.set_root_folder(res[0])
            return {"ok": True, "path": res[0]}
        return {"ok": False}

    def pick_files_to_pair(self, subject_id: str, task_id: str) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            _get_dialog_const("OPEN"), allow_multiple=True
        )
        if not res:
            return {"ok": False}
        for path in res:
            self.vault.pair_file_to_task(subject_id, task_id, path)
        return {"ok": True, "added": list(res)}

    def open_path(self, path_str: str) -> Dict[str, Any]:
        return open_native(path_str)

    # --- Pomodoro & Vision ---
    def speak(self, text: str) -> Dict[str, Any]:
        if self.vault.is_unlocked() and self.vault.data["settings"].get("tts_enabled", True):
            speak_async(text)
        return {"ok": True}

    def log_focus(self, minutes: int) -> Dict[str, Any]:
        return self.vault.log_focus_session(minutes)

    def archive_and_reset(self) -> Dict[str, Any]:
        return self.vault.archive_and_reset()

    def toggle_vision(self, enable: bool) -> Dict[str, Any]:
        return self.vision.start() if enable else self.vision.stop()

    def vision_status(self) -> Dict[str, Any]:
        return self.vision.status()


def main() -> None:
    api = StudyAPI()
    ui_index = resource_path(os.path.join("ui", "index.html"))
    icon_path = resource_path(os.path.join("assets", "logo.ico"))
    window = webview.create_window(
        title="Study Progress Identifier — aphratuss",
        url=ui_index,
        js_api=api,
        width=1280,
        height=820,
        min_size=(980, 660),
        background_color="#0b1020",
    )
    api.attach_window(window)
    try:
        start_kwargs: Dict[str, Any] = {"debug": False}
        if Path(icon_path).exists():
            start_kwargs["icon"] = icon_path
        webview.start(**start_kwargs)
    finally:
        api.vision.stop()


if __name__ == "__main__":
    main()

import base64
import json
import os
import secrets
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def get_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    app_dir = Path(base) / "StudyProgressIdentifierV2"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def _default_state() -> Dict[str, Any]:
    return {
        "version": 2,
        "created_at": datetime.now().isoformat(),
        "settings": {
            "root_folder": str(Path.home() / "Documents"),
            "pomodoro_minutes": 25,
            "break_minutes": 5,
            "tts_enabled": True,
        },
        "stats": {
            "total_focus_minutes": 0,
            "sessions_completed": 0,
        },
        "subjects": [
            {
                "id": "sub_general",
                "name": "General Studies",
                "color": "#6366f1",
                "tasks": [],
            }
        ],
    }


class EncryptedVault:
    def __init__(self) -> None:
        self.vault_path = get_data_dir() / "vault.spiv"
        self._fernet: Optional[Fernet] = None
        self._salt: Optional[bytes] = None
        self.data: Optional[Dict[str, Any]] = None

    @staticmethod
    def _derive_fernet(password: str, salt: bytes) -> Fernet:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=390_000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))
        return Fernet(key)

    def is_initialized(self) -> bool:
        return self.vault_path.exists()

    def is_unlocked(self) -> bool:
        return self._fernet is not None and self.data is not None

    def get_vault_path_str(self) -> str:
        return str(self.vault_path)

    def setup_password(self, password: str) -> Dict[str, Any]:
        if self.is_initialized():
            return {"ok": False, "error": "Vault already exists. Unlock it instead."}
        if len(password) < 4:
            return {"ok": False, "error": "Password must be at least 4 characters."}
        self._salt = secrets.token_bytes(16)
        self._fernet = self._derive_fernet(password, self._salt)
        self.data = _default_state()
        self.save()
        return {"ok": True}

    def unlock(self, password: str) -> Dict[str, Any]:
        if not self.vault_path.exists():
            return {"ok": False, "error": "Vault not initialized yet."}
        try:
            envelope = json.loads(self.vault_path.read_text(encoding="utf-8"))
            salt = base64.b64decode(envelope["salt"])
            token = envelope["token"].encode("utf-8")
            fernet = self._derive_fernet(password, salt)
            raw = fernet.decrypt(token)
            self._salt = salt
            self._fernet = fernet
            self.data = json.loads(raw.decode("utf-8"))
            return {"ok": True}
        except InvalidToken:
            return {"ok": False, "error": "Incorrect password."}
        except Exception as exc:
            return {"ok": False, "error": f"Failed to open vault: {exc}"}

    def change_password(self, old_password: str, new_password: str) -> Dict[str, Any]:
        if len(new_password) < 4:
            return {"ok": False, "error": "New password must be at least 4 characters."}
        check = self.unlock(old_password)
        if not check["ok"]:
            return {"ok": False, "error": "Current password is incorrect."}
        self._salt = secrets.token_bytes(16)
        self._fernet = self._derive_fernet(new_password, self._salt)
        self.save()
        return {"ok": True}

    def lock(self) -> None:
        self._fernet = None
        self._salt = None
        self.data = None

    def save(self) -> None:
        if not self._fernet or not self._salt or self.data is None:
            raise RuntimeError("Vault is locked.")
        payload = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
        token = self._fernet.encrypt(payload).decode("utf-8")
        envelope = {
            "format": "SPIV-2",
            "salt": base64.b64encode(self._salt).decode("utf-8"),
            "token": token,
            "updated_at": datetime.now().isoformat(),
        }
        tmp_path = self.vault_path.with_suffix(".spiv.tmp")
        tmp_path.write_text(json.dumps(envelope), encoding="utf-8")
        os.replace(tmp_path, self.vault_path)

    # --- Domain Helpers ---

    def add_subject(self, name: str, color: str = "#6366f1") -> Dict[str, Any]:
        name = name.strip()
        if not name:
            return {"ok": False, "error": "Subject name cannot be empty."}
        subject = {
            "id": f"sub_{uuid.uuid4().hex[:8]}",
            "name": name,
            "color": color,
            "tasks": [],
        }
        self.data["subjects"].append(subject)
        self.save()
        return {"ok": True, "subject": subject}

    def delete_subject(self, subject_id: str) -> Dict[str, Any]:
        self.data["subjects"] = [
            s for s in self.data["subjects"] if s["id"] != subject_id
        ]
        self.save()
        return {"ok": True}

    def edit_subject(self, subject_id: str, name: str, color: str) -> Dict[str, Any]:
        if not self.is_unlocked():
            return {"ok": False, "error": "Vault is locked."}
        name = name.strip()
        if not name:
            return {"ok": False, "error": "Subject name cannot be empty."}
        color = (color or "").strip()
        if not color:
            return {"ok": False, "error": "Subject color cannot be empty."}
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                sub["name"] = name
                sub["color"] = color
                self.save()
                return {"ok": True, "subject": sub}
        return {"ok": False, "error": "Subject not found."}

    def add_task(
        self, subject_id: str, title: str, paired_files: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        title = title.strip()
        if not title:
            return {"ok": False, "error": "Task title cannot be empty."}
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                task = {
                    "id": f"tsk_{uuid.uuid4().hex[:8]}",
                    "title": title,
                    "done": False,
                    "created_at": datetime.now().isoformat(),
                    "paired_files": list(dict.fromkeys(paired_files or [])),
                }
                sub["tasks"].insert(0, task)
                self.save()
                return {"ok": True, "task": task}
        return {"ok": False, "error": "Subject not found."}

    def toggle_task(self, subject_id: str, task_id: str) -> Dict[str, Any]:
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                for task in sub["tasks"]:
                    if task["id"] == task_id:
                        task["done"] = not task["done"]
                        self.save()
                        return {"ok": True, "done": task["done"]}
        return {"ok": False, "error": "Task not found."}

    def delete_task(self, subject_id: str, task_id: str) -> Dict[str, Any]:
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                sub["tasks"] = [t for t in sub["tasks"] if t["id"] != task_id]
                self.save()
                return {"ok": True}
        return {"ok": False, "error": "Subject not found."}

    def edit_task(self, subject_id: str, task_id: str, title: str) -> Dict[str, Any]:
        if not self.is_unlocked():
            return {"ok": False, "error": "Vault is locked."}
        title = title.strip()
        if not title:
            return {"ok": False, "error": "Task title cannot be empty."}
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                for task in sub["tasks"]:
                    if task["id"] == task_id:
                        task["title"] = title
                        self.save()
                        return {"ok": True, "task": task}
                return {"ok": False, "error": "Task not found."}
        return {"ok": False, "error": "Subject not found."}

    def pair_file_to_task(
        self, subject_id: str, task_id: str, file_path: str
    ) -> Dict[str, Any]:
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                for task in sub["tasks"]:
                    if task["id"] == task_id:
                        if file_path not in task["paired_files"]:
                            task["paired_files"].append(file_path)
                            self.save()
                        return {"ok": True, "paired_files": task["paired_files"]}
        return {"ok": False, "error": "Task not found."}

    def unpair_file_from_task(
        self, subject_id: str, task_id: str, file_path: str
    ) -> Dict[str, Any]:
        for sub in self.data["subjects"]:
            if sub["id"] == subject_id:
                for task in sub["tasks"]:
                    if task["id"] == task_id:
                        task["paired_files"] = [
                            p for p in task["paired_files"] if p != file_path
                        ]
                        self.save()
                        return {"ok": True}
        return {"ok": False, "error": "Task not found."}

    def set_root_folder(self, folder_path: str) -> Dict[str, Any]:
        self.data["settings"]["root_folder"] = folder_path
        self.save()
        return {"ok": True}

    def log_focus_session(self, minutes: int) -> Dict[str, Any]:
        self.data["stats"]["total_focus_minutes"] += int(minutes)
        self.data["stats"]["sessions_completed"] += 1
        self.save()
        return {"ok": True, "stats": self.data["stats"]}

    def archive_and_reset(self) -> Dict[str, Any]:
        """Archive the current encrypted vault, then reset active data to clean defaults.

        The archive is a byte-for-byte copy of the encrypted vault envelope in
        ``<vault dir>/archives/``. The master password is unchanged, so both the
        archived vault and the freshly reset vault remain unlockable with it.
        """
        if not self.is_unlocked():
            return {"ok": False, "error": "Vault is locked."}
        if not self.vault_path.exists():
            return {"ok": False, "error": "Vault file not found."}

        archive_dir = self.vault_path.parent / "archives"
        try:
            archive_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_path = archive_dir / f"vault_archive_{stamp}.spiv"
            suffix = 2
            while archive_path.exists():
                archive_path = archive_dir / f"vault_archive_{stamp}_{suffix}.spiv"
                suffix += 1
            shutil.copy2(self.vault_path, archive_path)
        except OSError as exc:
            return {"ok": False, "error": f"Could not archive current vault: {exc}"}

        old_data = self.data
        self.data = _default_state()
        try:
            self.save()
        except Exception as exc:
            self.data = old_data
            return {"ok": False, "error": f"Archived, but could not reset the vault: {exc}"}
        return {"ok": True, "archive_path": str(archive_path)}

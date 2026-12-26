import os
import json
import shutil
import time
import secrets
import threading
from typing import Dict, List, Optional
import config

PARTY_REQUESTS_FILE = os.path.join(config.app_data_dir, 'party_requests_history.json')
PARTY_CACHE_DIR = os.path.join(config.HLS_TEMP_DIR, 'party_cache')


class PartyModeManager:
    def __init__(self):
        self._lock = threading.RLock()
        self.active: bool = False
        self.code: str = ""
        self.created_at: float = 0.0
        self.queue: List[dict] = []
        self.history: List[dict] = []
        self.guests: Dict[str, dict] = {}  # ip/id -> { name, last_seen, count }
        self.sync_cursor: int = 0
        self.limit_per_guest: int = 10
        self.host_sid: str = ""
        self.host_name: str = ""
        self.external_requests: List[dict] = []
        self._load_external_requests()

    def _load_external_requests(self):
        if not os.path.exists(PARTY_REQUESTS_FILE):
            return
        try:
            with open(PARTY_REQUESTS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, list):
                self.external_requests = [x for x in data if isinstance(x, dict)][:200]
        except Exception:
            self.external_requests = []

    def _save_external_requests(self):
        try:
            os.makedirs(os.path.dirname(PARTY_REQUESTS_FILE), exist_ok=True)
            with open(PARTY_REQUESTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.external_requests[:200], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def cleanup_party_cache(self):
        if os.path.exists(PARTY_CACHE_DIR):
            shutil.rmtree(PARTY_CACHE_DIR, ignore_errors=True)

    def toggle(
        self,
        enable: Optional[bool] = None,
        limit_per_guest: int = 10,
        host_sid: Optional[str] = None,
        host_name: Optional[str] = None,
    ) -> dict:
        with self._lock:
            if enable is None:
                self.active = not self.active
            else:
                self.active = bool(enable)

            if self.active:
                if not self.code:
                    self.code = secrets.token_hex(3).upper()  # 6-char hex like 4A9B2C
                self.created_at = time.time()
                self.limit_per_guest = max(1, min(50, int(limit_per_guest)))
                if host_sid is not None:
                    self.host_sid = str(host_sid).strip()
                    self.host_name = str(host_name or "").strip()
            else:
                self.host_sid = ""
                self.host_name = ""
                self.cleanup_party_cache()

            self.sync_cursor += 1
            return self.get_status()

    def set_host(self, host_sid: str, host_name: str = "") -> dict:
        with self._lock:
            self.host_sid = str(host_sid or "").strip()
            self.host_name = str(host_name or "").strip()
            self.sync_cursor += 1
            return self.get_status()

    def get_status(self) -> dict:
        with self._lock:
            # Active queue items (not consumed)
            pending_queue = [q for q in self.queue if not q.get('consumed')]
            # Sort pending by votes desc, then added_at asc
            pending_queue.sort(key=lambda x: (-x.get('votes', 1), x.get('added_at', 0)))
            safe_queue = []
            for it in pending_queue:
                d = dict(it)
                d['voters'] = list(it.get('voters', set()))
                safe_queue.append(d)
            return {
                "active": self.active,
                "code": self.code,
                "limit_per_guest": self.limit_per_guest,
                "guest_count": len(self.guests),
                "queue_count": len(safe_queue),
                "queue": safe_queue,
                "sync_cursor": self.sync_cursor,
                "host_sid": self.host_sid,
                "host_name": self.host_name,
            }

    def add_to_queue(self, track_info: dict, guest_name: str, guest_id: str) -> dict:
        with self._lock:
            if not self.active:
                return {"ok": False, "error": "El Modo Fiesta está desactivado."}

            guest_name = (guest_name or "Invitado").strip()[:30]
            if not guest_id:
                guest_id = guest_name

            # Check guest quota
            guest_stat = self.guests.setdefault(guest_id, {"name": guest_name, "count": 0, "last_seen": time.time()})
            guest_stat["name"] = guest_name
            guest_stat["last_seen"] = time.time()

            # Count unconsumed tracks by this guest
            unconsumed_by_guest = sum(1 for q in self.queue if not q.get('consumed') and q.get('guest_id') == guest_id)
            if unconsumed_by_guest >= self.limit_per_guest:
                return {
                    "ok": False,
                    "error": f"Llegaste al límite de {self.limit_per_guest} canciones en fila. Espera a que suenen algunas."
                }

            # Avoid immediate duplicate in active queue
            for q in self.queue:
                if not q.get('consumed') and q.get('path') == track_info.get('path'):
                    # Auto upvote instead!
                    if guest_id not in q.get('voters', set()):
                        q.setdefault('voters', set()).add(guest_id)
                        q['votes'] = len(q['voters'])
                        self.sync_cursor += 1
                        return {
                            "ok": True,
                            "upvoted": True,
                            "message": f"'{track_info.get('title')}' ya estaba en la fila. ¡Le sumamos tu voto 🔥!",
                            "votes": q['votes']
                        }
                    return {
                        "ok": False,
                        "error": "Esta canción ya está en la fila y ya votaste por ella."
                    }

            item_id = f"party_{int(time.time() * 1000)}_{secrets.token_hex(2)}"
            item = {
                "id": item_id,
                "path": track_info.get('path'),
                "title": track_info.get('title') or "Canción",
                "artist": track_info.get('artist') or "Desconocido",
                "album": track_info.get('album') or "",
                "duration": track_info.get('duration') or "",
                "duration_sec": track_info.get('duration_sec') or 0,
                "cover": track_info.get('cover') or "",
                "guest_name": guest_name,
                "guest_id": guest_id,
                "source": track_info.get('source') or 'local',
                "yt_id": track_info.get('yt_id') or '',
                "source_url": track_info.get('source_url') or '',
                "stream_url": track_info.get('stream_url') or '',
                "status": track_info.get('status') or 'ready',
                "votes": 1,
                "voters": {guest_id},
                "added_at": time.time(),
                "consumed": False
            }

            self.queue.append(item)
            guest_stat["count"] += 1
            self.sync_cursor += 1

            # Prepare json-safe item
            safe_item = dict(item)
            safe_item['voters'] = list(item['voters'])
            return {"ok": True, "item": safe_item}

    def vote_track(self, item_id: str, guest_id: str) -> dict:
        with self._lock:
            if not self.active:
                return {"ok": False, "error": "El Modo Fiesta está desactivado."}

            for q in self.queue:
                if q.get('id') == item_id and not q.get('consumed'):
                    voters = q.setdefault('voters', set())
                    if guest_id in voters:
                        # Toggle vote off
                        voters.remove(guest_id)
                        q['votes'] = max(1, len(voters))
                        self.sync_cursor += 1
                        return {"ok": True, "voted": False, "votes": q['votes']}
                    else:
                        voters.add(guest_id)
                        q['votes'] = len(voters)
                        self.sync_cursor += 1
                        return {"ok": True, "voted": True, "votes": q['votes']}

            return {"ok": False, "error": "Canción no encontrada en la fila."}

    def get_host_sync(self, last_cursor: int) -> dict:
        with self._lock:
            pending_queue = [q for q in self.queue if not q.get('consumed')]
            pending_queue.sort(key=lambda x: (-x.get('votes', 1), x.get('added_at', 0)))

            # Convert sets to lists
            safe_queue = []
            for it in pending_queue:
                d = dict(it)
                d['voters'] = list(it.get('voters', set()))
                safe_queue.append(d)

            has_changes = self.sync_cursor != last_cursor
            return {
                "active": self.active,
                "code": self.code,
                "has_changes": has_changes,
                "sync_cursor": self.sync_cursor,
                "queue": safe_queue,
                "guest_count": len(self.guests),
                "host_sid": self.host_sid,
                "host_name": self.host_name,
            }

    def mark_consumed(self, item_id: str) -> bool:
        with self._lock:
            for q in self.queue:
                if q.get('id') == item_id:
                    q['consumed'] = True
                    self.history.append(dict(q))
                    self.sync_cursor += 1
                    return True
            return False

    def clear_queue(self):
        with self._lock:
            for q in self.queue:
                q['consumed'] = True
            self.sync_cursor += 1

    def set_item_status(self, item_id: str, status: str, stream_url: str = '', error: str = '') -> bool:
        with self._lock:
            for q in self.queue:
                if q.get('id') == item_id:
                    q['status'] = status
                    if stream_url:
                        q['stream_url'] = stream_url
                    if error:
                        q['error'] = error
                    self.sync_cursor += 1
                    return True
            return False

    def record_external_request(self, entry: dict) -> dict:
        with self._lock:
            self._load_external_requests()
            yt_id = (entry.get('yt_id') or '').strip()
            src_url = (entry.get('source_url') or '').strip()
            now_ts = time.time()
            existing = None
            for item in self.external_requests:
                if yt_id and item.get('yt_id') == yt_id:
                    existing = item
                    break
                if src_url and item.get('source_url') == src_url:
                    existing = item
                    break
            if existing is not None:
                existing['request_count'] = int(existing.get('request_count') or 1) + 1
                existing['last_requested_at'] = now_ts
                if entry.get('guest_name'):
                    existing['guest_name'] = entry['guest_name']
                if entry.get('cover'):
                    existing['cover'] = entry['cover']
                self.external_requests.remove(existing)
                self.external_requests.insert(0, existing)
                self._save_external_requests()
                return dict(existing)

            rec_id = f"req_{int(now_ts * 1000)}_{secrets.token_hex(2)}"
            rec = {
                "id": rec_id,
                "title": (entry.get('title') or 'Canción').strip(),
                "artist": (entry.get('artist') or 'Desconocido').strip(),
                "duration": entry.get('duration') or '',
                "duration_sec": int(entry.get('duration_sec') or 0),
                "cover": entry.get('cover') or '',
                "source": entry.get('source') or 'youtube',
                "yt_id": yt_id,
                "source_url": src_url or (f"https://www.youtube.com/watch?v={yt_id}" if yt_id else ''),
                "guest_name": (entry.get('guest_name') or 'Invitado').strip()[:30],
                "requested_at": now_ts,
                "last_requested_at": now_ts,
                "request_count": 1,
                "downloaded": False,
            }
            self.external_requests.insert(0, rec)
            self.external_requests = self.external_requests[:200]
            self._save_external_requests()
            return dict(rec)

    def get_external_requests(self) -> List[dict]:
        with self._lock:
            self._load_external_requests()
            return [dict(it) for it in self.external_requests]

    def dismiss_external_request(self, req_id: str = '', clear_all: bool = False) -> dict:
        with self._lock:
            self._load_external_requests()
            if clear_all:
                self.external_requests = []
            elif req_id:
                self.external_requests = [r for r in self.external_requests if r.get('id') != req_id]
            self._save_external_requests()
            return {"ok": True, "count": len(self.external_requests)}

    def mark_external_downloaded(self, req_id: str) -> bool:
        with self._lock:
            self._load_external_requests()
            for r in self.external_requests:
                if r.get('id') == req_id:
                    r['downloaded'] = True
                    self._save_external_requests()
                    return True
            return False

party_manager = PartyModeManager()

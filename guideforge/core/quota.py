import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from guideforge.config import Config
from guideforge.db.repo import transaction
from guideforge.errors import QuotaExceeded

class Quota:
    def __init__(self, db: sqlite3.Connection, config: Config) -> None:
        self.db, self.config = db, config

    def check_and_increment(self, kind: str) -> None:
        limits = {"upload":self.config.limits.max_uploads_per_day,"llm_call": self.config.limits.max_llm_calls_per_day, "video": self.config.limits.max_videos_per_day, "image_call": self.config.limits.max_images_per_day}
        if kind not in limits:
            raise ValueError(f"Unknown quota kind: {kind}")
        day = datetime.now(ZoneInfo(self.config.app.timezone)).date().isoformat()
        with transaction(self.db):
            row = self.db.execute("SELECT count FROM usage WHERE day=? AND kind=?", (day,kind)).fetchone()
            count = row[0] if row else 0
            if count >= limits[kind]:
                raise QuotaExceeded(f"Daily {kind} quota exceeded ({count}/{limits[kind]}) for {day} in {self.config.app.timezone}")
            self.db.execute("INSERT INTO usage(day,kind,count) VALUES (?,?,1) ON CONFLICT(day,kind) DO UPDATE SET count=count+1", (day,kind))

        from guideforge.activity import current,emit
        runtime=current()
        if runtime:emit(runtime.job_id,'quota',data={'what':{'video':'Videos','llm_call':'Codex calls','image_call':'Images','upload':'Uploads'}[kind],'used':count+1,'limit':limits[kind]})

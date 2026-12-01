"""模型注册：导入所有模型，确保 create_all 能发现它们。"""
from backend.models.job import Job
from backend.models.event import Event
from backend.models.source import Source
from backend.models.user_profile import UserProfile

__all__ = ["Job", "Event", "Source", "UserProfile"]

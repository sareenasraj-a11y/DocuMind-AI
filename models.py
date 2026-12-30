
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from datetime import datetime

from database import Base


class DocumentRecord(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), unique=True, nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(50))
    upload_date = Column(DateTime, default=datetime.utcnow)

class TaskHistoryRecord(Base):
    __tablename__ = "task_history"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(100), unique=True, nullable=False)
    task_type = Column(String(100), nullable=False)
    filename = Column(String(255))
    status = Column(String(50), default="Completed")
    timestamp = Column(DateTime, default=datetime.utcnow)


class NotificationRecord(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    notification_id = Column(String(100), unique=True, nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(String(2000), nullable=False)
    type = Column(String(50), default="Info")
    timestamp = Column(DateTime, default=datetime.utcnow)
    read = Column(Boolean, default=False)

from sqlalchemy import Column, Integer, String, DateTime, func
from database import Base

class URL(Base):
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, index=True)
    original_url = Column(String(2048), nullable=False)
    short_key = Column(String(10), unique=True, index=True)
    created_at = Column(DateTime, default=func.now())
    clicks = Column(Integer, default=0)
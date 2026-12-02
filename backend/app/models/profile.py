from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(50))
    height_cm: Mapped[int] = mapped_column(Integer)
    weight_kg: Mapped[float] = mapped_column(Numeric(5, 2))
    goal: Mapped[str] = mapped_column(String(50))
    allergies: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    activity_level: Mapped[str | None] = mapped_column(String(50))
    allergy_condition_codes: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    disliked_ingredients: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    medical_notes: Mapped[str | None] = mapped_column(Text)
    hometown_code: Mapped[str | None] = mapped_column(String(32))
    hometown_name: Mapped[str | None] = mapped_column(String(255))
    preferences: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    completion_status: Mapped[str] = mapped_column(String(20), default="draft")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped["User | None"] = relationship(back_populates="profiles")
    smoothie_plans: Mapped[list["SmoothiePlan"]] = relationship(back_populates="profile")

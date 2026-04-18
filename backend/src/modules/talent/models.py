"""Talent module models."""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, JSON, Boolean, Enum
import enum
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class JobStatus(str, enum.Enum):
    """Job status enum."""
    DRAFT = "draft"
    OPEN = "open"
    IN_REVIEW = "in_review"
    CLOSED = "closed"
    FILLED = "filled"


class CandidateStatus(str, enum.Enum):
    """Candidate status enum."""
    NEW = "new"
    SCREENING = "screening"
    INTERVIEWED = "interviewed"
    OFFERED = "offered"
    HIRED = "hired"
    REJECTED = "rejected"


class Job(Base, TimestampMixin, TenantMixin):
    """Job listing."""

    __tablename__ = "jobs"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    title = Column(String, index=True)
    description = Column(String)
    department = Column(String)
    location = Column(String)
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    status = Column(String, default="draft")
    posted_by = Column(String, ForeignKey("users.id"))
    posted_at = Column(DateTime, nullable=True)
    requirements = Column(JSON)  # List of required skills
    responsibilities = Column(JSON)


class Candidate(Base, TimestampMixin, TenantMixin):
    """Job candidate."""

    __tablename__ = "candidates"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    first_name = Column(String)
    last_name = Column(String)
    email = Column(String, unique=True)
    phone = Column(String, nullable=True)
    resume_url = Column(String, nullable=True)
    status = Column(String, default="new")
    job_id = Column(String, ForeignKey("jobs.id"), nullable=True)
    applied_at = Column(DateTime, default=datetime.utcnow)
    screening_score = Column(Float, nullable=True)
    skills = Column(JSON)
    experience_years = Column(Integer, nullable=True)


class Interview(Base, TimestampMixin, TenantMixin):
    """Interview record."""

    __tablename__ = "interviews"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    candidate_id = Column(String, ForeignKey("candidates.id"))
    interviewer_id = Column(String, ForeignKey("users.id"))
    scheduled_at = Column(DateTime)
    completed_at = Column(DateTime, nullable=True)
    feedback = Column(String, nullable=True)
    rating = Column(Float, nullable=True)
    status = Column(String)  # scheduled, completed, cancelled


class Employee(Base, TimestampMixin, TenantMixin):
    """Employee record."""

    __tablename__ = "employees"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), unique=True)
    first_name = Column(String)
    last_name = Column(String)
    email = Column(String, unique=True)
    department = Column(String)
    job_title = Column(String)
    manager_id = Column(String, ForeignKey("employees.id"), nullable=True)
    hire_date = Column(DateTime)
    salary = Column(Float, nullable=True)
    employment_status = Column(String)  # active, inactive, terminated
    extra_metadata = Column("metadata", JSON, nullable=True)

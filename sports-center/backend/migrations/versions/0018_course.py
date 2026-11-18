"""course、course_session：團體課程與場次（Story 8.1）

Revision ID: 0018
Revises: 0017
Create Date: 2026-11-18
"""
from alembic import op
import sqlalchemy as sa

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("coach_id", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=False),
        sa.Column("classroom_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("seat_limit", sa.Integer, nullable=False),
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("seat_limit >= 1", name="ck_course_seat_limit"),
        sa.CheckConstraint("price >= 1", name="ck_course_price"),
        sa.CheckConstraint("status IN ('active','inactive')", name="ck_course_status"),
    )
    op.create_table(
        "course_session",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("course_id", sa.BigInteger, sa.ForeignKey("course.id"), nullable=False),
        sa.Column("classroom_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("coach_id", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=False),
        sa.Column("session_date", sa.Date, nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("end_at > start_at", name="ck_course_session_time_order"),
        sa.CheckConstraint("status IN ('open','cancelled')", name="ck_course_session_status"),
        sa.CheckConstraint(
            "session_date = (start_at AT TIME ZONE 'Asia/Taipei')::date", name="ck_course_session_date"
        ),
    )
    # 同教室、同教練在開課（open）場次的時段不可重疊；停課後釋出時段
    op.execute(
        "ALTER TABLE course_session ADD CONSTRAINT ex_course_session_classroom "
        "EXCLUDE USING gist (classroom_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        "WHERE (status = 'open')"
    )
    op.execute(
        "ALTER TABLE course_session ADD CONSTRAINT ex_course_session_coach "
        "EXCLUDE USING gist (coach_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        "WHERE (status = 'open')"
    )
    op.create_index("ix_course_session_course_start", "course_session", ["course_id", "start_at"])
    op.create_index("ix_course_status", "course", ["status"])


def downgrade() -> None:
    op.drop_table("course_session")
    op.drop_table("course")

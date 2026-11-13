"""基線：btree_gist extension、rule_parameter 與預設規則參數

Revision ID: 0001
Revises:
Create Date: 2026-11-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# (param_key, param_value, value_type, description)
DEFAULTS = [
    ("reservation_window_days", "14", "int", "預約窗口（天）：最多可預約幾天後的場地"),
    ("reservation_daily_cap_hours", "2", "int", "每日預約上限（小時）：同會員同使用日同場地類型"),
    ("payment_deadline_hours", "24", "int", "繳費期限（小時）：場地預約與候補遞補共用"),
    ("checkin_window_minutes", "15", "int", "點交前後可點交的分鐘數"),
    ("punch_card_fee_rate", "0.10", "decimal", "計次卡退費手續費比例（0 到 1）"),
    ("suspension_threshold", "3", "int", "停權門檻（違規點數）"),
    ("suspension_days", "30", "int", "停權天數"),
    ("reservation_cancel_refund_days_before", "1", "int", "場地預約取消全額退費：使用日前幾天"),
    ("session_cancel_refund_hours_before", "24", "int", "課程取消全額退費：開始前幾小時"),
    ("waitlist_cutoff_hours", "2", "int", "候補截止：課程開始前幾小時"),
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    table = op.create_table(
        "rule_parameter",
        sa.Column("param_key", sa.String(60), primary_key=True),
        sa.Column("param_value", sa.Text, nullable=False),
        sa.Column("value_type", sa.String(10), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.CheckConstraint("value_type IN ('int','decimal','text')", name="ck_rule_parameter_value_type"),
    )
    op.bulk_insert(
        table,
        [
            {"param_key": k, "param_value": v, "value_type": t, "description": d}
            for k, v, t, d in DEFAULTS
        ],
    )


def downgrade() -> None:
    op.drop_table("rule_parameter")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")

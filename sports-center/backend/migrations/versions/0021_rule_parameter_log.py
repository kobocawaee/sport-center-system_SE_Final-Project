"""rule_parameter_log：規則參數異動紀錄（Story 9.2，NFR-9）

只能新增：trigger 拒絕 UPDATE／DELETE（TRUNCATE 不經 row trigger，測試清表不受影響）。

Revision ID: 0021
Revises: 0020
Create Date: 2026-11-20
"""
from alembic import op
import sqlalchemy as sa

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rule_parameter_log",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("param_key", sa.String(60), sa.ForeignKey("rule_parameter.param_key"), nullable=False),
        sa.Column("old_value", sa.Text, nullable=False),
        sa.Column("new_value", sa.Text, nullable=False),
        sa.Column("changed_by", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rule_parameter_log_key_changed", "rule_parameter_log", ["param_key", "changed_at"])
    op.execute(
        """
        CREATE FUNCTION rule_parameter_log_reject_modify() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'rule_parameter_log is append-only: % rejected', TG_OP;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER rule_parameter_log_no_update_delete BEFORE UPDATE OR DELETE ON rule_parameter_log "
        "FOR EACH ROW EXECUTE FUNCTION rule_parameter_log_reject_modify()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS rule_parameter_log_no_update_delete ON rule_parameter_log")
    op.drop_table("rule_parameter_log")
    op.execute("DROP FUNCTION IF EXISTS rule_parameter_log_reject_modify()")

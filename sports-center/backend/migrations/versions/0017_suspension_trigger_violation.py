"""suspension.trigger_violation_id：記錄觸發停權的違規（Story 7.3）。

點數與「造成停權的違規」改以違規 id 判斷，不再用 created_at（同一次排程多筆違規時間相同）。
回填：7.2 保證「觸發的違規」與停權在同一交易建立，兩者 created_at 相同（同為 uow.now）。7.3 以前沒有撤銷
功能，舊違規都是未撤銷的。所以：
  候選＝該會員 created_at 等於這筆停權 created_at 的違規；
  在候選中依 id 由小到大，取第一筆使「該會員在上一次停權 trigger_violation_id 之後、id ≤ 它的違規筆數」
  達到回填當下 rule_parameter 的 suspension_threshold 者（停權前點數已足夠時，就是候選的第一筆）。
同一會員有多次停權時，依停權順序（suspension.id）逐一回填。不能只用「上一次觸發之後的第 N 筆」：停權中
再被記的違規不觸發停權（期滿後下一次記點才判斷），那些違規也在 id 序列中，第 N 筆會落在它們身上；
也不能只用 created_at ≤ 停權時間的最大 id：同一次排程的多筆違規 created_at 相同，會選到觸發之後的同刻違規。
退路：找不到符合者（例如測試時改過門檻、停權與違規的 created_at 被手動改過、門檻不是正整數）時，退回
「該會員 created_at ≤ 停權 created_at 的最大違規 id」。仍找不到者直接中止，不刪資料。

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("suspension", sa.Column("trigger_violation_id", sa.BigInteger, nullable=True))
    bind = op.get_bind()
    raw = bind.execute(sa.text("SELECT param_value FROM rule_parameter WHERE param_key = 'suspension_threshold'")).scalar()
    try:
        threshold = int(raw) if raw is not None else 0
    except ValueError:
        threshold = 0
    prev: dict[int, int] = {}  # member_id -> 上一次停權已回填的 trigger_violation_id
    for sid, member_id, created_at in bind.execute(
        sa.text("SELECT id, member_id, created_at FROM suspension ORDER BY member_id, id")
    ).all():
        trigger = None
        if threshold >= 1:
            trigger = bind.execute(
                sa.text(
                    "SELECT v.id FROM violation v WHERE v.member_id = :m AND v.created_at = :at AND "
                    "(SELECT count(*) FROM violation w WHERE w.member_id = :m AND w.id > :p AND w.id <= v.id) >= :n "
                    "ORDER BY v.id LIMIT 1"
                ),
                {"m": member_id, "at": created_at, "p": prev.get(member_id, 0), "n": threshold},
            ).scalar()
        if trigger is None:  # 退路：created_at ≤ 停權時間的最大 id
            trigger = bind.execute(
                sa.text("SELECT max(id) FROM violation WHERE member_id = :m AND created_at <= :at"),
                {"m": member_id, "at": created_at},
            ).scalar()
        if trigger is not None:
            bind.execute(sa.text("UPDATE suspension SET trigger_violation_id = :t WHERE id = :s"), {"t": trigger, "s": sid})
            prev[member_id] = trigger
    orphan = bind.execute(sa.text("SELECT count(*) FROM suspension WHERE trigger_violation_id IS NULL")).scalar_one()
    if orphan:
        raise RuntimeError(f"有 {orphan} 筆停權找不到可回填的觸發違規，請先人工處理再升級（不自動刪除資料）")
    op.alter_column("suspension", "trigger_violation_id", nullable=False)
    op.create_foreign_key(
        "fk_suspension_trigger_violation", "suspension", "violation", ["trigger_violation_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_suspension_trigger_violation", "suspension", type_="foreignkey")
    op.drop_column("suspension", "trigger_violation_id")

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("ticker", sa.String(), nullable=False, index=True),
        sa.Column("action", sa.Enum("BUY", "SELL", "ACCUMULATE", "REDUCE", "NO_SIGNAL", name="signal_action"), nullable=False),
        sa.Column("conviction", sa.Integer(), nullable=False),
        sa.Column("p_win", sa.Float(), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("stop_price", sa.Float(), nullable=False),
        sa.Column("target_price", sa.Float(), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("position_size_inr", sa.Float(), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("data_sources", sa.JSON(), nullable=False),
        sa.Column("news_file", sa.String(), nullable=True),
        sa.Column("md_path", sa.String(), nullable=True),
        sa.Column("status", sa.Enum("OPEN", "HIT_TARGET", "HIT_STOP", "EXPIRED", "INVALID", name="signal_status"), nullable=False),
    )
    op.create_table(
        "outcomes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("signal_id", sa.Integer(), sa.ForeignKey("signals.id"), nullable=False, index=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=False),
        sa.Column("resolution", sa.Enum("HIT_TARGET", "HIT_STOP", "EXPIRED", name="resolution"), nullable=False),
        sa.Column("exit_price", sa.Float(), nullable=False),
        sa.Column("pnl_pct", sa.Float(), nullable=False),
        sa.Column("pnl_inr", sa.Float(), nullable=False),
        sa.Column("days_held", sa.Integer(), nullable=False),
    )
    op.create_table(
        "daily_scores",
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("n_open", sa.Integer(), nullable=False),
        sa.Column("n_resolved", sa.Integer(), nullable=False),
        sa.Column("hit_rate", sa.Float(), nullable=False),
        sa.Column("avg_pnl_pct", sa.Float(), nullable=False),
        sa.Column("total_pnl_inr", sa.Float(), nullable=False),
        sa.Column("brier", sa.Float(), nullable=True),
        sa.Column("ev_per_signal_inr", sa.Float(), nullable=False),
    )
    op.create_table(
        "query_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("route", sa.String(), nullable=True),
        sa.Column("tool_calls", sa.JSON(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
    )
    op.create_table(
        "fetched_urls",
        sa.Column("url_hash", sa.String(), primary_key=True),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("fetched_urls")
    op.drop_table("query_log")
    op.drop_table("daily_scores")
    op.drop_table("outcomes")
    op.drop_table("signals")
    sa.Enum(name="resolution").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="signal_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="signal_action").drop(op.get_bind(), checkfirst=True)

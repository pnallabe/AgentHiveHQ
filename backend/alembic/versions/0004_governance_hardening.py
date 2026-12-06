"""Governance hardening: DB hash-chain, overrides, model registry, webhooks.

Revision: 0004_governance_hardening
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("decisions", sa.Column("input_payload_hash", sa.String(64), nullable=True))
    op.add_column("decisions", sa.Column("prev_hash", sa.String(64), nullable=True))
    op.add_column("decisions", sa.Column("record_hash", sa.String(64), nullable=True))
    op.create_index("ix_decisions_input_payload_hash", "decisions", ["input_payload_hash"])
    op.create_index("ix_decisions_record_hash", "decisions", ["record_hash"])

    op.create_table(
        "decision_overrides",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision_id", sa.String(36), sa.ForeignKey("decisions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_uid", sa.String(128), nullable=False),
        sa.Column("actor_email", sa.String(256), nullable=True),
        sa.Column("original_decision", sa.String(16), nullable=False),
        sa.Column("override_decision", sa.String(16), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
    )
    op.create_index("ix_decision_overrides_decision_id", "decision_overrides", ["decision_id"])
    op.create_index("ix_decision_overrides_tenant_id", "decision_overrides", ["tenant_id"])

    op.create_table(
        "model_registry",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_name", sa.String(128), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("artifact_hash", sa.String(64), nullable=False),
        sa.Column("framework", sa.String(64), nullable=False),
        sa.Column("auc_roc", sa.Numeric(5, 4), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_model_registry_model_name", "model_registry", ["model_name"])
    op.create_index("ix_model_registry_status", "model_registry", ["status"])

    op.create_table(
        "tenant_webhooks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.String(512), nullable=False),
        sa.Column("secret", sa.String(128), nullable=False),
        sa.Column("events", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status_code", sa.Integer(), nullable=True),
    )
    op.create_index("ix_tenant_webhooks_tenant_id", "tenant_webhooks", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("tenant_webhooks")
    op.drop_table("model_registry")
    op.drop_table("decision_overrides")
    op.drop_index("ix_decisions_record_hash", "decisions")
    op.drop_index("ix_decisions_input_payload_hash", "decisions")
    op.drop_column("decisions", "record_hash")
    op.drop_column("decisions", "prev_hash")
    op.drop_column("decisions", "input_payload_hash")

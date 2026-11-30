"""Initial relational schema for patients, observations, conditions, and escalations.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-30 14:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create patients table
    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "fhir_id",
            sa.String(length=128),
            nullable=False,
            comment="External FHIR patient resource ID",
        ),
        sa.Column("first_name", sa.String(length=128), nullable=True),
        sa.Column("last_name", sa.String(length=128), nullable=True),
        sa.Column("gender", sa.String(length=32), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("contact_phone", sa.String(length=64), nullable=True),
        sa.Column("contact_email", sa.String(length=128), nullable=True),
        sa.Column(
            "resource_metadata", sa.JSON(), nullable=True, comment="Raw FHIR resource metadata"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_patients_fhir_id"), "patients", ["fhir_id"], unique=True)

    # 2. Create observations table
    op.create_table(
        "observations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column(
            "fhir_id",
            sa.String(length=128),
            nullable=False,
            comment="External FHIR observation resource ID",
        ),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("value_numeric", sa.Float(), nullable=True),
        sa.Column("value_string", sa.String(length=255), nullable=True),
        sa.Column("systolic", sa.Float(), nullable=True),
        sa.Column("diastolic", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=True),
        sa.Column("effective_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("resource_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_observations_category"), "observations", ["category"], unique=False)
    op.create_index(op.f("ix_observations_code"), "observations", ["code"], unique=False)
    op.create_index(
        op.f("ix_observations_effective_datetime"),
        "observations",
        ["effective_datetime"],
        unique=False,
    )
    op.create_index(op.f("ix_observations_fhir_id"), "observations", ["fhir_id"], unique=True)
    op.create_index(
        op.f("ix_observations_patient_id"), "observations", ["patient_id"], unique=False
    )
    op.create_index(
        "ix_observations_patient_code_date",
        "observations",
        ["patient_id", "code", "effective_datetime"],
        unique=False,
    )

    # 3. Create conditions table
    op.create_table(
        "conditions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column(
            "fhir_id",
            sa.String(length=128),
            nullable=False,
            comment="External FHIR condition resource ID",
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("clinical_status", sa.String(length=64), nullable=True),
        sa.Column("verification_status", sa.String(length=64), nullable=True),
        sa.Column("onset_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_date", sa.Date(), nullable=True),
        sa.Column("resource_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_conditions_clinical_status"), "conditions", ["clinical_status"], unique=False
    )
    op.create_index(op.f("ix_conditions_code"), "conditions", ["code"], unique=False)
    op.create_index(op.f("ix_conditions_fhir_id"), "conditions", ["fhir_id"], unique=True)
    op.create_index(op.f("ix_conditions_patient_id"), "conditions", ["patient_id"], unique=False)
    op.create_index(
        "ix_conditions_patient_status",
        "conditions",
        ["patient_id", "clinical_status"],
        unique=False,
    )

    # 4. Create escalations table
    op.create_table(
        "escalations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=True),
        sa.Column("patient_fhir_id", sa.String(length=128), nullable=True),
        sa.Column("message_reference", sa.String(length=255), nullable=True),
        sa.Column("message_content", sa.Text(), nullable=True),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_name", sa.String(length=255), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_escalations_escalated_at"), "escalations", ["escalated_at"], unique=False
    )
    op.create_index(
        op.f("ix_escalations_patient_fhir_id"), "escalations", ["patient_fhir_id"], unique=False
    )
    op.create_index(op.f("ix_escalations_patient_id"), "escalations", ["patient_id"], unique=False)
    op.create_index(op.f("ix_escalations_rule_id"), "escalations", ["rule_id"], unique=False)
    op.create_index(op.f("ix_escalations_severity"), "escalations", ["severity"], unique=False)
    op.create_index(op.f("ix_escalations_status"), "escalations", ["status"], unique=False)
    op.create_index(
        "ix_escalations_patient_status", "escalations", ["patient_id", "status"], unique=False
    )
    op.create_index(
        "ix_escalations_status_escalated_at",
        "escalations",
        ["status", "escalated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("escalations")
    op.drop_table("conditions")
    op.drop_table("observations")
    op.drop_table("patients")

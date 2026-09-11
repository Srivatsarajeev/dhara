"""Initial DHARA relational schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa
revision='0001_initial'; down_revision=None; branch_labels=None; depends_on=None
def upgrade():
    op.create_table('users',sa.Column('id',sa.Integer,primary_key=True),sa.Column('email',sa.String(255),nullable=False,unique=True),sa.Column('name',sa.String(120),nullable=False),sa.Column('password_hash',sa.String(255),nullable=False),sa.Column('role',sa.String(30),nullable=False))
    op.create_table('mines',sa.Column('id',sa.Integer,primary_key=True),sa.Column('name',sa.String(160),nullable=False),sa.Column('mine_type',sa.String(80),nullable=False),sa.Column('location',sa.String(160),nullable=False),sa.Column('status',sa.String(50),nullable=False),sa.Column('production_tonnes',sa.Float,nullable=False),sa.Column('workers',sa.Integer,nullable=False),sa.Column('reporting_year',sa.String(20),nullable=False),sa.Column('owner_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False))
    op.create_table('emission_factors',sa.Column('id',sa.Integer,primary_key=True),sa.Column('name',sa.String(120),nullable=False,unique=True),sa.Column('category',sa.String(80),nullable=False),sa.Column('unit',sa.String(40),nullable=False),sa.Column('value',sa.Float,nullable=False),sa.Column('source',sa.String(255),nullable=False),sa.Column('is_demo',sa.Boolean,nullable=False))
def downgrade():
    op.drop_table('emission_factors');op.drop_table('mines');op.drop_table('users')

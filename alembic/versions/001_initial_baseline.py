"""initial baseline

Revision ID: 001_initial
Revises: 
Create Date: 2026-05-06 03:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """No-op — tables are created by SQLAlchemy models via create_all().
    
    This revision exists as a baseline marker. Future migrations will
    be auto-generated from model changes relative to this point.
    """
    pass


def downgrade() -> None:
    pass

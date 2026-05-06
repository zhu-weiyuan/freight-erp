from logging.config import fileConfig
from sqlalchemy import create_engine
from alembic import context

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Dynamically set DATABASE_URL from environment variable
from app.config import settings
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Import models so Alembic can detect schema changes
from app.database import Base
from app.models import (  # noqa: F401
    tenant, user, customer, order, shipment, invoice,
    document, audit, report, charge_template,
    exchange_rate, credit_limit,
)

target_metadata = Base.metadata


def run_migrations_offline():
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode."""
    connectable = create_engine(config.get_main_option("sqlalchemy.url"))
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

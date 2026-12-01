from alembic import context
from sqlalchemy import create_engine, pool

from app.accounts import models as account_models
from app.courses import models as course_models
from app.labs import models as lab_models
from app.database import Base
from app.settings import database_url


if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()

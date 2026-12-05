from cg_common.migrations import run_migrations
from cg_sandboxes.models import SCHEMA, Base

run_migrations(Base.metadata, SCHEMA)

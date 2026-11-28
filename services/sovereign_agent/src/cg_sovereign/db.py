from functools import lru_cache

from cg_common.db import Database, service_database, session_type

from cg_sovereign.models import SCHEMA


@lru_cache
def get_database() -> Database:
    return service_database(SCHEMA)


Session = session_type(get_database)

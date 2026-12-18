import os

os.environ["AGENT_DATABASE_URL"] = "sqlite://"

import pytest  # noqa: E402

from agent.core import database  # noqa: E402


@pytest.fixture()
def db():
    from sqlalchemy.pool import StaticPool
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from agent import models  # noqa: F401

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    database.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()

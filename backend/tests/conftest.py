"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
import pandas as pd

from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import Ingestor, generate_synthetic_candles
from trademind.db.database import configure_db, db_session, init_db


@pytest.fixture(scope="session")
def db_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    db_path = tmp_path_factory.mktemp("db") / "test.db"
    return f"sqlite:///{db_path}"


@pytest.fixture(scope="session", autouse=True)
def _setup_db(db_url: str) -> None:
    configure_db(db_url)
    init_db()
    yield


@pytest.fixture
def session():
    with db_session() as s:
        yield s


@pytest.fixture
def synthetic_bars() -> pd.DataFrame:
    return generate_synthetic_candles("TEST", n_bars=500, seed=42)


@pytest.fixture
def populated_session(session, synthetic_bars) -> "Session":  # noqa: F821
    ingestor = Ingestor(session)
    ingestor.ingest_dataframe(synthetic_bars, "TEST")
    yield session
    # clean up candles for this symbol so tests are independent
    from trademind.db.schema import Candle

    session.query(Candle).filter(Candle.symbol == "TEST").delete()
    session.commit()


@pytest.fixture
def feature_matrix(synthetic_bars: pd.DataFrame):
    engineer = FeatureEngineer()
    return engineer.transform(synthetic_bars, include_target=True)

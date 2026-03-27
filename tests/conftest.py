"""Shared test fixtures."""

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.main import create_app
from app.models.database import Base, get_db


@pytest_asyncio.fixture
async def db_engine():
    """Create an in-memory SQLite async engine for tests."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    """Provide a transactional DB session for each test."""
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest.fixture
def mock_gemini_model():
    """Mock Gemini GenerativeModel that returns predictable responses."""
    model = MagicMock()

    # Default: query parsing response
    parse_response = MagicMock()
    parse_response.text = '{"condition": "diabetes", "intervention": "metformin", "intent": "trial_discovery"}'

    # Default: synthesis response
    synthesis_response = MagicMock()
    synthesis_response.text = '{"answer": "Based on available evidence, metformin remains a first-line treatment for type 2 diabetes [1]. Recent clinical trials continue to evaluate its efficacy [2].", "confidence": "high"}'

    # Return parse response first, then synthesis response
    model.generate_content_async = AsyncMock(side_effect=[parse_response, synthesis_response])
    return model


@pytest.fixture
def mock_http_client():
    """Mock httpx.AsyncClient."""
    return AsyncMock(spec=httpx.AsyncClient)


@pytest_asyncio.fixture
async def app(db_engine, mock_gemini_model):
    """Create test FastAPI app with overridden dependencies."""
    test_app = create_app()

    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = override_get_db

    # Set up app state
    test_app.state.http_client = httpx.AsyncClient()
    test_app.state.gemini_model = mock_gemini_model

    yield test_app

    await test_app.state.http_client.aclose()


@pytest_asyncio.fixture
async def client(app):
    """Async HTTP test client."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

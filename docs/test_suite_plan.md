# Task: Create Test Infrastructure for Melting.io

  ## Context
  We need a test suite similar to DataLinx but WITHOUT the LLM playback system (we don't have AI agents yet).
  Focus on:
  - Module tests (unit/integration with pytest)
  - E2E tests (API endpoint testing with running server)
  - Simple, fast, maintainable

  ## Phase 1: Test Infrastructure Setup (1 hour)

  ### 1.1 Create Test Directory Structure

  ```bash
  tests/
  ├── __init__.py
  ├── conftest.py              # Pytest fixtures (shared)
  ├── module/                  # Unit/integration tests
  │   ├── __init__.py
  │   ├── test_user_dao.py
  │   ├── test_auth_manager.py
  │   └── test_job_manager.py
  ├── e2e/                     # End-to-end API tests
  │   ├── __init__.py
  │   ├── test_auth_flow.py
  │   └── test_jobs_flow.py
  └── run_tests.sh             # Test runner script

### 1.2 Install Test Dependencies

  Add to requirements.txt:
  pytest==7.4.3
  pytest-asyncio==0.21.1
  pytest-cov==4.1.0
  httpx==0.25.1
  faker==20.1.0

  Run: pip install -r requirements.txt

###  1.3 Create pytest Configuration

  Create pytest.ini in project root:
  [pytest]
  asyncio_mode = auto
  testpaths = tests
  python_files = test_*.py
  python_classes = Test*
  python_functions = test_*
  addopts =
      -v
      --tb=short
      --strict-markers
      -p no:warnings
  markers =
      unit: Unit tests (fast, no external dependencies)
      integration: Integration tests (database required)
      e2e: End-to-end tests (server required)

  ---
  ## Phase 2: Test Fixtures (30 minutes)

  ### 2.1 Create Main Fixtures File

  Create tests/conftest.py:

  """
  Pytest fixtures for Melting.io tests
  Provides database, user, and HTTP client fixtures
  """
  import asyncio
  import os
  import pytest
  import httpx
  from typing import AsyncGenerator, Dict, Any

  # Set test environment before any imports
  os.environ["ENVIRONMENT"] = "test"
  os.environ["DATABASE_URL"] = os.getenv(
      "TEST_DATABASE_URL",
      "postgresql://melting:melting@localhost:5432/melting_test"
  )

  from melting.core.common.database import get_db_pool, close_db_pool
  from melting.core.dao.system.users_dao import users_dao
  from melting.core.models import User


  @pytest.fixture(scope="session")
  def event_loop():
      """Create event loop for async tests"""
      loop = asyncio.get_event_loop_policy().new_event_loop()
      yield loop
      loop.close()


  @pytest.fixture(scope="session", autouse=True)
  async def setup_test_database():
      """
      Setup test database before all tests, teardown after.
      Runs once per test session.
      """
      # Initialize database pool
      pool = await get_db_pool()

      # Clean up any existing test data
      async with pool.acquire() as conn:
          await conn.execute("TRUNCATE users CASCADE")

      yield

      # Cleanup after all tests
      async with pool.acquire() as conn:
          await conn.execute("TRUNCATE users CASCADE")

      await close_db_pool()


  @pytest.fixture
  async def clean_database():
      """
      Clean database before each test.
      Use this for tests that need a fresh database state.
      """
      pool = await get_db_pool()
      async with pool.acquire() as conn:
          await conn.execute("TRUNCATE users CASCADE")
      yield


  @pytest.fixture
  async def test_user(clean_database) -> User:
      """
      Create a test user for authentication tests.
      Automatically cleaned up by clean_database fixture.
      """
      from melting.core.auth.auth_manager import auth_manager

      user = await auth_manager.register_user(
          username="testuser",
          email="test@example.com",
          password="testpass123"
      )
      return user


  @pytest.fixture
  async def auth_token(test_user: User) -> str:
      """
      Get authentication token for test user.
      Use this for testing protected endpoints.
      """
      from melting.core.auth.auth_manager import auth_manager

      result = await auth_manager.login_user(
          username="testuser",
          password="testpass123"
      )
      return result["token"]


  @pytest.fixture
  async def http_client() -> AsyncGenerator[httpx.AsyncClient, None]:
      """
      HTTP client for E2E tests.
      Automatically closes after test.
      """
      async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
          yield client


  @pytest.fixture
  async def authenticated_client(auth_token: str) -> AsyncGenerator[httpx.AsyncClient, None]:
      """
      Authenticated HTTP client for testing protected endpoints.
      """
      async with httpx.AsyncClient(
          base_url="http://localhost:8000",
          headers={"Authorization": f"Bearer {auth_token}"}
      ) as client:
          yield client

  ---
  ## Phase 3: Module Tests (30 minutes)

  ### 3.1 Create User DAO Tests

  Create tests/module/test_user_dao.py:

  """Module tests for UsersDAO"""
  import pytest
  from melting.core.dao.system.users_dao import users_dao
  from melting.core.models import User


  @pytest.mark.asyncio
  async def test_create_user(clean_database):
      """Test creating a new user"""
      user = await users_dao.create({
          "username": "newuser",
          "email": "new@example.com",
          "password_hash": "hashed_password",
          "is_active": True
      })

      assert isinstance(user, User)
      assert user.username == "newuser"
      assert user.email == "new@example.com"
      assert isinstance(user.id, str)  # UUID converted to string


  @pytest.mark.asyncio
  async def test_get_by_username(test_user):
      """Test retrieving user by username"""
      user = await users_dao.get_by_username("testuser")

      assert user is not None
      assert isinstance(user, User)
      assert user.username == "testuser"
      assert user.email == "test@example.com"


  @pytest.mark.asyncio
  async def test_get_by_id(test_user):
      """Test retrieving user by ID"""
      user = await users_dao.get_by_id(test_user.id)

      assert user is not None
      assert user.id == test_user.id
      assert user.username == "testuser"


  @pytest.mark.asyncio
  async def test_username_exists(test_user):
      """Test username existence check"""
      exists = await users_dao.username_exists("testuser")
      assert exists is True

      not_exists = await users_dao.username_exists("nonexistent")
      assert not_exists is False


  @pytest.mark.asyncio
  async def test_email_exists(test_user):
      """Test email existence check"""
      exists = await users_dao.email_exists("test@example.com")
      assert exists is True

      not_exists = await users_dao.email_exists("nonexistent@example.com")
      assert not_exists is False

  ### 3.2 Create Auth Manager Tests

  Create tests/module/test_auth_manager.py:

  """Module tests for AuthManager"""
  import pytest
  from melting.core.auth.auth_manager import auth_manager
  from melting.core.exceptions import ValidationException, AuthenticationException


  @pytest.mark.asyncio
  async def test_register_user(clean_database):
      """Test user registration"""
      user = await auth_manager.register_user(
          username="newuser",
          email="new@example.com",
          password="securepass123"
      )

      assert user.username == "newuser"
      assert user.email == "new@example.com"
      assert user.is_active is True


  @pytest.mark.asyncio
  async def test_register_duplicate_username(test_user):
      """Test registration with duplicate username fails"""
      with pytest.raises(ValidationException, match="Username already exists"):
          await auth_manager.register_user(
              username="testuser",
              email="different@example.com",
              password="password123"
          )


  @pytest.mark.asyncio
  async def test_register_weak_password(clean_database):
      """Test registration with weak password fails"""
      with pytest.raises(ValidationException, match="at least 8 characters"):
          await auth_manager.register_user(
              username="newuser",
              email="new@example.com",
              password="weak"
          )


  @pytest.mark.asyncio
  async def test_login_success(test_user):
      """Test successful login"""
      result = await auth_manager.login_user(
          username="testuser",
          password="testpass123"
      )

      assert "token" in result
      assert result["user"]["id"] == test_user.id
      assert isinstance(result["token"], str)


  @pytest.mark.asyncio
  async def test_login_wrong_password(test_user):
      """Test login with wrong password fails"""
      with pytest.raises(AuthenticationException):
          await auth_manager.login_user(
              username="testuser",
              password="wrongpassword"
          )


  @pytest.mark.asyncio
  async def test_login_nonexistent_user(clean_database):
      """Test login with nonexistent user fails"""
      with pytest.raises(AuthenticationException):
          await auth_manager.login_user(
              username="nonexistent",
              password="password123"
          )

  ---
  ## Phase 4: E2E Tests (30 minutes)

  ### 4.1 Create Auth Flow E2E Tests

  Create tests/e2e/test_auth_flow.py:

  """E2E tests for authentication flow"""
  import pytest


  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_health_endpoint(http_client):
      """Test health endpoint"""
      response = await http_client.get("/health")

      assert response.status_code == 200
      data = response.json()
      assert data["status"] == "healthy"
      assert data["service"] == "melting-io"


  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_registration_flow(http_client, clean_database):
      """Test complete registration flow"""
      response = await http_client.post(
          "/api/auth/register",
          json={
              "username": "e2euser",
              "email": "e2e@example.com",
              "password": "testpass123"
          }
      )

      assert response.status_code == 200
      data = response.json()
      assert data["status"] == "success"
      assert data["data"]["username"] == "e2euser"
      assert "user_id" in data["data"]


  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_login_flow(http_client, test_user):
      """Test complete login flow"""
      response = await http_client.post(
          "/api/auth/login",
          json={
              "username": "testuser",
              "password": "testpass123"
          }
      )

      assert response.status_code == 200
      data = response.json()
      assert data["status"] == "success"
      assert "token" in data["data"]
      assert data["data"]["username"] == "testuser"


  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_protected_endpoint(authenticated_client):
      """Test accessing protected endpoint with token"""
      response = await authenticated_client.get("/api/auth/me")

      assert response.status_code == 200
      data = response.json()
      assert data["status"] == "success"
      assert data["data"]["username"] == "testuser"


  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_protected_endpoint_without_token(http_client):
      """Test accessing protected endpoint without token fails"""
      response = await http_client.get("/api/auth/me")

      assert response.status_code == 401

  ---
  ## Phase 5: Test Runner Script (15 minutes)

  Create tests/run_tests.sh:

  #!/bin/bash

  # Colors
  GREEN='\033[0;32m'
  RED='\033[0;31m'
  BLUE='\033[0;34m'
  NC='\033[0m' # No Color

  echo -e "${BLUE}🧪 Melting.io Test Runner${NC}\n"

  # Parse arguments
  TEST_TYPE="all"
  COVERAGE=false

  while [[ $# -gt 0 ]]; do
      case $1 in
          --module)
              TEST_TYPE="module"
              shift
              ;;
          --e2e)
              TEST_TYPE="e2e"
              shift
              ;;
          --coverage)
              COVERAGE=true
              shift
              ;;
          *)
              echo "Unknown option: $1"
              echo "Usage: $0 [--module|--e2e] [--coverage]"
              exit 1
              ;;
      esac
  done

  # Set test database URL
  export DATABASE_URL="postgresql://melting:melting@localhost:5432/melting_test"
  export ENVIRONMENT="test"

  # Create test database if it doesn't exist
  echo -e "${BLUE}Setting up test database...${NC}"
  psql -U melting -h localhost -tc "SELECT 1 FROM pg_database WHERE datname = 'melting_test'" | grep -q 1 || \
      createdb -U melting -h localhost melting_test

  # Run migrations on test database
  echo -e "${BLUE}Running migrations...${NC}"
  python migrations/migration_runner.py

  # Run tests
  if [ "$TEST_TYPE" == "module" ]; then
      echo -e "${BLUE}Running module tests...${NC}\n"
      if [ "$COVERAGE" = true ]; then
          pytest tests/module/ -v --cov=melting --cov-report=term-missing
      else
          pytest tests/module/ -v
      fi
  elif [ "$TEST_TYPE" == "e2e" ]; then
      echo -e "${BLUE}Running E2E tests (server must be running)...${NC}\n"
      pytest tests/e2e/ -v -m e2e
  else
      echo -e "${BLUE}Running all tests...${NC}\n"
      if [ "$COVERAGE" = true ]; then
          pytest tests/ -v --cov=melting --cov-report=term-missing
      else
          pytest tests/ -v
      fi
  fi

  if [ $? -eq 0 ]; then
      echo -e "\n${GREEN}✅ All tests passed!${NC}"
  else
      echo -e "\n${RED}❌ Tests failed!${NC}"
      exit 1
  fi

  Make executable:
  chmod +x tests/run_tests.sh

  ---
  ## Phase 6: Usage Examples

  Run All Tests

  ./tests/run_tests.sh

  Run Only Module Tests (Fast)

  ./tests/run_tests.sh --module

  Run Only E2E Tests (Server Required)

  # Terminal 1: Start server
  python src/melting/api/servers/main.py

  # Terminal 2: Run E2E tests
  ./tests/run_tests.sh --e2e

  Run with Coverage Report

  ./tests/run_tests.sh --coverage

  Run Specific Test File

  pytest tests/module/test_auth_manager.py -v

  Run Specific Test

  pytest tests/module/test_auth_manager.py::test_login_success -v

  ---
  Key Differences from DataLinx

  1. No LLM Playback - We don't need recording/playback for AI calls
  2. Simpler Fixtures - No complex workspace/tenant setup
  3. Standard pytest - No custom test framework
  4. Fast - Module tests run in <2 seconds
  5. httpx - For E2E tests (DataLinx uses custom client)

  Pattern to Follow

  # Module test pattern
  @pytest.mark.asyncio
  async def test_something(fixture_name):
      result = await some_async_function()
      assert result == expected

  # E2E test pattern
  @pytest.mark.e2e
  @pytest.mark.asyncio
  async def test_api_endpoint(http_client):
      response = await http_client.post("/api/endpoint", json={...})
      assert response.status_code == 200

  This gives you a solid, maintainable test suite without the complexity of DataLinx's LLM testing infrastructure.

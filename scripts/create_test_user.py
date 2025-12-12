"""
Create a test user for development and testing
"""
import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dotenv import load_dotenv

# Load environment variables
load_dotenv()


async def create_test_user():
    """Create a test user with username 'test' and password 'test123'"""
    from melting.core.dao.system.users_dao import UsersDAO

    from melting.core.auth.auth_utils import generate_password_hash

    users_dao = UsersDAO()

    # Check if user already exists
    existing_user = await users_dao.get_by_username("test")
    if existing_user:
        print(f"✅ Test user already exists: {existing_user['id']}")
        return existing_user

    # Create test user
    password_hash = generate_password_hash("test123")

    user_data = {
        "username": "test",
        "email": "test@example.com",
        "password_hash": password_hash,
    }

    user = await users_dao.create(user_data)
    print("✅ Test user created successfully!")
    print(f"   User ID: {user['id']}")
    print(f"   Username: {user['username']}")
    print(f"   Email: {user['email']}")
    print("\n   Login credentials:")
    print("   Username: test")
    print("   Password: test123")

    return user


if __name__ == "__main__":
    asyncio.run(create_test_user())

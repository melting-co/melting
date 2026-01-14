"""
Create a test user for development and testing (V2)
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
    """Create a test user with email 'test@example.com' and password 'test123'"""
    from melting_v2.core.dao.users_dao import UsersDAO
    from melting_v2.core.auth.auth_utils import generate_password_hash

    users_dao = UsersDAO()

    test_email = "test@example.com"

    # Check if user already exists (V2 uses email as identifier, no username)
    existing_user = await users_dao.get_by_email(test_email)
    if existing_user:
        print(f"✅ Test user already exists: {existing_user.id}")
        return existing_user

    # Create test user (V2: email and password_hash as separate args)
    password_hash = generate_password_hash("test123")
    user = await users_dao.create(test_email, password_hash)

    print("✅ Test user created successfully!")
    print(f"   User ID: {user.id}")
    print(f"   Email: {user.email}")
    print("\n   Login credentials:")
    print("   Email: test@example.com")
    print("   Password: test123")

    return user


if __name__ == "__main__":
    asyncio.run(create_test_user())

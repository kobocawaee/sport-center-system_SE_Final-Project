import pytest
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from jose import jwt, JWTError

from app.core import security
from app.core.config import settings # Assuming settings contains SECRET_KEY etc.

# --- Test Data ---
TEST_PASSWORD = "mysecretpassword"
TEST_SUBJECT = "test_user_id"

# --- Tests for Password Hashing ---

def test_get_password_hash():
    hashed_password = security.get_password_hash(TEST_PASSWORD)
    assert isinstance(hashed_password, str)
    assert hashed_password != TEST_PASSWORD
    # bcrypt hashes typically start with $2b$ or $2a$
    assert hashed_password.startswith("$2b$") or hashed_password.startswith("$2a$")
    assert len(hashed_password) > 50 # bcrypt hashes are long

def test_verify_password_correct():
    hashed_password = security.get_password_hash(TEST_PASSWORD)
    assert security.verify_password(TEST_PASSWORD, hashed_password) is True

def test_verify_password_incorrect():
    hashed_password = security.get_password_hash(TEST_PASSWORD)
    assert security.verify_password("wrongpassword", hashed_password) is False

def test_verify_password_empty_plain_password():
    hashed_password = security.get_password_hash(TEST_PASSWORD)
    assert security.verify_password("", hashed_password) is False

def test_verify_password_empty_hashed_password():
    with pytest.raises(Exception):
        security.verify_password(TEST_PASSWORD, "")

# --- Tests for JWT Token ---

def test_create_access_token_and_verify():
    expires_delta = timedelta(minutes=15)
    token = security.create_access_token(data={"sub": TEST_SUBJECT}, expires_delta=expires_delta)
    assert isinstance(token, str)

    # Verify the token using the internal verify_token function
    payload = security.verify_token(token)
    assert payload["sub"] == TEST_SUBJECT
    
    # Check expiration with 1 second leeway for execution time
    assert "exp" in payload
    exp_time = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    assert exp_time > datetime.now(timezone.utc) - timedelta(seconds=1)

def test_create_access_token_default_expiration():
    # Use default expiration (ACCESS_TOKEN_EXPIRE_MINUTES)
    token = security.create_access_token(data={"sub": TEST_SUBJECT})
    payload = security.verify_token(token)

    assert "exp" in payload
    exp_time = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    now = datetime.now(timezone.utc)
    # Check if the expiration is within the expected range with 2 second leeway
    expected_expiration = now + timedelta(minutes=security.ACCESS_TOKEN_EXPIRE_MINUTES)
    assert abs((expected_expiration - exp_time).total_seconds()) < 2

def test_verify_token_expired_signature():
    # Create a token that expires in the past
    expired_token = security.create_access_token(data={"sub": TEST_SUBJECT}, expires_delta=timedelta(seconds=-1))
    
    # Small delay to ensure token is truly expired
    time.sleep(0.1)
    
    # Attempt to verify, should raise JWTError
    with pytest.raises(JWTError, match="Signature has expired"):
        security.verify_token(expired_token)

def test_verify_token_invalid_signature():
    # Create a valid token
    valid_token = security.create_access_token(data={"sub": TEST_SUBJECT})
    
    # Tamper with the token (e.g., change a character)
    tampered_token = valid_token[:-5] + "abcde" # Simple tampering
    
    with pytest.raises(JWTError, match="Signature verification failed"):
        security.verify_token(tampered_token)

def test_verify_token_invalid_algorithm():
    # Create a token with a different algorithm
    invalid_algo_token = jwt.encode({"sub": TEST_SUBJECT, "exp": (datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()}, security.SECRET_KEY, algorithm="HS512")
    
    with pytest.raises(JWTError, match="not allowed"):
        security.verify_token(invalid_algo_token)

def test_verify_token_missing_sub():
    # Create a token without a 'sub' claim
    token_without_sub = security.create_access_token(data={"user_id": "123"}, expires_delta=timedelta(minutes=5))
    
    # Decoding will succeed, but if the application expects 'sub', it might fail later.
    # For this test, we just ensure it decodes without JWTError.
    payload = security.verify_token(token_without_sub)
    assert "user_id" in payload
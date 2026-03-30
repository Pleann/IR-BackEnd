import pytest
from auth.auth import hash_password, verify_password, create_access_token, decode_token

class TestHashPassword:
    def test_returns_string(self):
        result = hash_password("mypassword")
        assert isinstance(result, str)

    def test_different_from_input(self):
        result = hash_password("mypassword")
        assert result != "mypassword"

    def test_same_input_different_hash(self):
        h1 = hash_password("mypassword")
        h2 = hash_password("mypassword")
        assert h1 != h2  # bcrypt uses random salt

class TestVerifyPassword:
    def test_correct_password(self):
        hashed = hash_password("mypassword")
        assert verify_password("mypassword", hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("mypassword")
        assert verify_password("wrongpassword", hashed) is False

    def test_empty_password(self):
        hashed = hash_password("mypassword")
        assert verify_password("", hashed) is False

class TestJWT:
    def test_create_and_decode(self):
        token = create_access_token({"user_id": 1})
        payload = decode_token(token)
        assert payload["user_id"] == 1

    def test_invalid_token_raises(self):
        with pytest.raises(Exception):
            decode_token("invalid.token.here")

    def test_token_contains_exp(self):
        token = create_access_token({"user_id": 1})
        payload = decode_token(token)
        assert "exp" in payload
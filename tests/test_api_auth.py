import pytest

class TestRegister:
    def test_register_success(self, client):
        res = client.post("/register", json={
            "username": "newuser",
            "email": "new@example.com",
            "password": "password123"
        })
        assert res.status_code == 200
        assert res.json()["message"] == "User created successfully"

    def test_register_duplicate_email(self, client):
        client.post("/register", json={
            "username": "user1",
            "email": "dup@example.com",
            "password": "password123"
        })
        res = client.post("/register", json={
            "username": "user2",
            "email": "dup@example.com",
            "password": "password123"
        })
        assert res.status_code == 400
        assert "already exists" in res.json()["detail"]

    def test_register_duplicate_username(self, client):
        client.post("/register", json={
            "username": "dupuser",
            "email": "email1@example.com",
            "password": "password123"
        })
        res = client.post("/register", json={
            "username": "dupuser",
            "email": "email2@example.com",
            "password": "password123"
        })
        assert res.status_code == 400

class TestLogin:
    def test_login_success(self, client):
        client.post("/register", json={
            "username": "loginuser",
            "email": "login@example.com",
            "password": "password123"
        })
        res = client.post("/login", json={
            "email": "login@example.com",
            "password": "password123"
        })
        assert res.status_code == 200
        assert "access_token" in res.json()
        assert res.json()["token_type"] == "bearer"

    def test_login_wrong_password(self, client):
        client.post("/register", json={
            "username": "loginuser2",
            "email": "login2@example.com",
            "password": "password123"
        })
        res = client.post("/login", json={
            "email": "login2@example.com",
            "password": "wrongpassword"
        })
        assert res.status_code == 401

    def test_login_nonexistent_user(self, client):
        res = client.post("/login", json={
            "email": "nobody@example.com",
            "password": "password123"
        })
        assert res.status_code == 401
import json

import pytest
from fastapi.testclient import TestClient

from src.app import app, activities
from src.auth import hash_password

PASSWORD = "test-password"
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-signing-key-that-is-at-least-32-bytes")
    monkeypatch.setenv(
        "SCHOOL_USERS_JSON",
        json.dumps(
            [
                {
                    "username": "student@mergington.edu",
                    "password_hash": PASSWORD_HASH,
                    "role": "student",
                },
                {
                    "username": "faculty@mergington.edu",
                    "password_hash": PASSWORD_HASH,
                    "role": "faculty",
                },
            ]
        ),
    )
    with TestClient(app) as test_client:
        yield test_client


def login(client, username):
    response = client.post(
        "/auth/login", json={"username": username, "password": PASSWORD}
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_student_can_only_signup_themselves(client):
    assert client.post(
        "/activities/Chess Club/signup",
        params={"email": "someone-else@mergington.edu"},
    ).status_code == 401

    token = login(client, "student@mergington.edu")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/dashboard", headers=headers).json()["role"] == "student"
    assert (
        client.post(
            "/activities/Chess Club/signup",
            params={"email": "someone-else@mergington.edu"},
            headers=headers,
        ).status_code
        == 403
    )
    student_email = "student@mergington.edu"
    participants = activities["Chess Club"]["participants"]
    assert (
        client.post(
            "/activities/Chess Club/signup",
            params={"email": student_email},
            headers=headers,
        ).status_code
        == 200
    )
    participants.remove(student_email)


def test_only_staff_can_unregister_participants(client):
    student_token = login(client, "student@mergington.edu")
    response = client.delete(
        "/activities/Chess Club/unregister",
        params={"email": "michael@mergington.edu"},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert response.status_code == 403

    faculty_token = login(client, "faculty@mergington.edu")
    participants = activities["Chess Club"]["participants"]
    response = client.delete(
        "/activities/Chess Club/unregister",
        params={"email": "michael@mergington.edu"},
        headers={"Authorization": f"Bearer {faculty_token}"},
    )
    assert response.status_code == 200
    participants.append("michael@mergington.edu")


def test_invalid_credentials_are_rejected(client):
    response = client.post(
        "/auth/login",
        json={"username": "student@mergington.edu", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_login_fails_closed_when_authentication_is_unconfigured(client, monkeypatch):
    monkeypatch.delenv("SCHOOL_USERS_JSON")
    response = client.post(
        "/auth/login",
        json={"username": "student@mergington.edu", "password": PASSWORD},
    )
    assert response.status_code == 503

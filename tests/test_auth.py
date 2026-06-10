from fastapi.testclient import TestClient
from src.main import app
from src import database
import bcrypt
import uuid



client = TestClient(app)

login_endpoint = "/login/"
change_password_endpoint = "/change_password"
create_access_token = "src.functions.create_access_token"

def test_signup(mocker, monkeypatch):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())
    mocker.patch.object(database.SessionLocal().query().filter(), "first", return_value=None)
    mocker.patch("bcrypt.hash", return_value="hashed_password")
    mocker.patch("src.routers.super_admin.functions.send_welcome_email", return_value = True)

    # Generate a unique test email using UUID
    unique_email = f"{uuid.uuid4()}@example.com"
    
    # Define test data
    test_data = {
        "email": unique_email,
        "password": "testpassword",
        "company_name": "TestCompany"
    }

    # Make a request to the signup endpoint
    response = client.post("/signup/", data=test_data)

    # Check if the response status code is 200 (OK)
    assert response.status_code == 200

    # Check if the response contains the expected message
    assert response.json() == {"message": "User signed up successfully"}


def test_login_for_access_token(mocker, monkeypatch):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())

    # Mocking the database query result
    mocked_user = mocker.MagicMock()
    hashed_password = bcrypt.hashpw("password123".encode("utf-8"), bcrypt.gensalt())
    mocked_user.password = hashed_password
    mocker.patch.object(database.SessionLocal(), "query", return_value=mocker.MagicMock())
    mocker.patch.object(database.SessionLocal().query(), "filter", return_value=mocker.MagicMock())
    mocker.patch.object(database.SessionLocal().query().filter(), "first", return_value=mocked_user)

    # Mocking the create_access_token function
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch("src.functions.update_credit_for_existing_user", return_value = True)

    # Other mock setups as needed

    response = client.post(
        login_endpoint,
        data={"email": "test@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "token_type" in response.json()
    assert "user id" in response.json()
    assert "company_id" in response.json()
    assert "role_id" in response.json()
    assert "credits_available" in response.json()


def test_login_with_incorrect_password(mocker, monkeypatch):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())

    # Mocking the database query result to return a user with a hashed password
    mocked_user = mocker.MagicMock()
    hashed_password = bcrypt.hashpw("correct_password".encode("utf-8"), bcrypt.gensalt())
    mocked_user.password = hashed_password

    query_mock = mocker.MagicMock()
    query_mock.filter.return_value.first.return_value = mocked_user
    mocker.patch.object(database.SessionLocal(), "query", return_value=query_mock)

    # Mocking the create_access_token function
    mocker.patch(create_access_token, return_value="fake_access_token")

    # Mocking the password verification to simulate an incorrect password
    mocker.patch('passlib.hash.bcrypt.verify', return_value = False)

 
    response = client.post(
        login_endpoint,
        data={"email": "test@example.com", "password": "incorrect_password"}
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "You have entered an invalid password"}


def test_login_with_incorrect_email(mocker, monkeypatch):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())

    # Mocking the query to return None, simulating no user with the provided email
    mocker.patch.object(database.SessionLocal().query().filter(), "first", return_value=None)

    not_found_email = "nonexistent@example.com"

    response = client.post(
        login_endpoint,
        data={"email": not_found_email, "password": "some_password"},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "You have entered an invalid email"}



def test_change_password(monkeypatch, mocker):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())
    mocker.patch("src.functions.get_user_id", return_value="mocked_user_id")
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch("src.functions.decode_jwt", return_value={"sub": "user_id"})

    # Test valid change password request
    valid_payload = {
        "email": "user@example.com",
        "new_password": "NewPassword@123"
    }
    headers = {"Authorization": "Bearer fake_access_token"}
    response = client.post(change_password_endpoint, data=valid_payload, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"message": "Password changed successfully"}
    

    # Test invalid password criteria
    invalid_payload = {
        "email": "user@example.com",
        "new_password": "weakpassword"
    }
    response = client.post(change_password_endpoint , data=invalid_payload, headers=headers)
    assert response.status_code == 400  # Assuming 400 for invalid request
    assert response.json() == {"detail": "Your password does not meet the criteria"}


def test_forgot_password(monkeypatch, mocker):
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())
    mocker.patch("src.functions.check_url_validity", return_value = True)
    mocker.patch("src.functions.get_user_id", return_value = "mocked_user_id")
    mocker.patch("src.functions.update_password", return_value = True)
    # Assuming you have valid test data
    valid_data = {
        "url": "valid_url",
        "new_password": "Valid_password@123",
    }

    response = client.post("/forgot_password", data=valid_data)
    assert response.status_code == 200  # Replace 200 with the expected status code 
    
    invalid_data = {
        "url": "valid_url",
        "new_password": "invalidpassword",
    }

    response = client.post("/forgot_password", data=invalid_data)
    assert response.status_code == 400  # Replace 200 with the expected status code
    assert response.json() == {"detail" : "Your password does not meet the criteria"}
    

def test_send_password_reset_link(monkeypatch, mocker):
    
    
    # Mocking the database session creation and usage
    monkeypatch.setattr(database, "SessionLocal", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__enter__", mocker.MagicMock())
    monkeypatch.setattr(database.SessionLocal, "__exit__", mocker.MagicMock())
    
    
    mocker.patch("src.cryptography.encrypt_string", return_value = "encrypted_string")
    mocker.patch("src.functions.send_reset_mail", return_value = ("reset_link", "expiry_time"))
    
    # Assuming you have valid test data
    valid_data = {
        "email" : "test123@example.com"
    }

    response = client.post("/send_resetlink", data=valid_data)
    assert response.status_code == 200 
    assert response.json() == {"message": "Reset link sent successfully"}
    
    
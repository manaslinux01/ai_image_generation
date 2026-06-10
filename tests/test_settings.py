import pytest
from unittest.mock import patch
from src.routers.settings.settings import get_user_details
from src.routers.settings.settings_exception import UserDetailsException
from tests.test_main import test_client


create_access_token = "src.functions.create_access_token"

@patch('src.routers.settings.settings.get_user_details_by_id')
def test_get_user_details(mock_get_user_details_by_id):
    # Mocking the behavior of get_user_details_by_id
    user_details_mock = {'user_id': 1, 'name': 'John Doe'}
    mock_get_user_details_by_id.return_value = user_details_mock

    # Making a request to the endpoint
    response = get_user_details(user_id=1, company_id=123)
    assert response == user_details_mock

    # Verify that the necessary functions were called
    mock_get_user_details_by_id.assert_called_once_with(1, 123)


@patch('src.routers.settings.settings.get_user_details_by_id', side_effect=UserDetailsException)
def test_get_user_details_exception(mock_get_user_details_by_id):
    # Making a request to the endpoint that will raise an exception
    with pytest.raises(UserDetailsException):
        get_user_details(user_id=1, company_id=123)

    # Verify that the necessary functions were called
    mock_get_user_details_by_id.assert_called_once_with(1, 123)


@pytest.fixture
def mock_db(mocker):
    return mocker.patch('src.routers.settings.settings.database.SessionLocal')

@pytest.mark.asyncio
async def test_update_settings(mock_db, test_client, mocker):
    # Mocking the database query and logger
    mock_db.return_value.query().filter_by().first.return_value = {"company_id": 1, "created_by": 1}  # Mocking a company
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch("src.functions.decode_jwt", return_value={"sub": "user_id"})

    headers = {"Authorization": "Bearer fake_access_token"}
    response =  test_client.post(
        "/edit_settings", 
        data={"user_id": 1, "company_id": 1, "company_name": "Test Company"},
        headers=headers)
    assert response.status_code == 200
    assert response.json() == {"message": "Company details updated successfully"}
    

        

def test_update_profile_picture(test_client, mocker):
    user_id = 123
    filename = "test_image.jpg"

    with patch('src.routers.settings.settings.update_user_profile_picture') as mock_update_user_profile_picture:

        # Mock successful database update
        mock_update_user_profile_picture.return_value = {"message": "Profile picture updated successfully!"}
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch("src.functions.decode_jwt", return_value={"sub": "user_id"})

        headers = {"Authorization": "Bearer fake_access_token"}
        # Make a request to the endpoint
        response = test_client.post(
            f"/update_profile_picture?user_id={user_id}",
            files={"file": (filename, b"fake_image_content")},
            headers=headers
        )

        # Check if the request was successful (HTTP status code 200)
        assert response.status_code == 200
        

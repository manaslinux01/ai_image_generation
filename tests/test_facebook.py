import pytest
from fastapi.testclient import TestClient
from src.main import app
from unittest.mock import  MagicMock, Mock, patch
from src.routers.facebook.facebook import CompanySocialMediaMapping, update_social_media_mapping, callback
from fastapi import Request


@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_db_session(mocker):
    return mocker.patch('src.routers.facebook.facebook.SessionLocal', autospec=True)


def test_index(client):
    response = client.get("/fb_auth?user_id=1&company_id=2&social_media_id=3")
    assert response.status_code == 200
    
    

def test_unlink_facebook_success(client, mock_db_session):
    # Set up mock database session
    mock_db_instance = MagicMock()
    mock_db_session.return_value = mock_db_instance

    # Mock the database query and update methods
    mock_query = MagicMock()
    mock_db_instance.return_value.query.return_value = mock_query
    mock_query.filter_by.return_value.first.return_value = CompanySocialMediaMapping(
        company_id=1,
        created_by=1,
        social_media_id=1,
        islinked=1,
        user_access_token = "mock_user_access_token",
        page_access_token = "mock_page_access_token",
        fb_page_id = "mock_fb_page_id",
        fb_page_name = "mock_fb_page_name",
        modified_by=1,
        modified_date="2022-01-01T00:00:00",
    )

    response = client.post("/unlink_facebook", data={"user_id": 1, "company_id": 1, "social_media_id": 1})

    assert response.status_code == 200
    assert response.json() == {"message": "Facebook unlinked successfully"}



def test_update_social_media_mapping():
    # Test data
    company_id = 1
    user_id = 123
    social_media_id = "facebook"
    user_access_token = "user_access_token"
    page_access_token = "page_access_token"
    page_id = "page_id"
    page_name = "page_name"

    # Mock the dependencies
    mock_session = Mock()
    mock_query = Mock()
    mock_query.filter_by.return_value.first.return_value = Mock(
        islinked=0,
        user_access_token="initial_user_access_token",
        page_access_token="initial_page_access_token",
        fb_page_id="initial_page_id",
        fb_page_name="initial_page_name",
        modified_by=None,
        modified_date=None,
    )
    mock_session.query.return_value = mock_query

    with patch("src.routers.facebook.facebook.SessionLocal", return_value=mock_session), \
         patch("src.routers.facebook.facebook.encrypt_string", side_effect=lambda x: f"encrypted_{x}"):

        # Call the function
        update_social_media_mapping(
            company_id, user_id, social_media_id, user_access_token, page_access_token, page_id, page_name
        )

        # Assertions
        mock_session.commit.assert_called_once()
        
        
        

def test_fb_callback_route():
    with patch('src.routers.facebook.facebook.requests.get') as mock_get,\
            patch('src.routers.facebook.facebook.update_social_media_mapping') as mock_update_social_media_mapping:
        
        mock_update_social_media_mapping.return_value = True
        # Set up mock data and objects
        mock_request = MagicMock(spec=Request)
        mock_request.query_params.get.return_value = 'mock_code'

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'access_token': 'mock_user_access_token'}

        mock_extended_response = MagicMock()
        mock_extended_response.status_code = 200
        mock_extended_response.json.return_value = {'access_token': 'mock_extended_access_token'}

        mock_pages_response = MagicMock()
        mock_pages_response.status_code = 200
        mock_pages_response.json.return_value = {'data': [{'name': 'mock_page_name', 'access_token': 'mock_page_access_token', 'id': 'mock_page_id'}]}

        mock_get.side_effect = [
            mock_response,  # First call to requests.get for token_url
            mock_extended_response,  # Second call for extend_access_token_url
            mock_pages_response  # Third call for pages_url
        ]

        # Set global variables
        global fb_app_id, fb_redirect_uri, fb_app_secret, callback_redirect_url
        fb_app_id = 'mock_fb_app_id'
        fb_redirect_uri = 'mock_redirect_uri'
        fb_app_secret = 'mock_app_secret'
        callback_redirect_url = 'mock_callback_redirect_url'

        global user_access_token, page_access_token, page_id, page_name, extend_access_token
        user_access_token = None
        page_access_token = None
        page_id = None
        page_name = None
        extend_access_token = None

        global callback_user_id, callback_social_media_id, callback_company_id
        callback_user_id = 'mock_user_id'
        callback_social_media_id = 'mock_social_media_id'
        callback_company_id = 'mock_company_id'

        # Call the callback function
        result = callback(mock_request)
        
        assert result.status_code == 307


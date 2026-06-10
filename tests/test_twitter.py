import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.routers.twitter.twitter import TwitterAuthorizationException
from unittest.mock import patch, MagicMock
from src.routers.twitter.twitter import CompanySocialMediaMapping, callback
from fastapi import Request

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_db_session(mocker):
    return mocker.patch('src.routers.twitter.twitter.SessionLocal', autospec=True)


def test_index(client):
    response = client.get("/tweetauth?user_id=1&company_id=2&social_media_id=3")
    assert response.status_code == 200



def test_unlink_twitter_success(client, mock_db_session):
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
        api_key="mock_api_key",
        api_secret="mock_api_secret",
        access_token="mock_access_token",
        access_token_secret="mock_access_token_secret",
        islinked=1,
        modified_by=1,
        modified_date="2022-01-01T00:00:00",
    )

    response = client.post("/unlink_twitter", data={"user_id": 1, "company_id": 1, "social_media_id": 1})

    assert response.status_code == 200
    assert response.json() == {"message": "Twitter unlinked successfully"}



def test_tweet_callback_route():
    with  patch('src.routers.twitter.twitter.tweepy.OAuthHandler') as mock_oauth_handler,\
            patch('src.routers.twitter.twitter.tweepy.API') as mock_tweepy_api,\
            patch('src.routers.twitter.twitter.SessionLocal') as mock_session_local:
        
        # Set up mock data and objects
        mock_request = MagicMock(spec=Request)
        mock_request.query_params.get.side_effect = ['mock_oauth_token', 'mock_oauth_verifier']

        mock_auth = MagicMock()
        mock_oauth_handler.return_value = mock_auth
        mock_access_token = ('mock_access_token', 'mock_access_token_secret')
        mock_auth.get_access_token.return_value = mock_access_token

        mock_api = MagicMock()
        mock_tweepy_api.return_value = mock_api
        mock_user_info = MagicMock()
        mock_user_info.screen_name = 'mock_twitter_username'
        mock_api.verify_credentials.return_value = mock_user_info

        mock_db = MagicMock()
        mock_session_local.return_value = mock_db

        mock_existing_record = MagicMock()
        mock_db.query().filter_by().first.return_value = mock_existing_record

        # Call the callback function
        result = callback(mock_request)
        
        assert result.status_code == 307
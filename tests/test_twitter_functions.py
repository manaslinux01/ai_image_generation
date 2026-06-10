from src.routers.twitter.functions import get_tweet_url
from unittest.mock import MagicMock, patch
import pytest
import tweepy
from src.routers.twitter.functions import validate_tweet_length, check_linked_status, update_db_after_posting, get_twitter_conn_v1, get_twitter_conn_v2, post_tweet, \
      TwitterLengthExceedException, TwitterPostingException, LinkTwitterException


mock_datetime_val = "2022-01-01T00:00:00"
mock_tweet_caption = "Test caption"
mock_image_url = "https://example.com/image.jpg"

@pytest.fixture
def mock_logger(mocker):
    return mocker.patch('src.routers.twitter.functions.logger', autospec=True)

def test_get_tweet_url_with_url(mock_logger):
    tweet_response = MagicMock()
    tweet_response.data = {'text': 'Check out this link: https://t.co/example1234'}

    tweet_url = get_tweet_url(tweet_response)

    assert tweet_url == 'https://t.co/example1234'
    mock_logger.info.assert_called_with("Twitter post URL received successfully!")


def test_validate_tweet_length_within_limit(mock_logger):
    caption = "This is a tweet within the character limit."
    validate_tweet_length(caption)
    mock_logger.error.assert_not_called()


def test_validate_tweet_length_exceed_limit(mock_logger):
    caption = "A" * 281  # Exceeding the 280-character limit

    with pytest.raises(TwitterLengthExceedException):
        validate_tweet_length(caption)

    mock_logger.error.assert_called_with("Caption length is exceeded : ")


def test_validate_tweet_length_generic_exception(mock_logger):
    caption = "This is a tweet within the character limit."

    with patch('src.routers.twitter.functions.len', side_effect=Exception("Some generic error")):
        with pytest.raises(TwitterPostingException):
            validate_tweet_length(caption)

    mock_logger.error.assert_called_with("Error occurred while posting in twitter : Some generic error")


def test_check_linked_status_linked(mock_logger):
    social_media = MagicMock(islinked=1)
    check_linked_status(social_media)
    mock_logger.error.assert_not_called()


def test_check_linked_status_not_linked(mock_logger):
    social_media = MagicMock(islinked=0)

    with pytest.raises(LinkTwitterException):
        check_linked_status(social_media)

    mock_logger.error.assert_called_with("Twitter account of the user is not linked : ")


@patch('src.routers.twitter.functions.func.now')
@patch('src.routers.twitter.functions.update_campaign_data')
@patch('src.routers.twitter.functions.insert_campaign_social_media_mapping')
def test_update_db_after_posting(mock_insert_mapping, mock_update_data, mock_now, mock_logger):
    # Given input parameters
    campaign_id = 1
    caption = mock_tweet_caption
    tweet_image_url = mock_image_url
    tweet_url = "https://twitter.com/example/status/123456789"
    user_id = 123
    socialmedia_id = 456
    companyid = 789

    mock_now.return_value = mock_datetime_val
    update_db_after_posting(campaign_id, caption, tweet_image_url, tweet_url, user_id, socialmedia_id, companyid)

    mock_update_data.assert_called_once_with(campaign_id, {
        "twitter_caption": caption,
        "twitter_img_url": "image.jpg",
        "status": "4",
        "modified_by": user_id,
        "modified_date": mock_datetime_val
    })

    mock_insert_mapping.assert_called_once_with(campaign_id, socialmedia_id, tweet_url, user_id, companyid)
    mock_logger.info.assert_called_with("Campaign posted in twitter successfully")


@patch('src.routers.twitter.functions.func.now')
@patch('src.routers.twitter.functions.update_campaign_data')
@patch('src.routers.twitter.functions.insert_campaign_social_media_mapping')
def test_update_db_after_posting_exception_handling(mock_insert_mapping, mock_update_data, mock_now, mock_logger):
    # Given input parameters
    campaign_id = 1
    caption = mock_tweet_caption
    tweet_image_url = mock_image_url
    tweet_url = "https://twitter.com/example/status/123456789"
    user_id = 123
    socialmedia_id = 456
    companyid = 789

    mock_now.return_value = mock_datetime_val
    mock_update_data.side_effect = Exception("Update campaign data error")

    with pytest.raises(Exception) as exc_info:
        update_db_after_posting(campaign_id, caption, tweet_image_url, tweet_url, user_id, socialmedia_id, companyid)

    assert str(exc_info.value) == "Update campaign data error"
    mock_logger.error.assert_called_with("Error while updating the campaign details to database: Update campaign data error")
    mock_insert_mapping.assert_not_called()


@patch('src.routers.twitter.functions.tweepy.OAuth1UserHandler')
def test_get_twitter_conn_v1(mock_oauth_handler, mock_logger):
    # Given input parameters
    tweet_api_key = "your_api_key"
    tweet_api_secret = "your_api_secret"
    tweet_access_token = "your_access_token"
    tweet_access_token_secret = "your_access_token_secret"

    mock_auth_instance = MagicMock()
    mock_oauth_handler.return_value = mock_auth_instance

    twitter_conn = get_twitter_conn_v1(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret)

    mock_oauth_handler.assert_called_once_with(tweet_api_key, tweet_api_secret)
    mock_auth_instance.set_access_token.assert_called_once_with(tweet_access_token, tweet_access_token_secret)

    mock_logger.info.assert_called_with("Twitter 1.1 connection established successfully")
    assert isinstance(twitter_conn, tweepy.API)


def test_get_twitter_conn_v2(mock_logger):
    # Given input parameters
    tweet_api_key = "your_api_key"
    tweet_api_secret = "your_api_secret"
    tweet_access_token = "your_access_token"
    tweet_access_token_secret = "your_access_token_secret"

    twitter_conn = get_twitter_conn_v2(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret)

    mock_logger.info.assert_called_with("Twitter 2.0 connection established successfully")
    assert isinstance(twitter_conn, tweepy.Client)


@patch('src.routers.twitter.functions.SessionLocal')
@patch('src.routers.twitter.functions.decrypt_string')
@patch('src.routers.twitter.functions.get_twitter_conn_v1')
@patch('src.routers.twitter.functions.get_twitter_conn_v2')
@patch('src.routers.twitter.functions.check_linked_status')
@patch('src.routers.twitter.functions.validate_tweet_length')
@patch('src.routers.twitter.functions.update_db_after_posting')
def test_post_tweet(
    mock_update_db_after_posting, mock_validate_tweet_length, mock_check_linked_status,
    mock_get_twitter_conn_v2, mock_get_twitter_conn_v1, mock_decrypt_string, mock_session_local, mock_logger
):
    # Given input parameters
    company_id = 1
    social_media_id = 2
    user_id = 3
    campaign_id = 4
    tweet_caption = mock_tweet_caption
    tweet_image_url = mock_image_url

    # Mocking the database session and its query result
    mock_db_session = MagicMock()
    mock_db_session.query.return_value.filter_by.return_value.first.return_value = MagicMock()
    mock_session_local.return_value = mock_db_session

    # Mocking the decryption function
    mock_decrypt_string.side_effect = ["decrypted_key", "decrypted_secret", "decrypted_token", "decrypted_token_secret"]

    # Mocking the Twitter connection functions
    mock_v1_client = MagicMock()
    mock_v2_client = MagicMock()
    mock_get_twitter_conn_v1.return_value = mock_v1_client
    mock_get_twitter_conn_v2.return_value = mock_v2_client

    # Mocking the response from requests.get
    mock_requests_get = MagicMock()
    mock_requests_get.content = b"test_image_content"
    with patch('src.routers.twitter.functions.requests.get', return_value=mock_requests_get):
        # When calling post_tweet
        post_tweet(company_id, social_media_id, user_id, campaign_id, tweet_caption, tweet_image_url)

    mock_logger.info.assert_called_with("Tweet created in twitter successfully!")
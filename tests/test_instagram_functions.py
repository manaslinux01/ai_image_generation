import pytest
from unittest.mock import patch, Mock
from src.routers.instagram.functions import post_insta_image,  LinkInstagramException,\
    InstaLengthExceedException, AccessTokenValidationException, AccessTokenDecryptionException,\
    InstagramException

def test_post_insta_image():
    # Test data
    company_id = 1
    social_media_id = "instagram"
    user_id = 123
    campaign_id = 456
    instagram_caption = "Test caption"
    instagram_image_url = "https://example.com/image.jpg"


    mock_session = Mock()
    mock_decrypt_access_token = Mock()
    mock_update_campaign_data = Mock()
    mock_insert_campaign_social_media_mapping = Mock()

    with patch("src.routers.instagram.functions.SessionLocal", return_value=mock_session), \
         patch("src.routers.instagram.functions.decrypt_string", return_value = mock_decrypt_access_token), \
         patch("src.routers.instagram.functions.requests.post") as mock_requests_post, \
         patch("src.routers.instagram.functions.requests.get") as mock_requests_get, \
         patch("src.routers.instagram.functions.update_campaign_data", mock_update_campaign_data), \
         patch("src.routers.instagram.functions.insert_campaign_social_media_mapping", mock_insert_campaign_social_media_mapping):

        mock_requests_post.return_value.status_code = 200
        mock_requests_post.return_value.text = '{"id": "mock_creation_id"}'
        mock_requests_get.return_value.json.return_value = {"permalink": "mock_insta_permalink"}

        post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)
        
        mock_requests_post.return_value.text = '{"error": {"message": "error message"}}'
        with pytest.raises(AccessTokenValidationException):
                post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)
                
        mock_requests_post.return_value.text = '{"id": "mock_creation_id"}'
        instagram_caption = "A" * 33001
        with pytest.raises(InstaLengthExceedException):
                post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)
        
        instagram_caption = "insta caption"
        # Simulating a scenario where social_media.islinked is 0
        with patch("src.routers.instagram.functions.SessionLocal") as mock_session_local:
            mock_session_local.return_value.query.return_value.filter_by.return_value.first.return_value.islinked = 0
            with pytest.raises(LinkInstagramException):
                # Test LinkInstagramException
                post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)
                
        with patch("src.routers.instagram.functions.decrypt_string", side_effect=AccessTokenDecryptionException):
            # Simulating AccessTokenDecryptionException
            with pytest.raises(AccessTokenDecryptionException):
                post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)

        # Simulating a generic exception
        mock_requests_post.side_effect = Exception("Some unexpected error")
        with pytest.raises(InstagramException):
            post_insta_image(company_id, social_media_id, user_id, campaign_id, instagram_caption, instagram_image_url)
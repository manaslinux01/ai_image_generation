import pytest
from unittest.mock import patch, Mock
from src.routers.facebook.functions import fb, decrypt_access_token, LinkFacebookException,\
    AccessTokenDecryptionException, post_graph_api, AccessTokenValidationException,\
    FacebookException, post_fb_image, AccessTokenUnavailableException, ImageUrlException,\
    FBLengthExceedException


def test_decrypt_access_token():
    # Test data
    islinked = 1
    page_access_token = "encrypted_page_access_token"

    # Simulate a successful decryption
    with patch("src.routers.facebook.functions.decrypt_string", return_value="decrypted_page_access_token"):
        result = decrypt_access_token(islinked, page_access_token)

        # Assertions
        assert result == "decrypted_page_access_token"
    
    islinked = 0
    with pytest.raises(LinkFacebookException):
            decrypt_access_token(islinked, page_access_token)
    islinked = 1
    # with patch("your_module.decrypt_string", side_effect=Exception("Simulated decryption error")):
    with pytest.raises(AccessTokenDecryptionException):
            decrypt_access_token(islinked, page_access_token)
            
            
            

def test_post_graph_api():
    # Test data
    page_at = "test_page_at"
    image_bytes = b"image_binary_data"
    facebook_caption = "Test caption"
    facebook_image_url = "https://example.com/image.jpg"
    user_id = 123
    campaign_id = 456
    social_media_id = "facebook"
    company_id = 789

    # Mock the dependencies
    mock_graph_api = Mock()
    mock_update_campaign_data = Mock()
    mock_insert_campaign_social_media_mapping = Mock()

    with patch("src.routers.facebook.functions.fb.GraphAPI", return_value=mock_graph_api), \
         patch("src.routers.facebook.functions.update_campaign_data", mock_update_campaign_data), \
         patch("src.routers.facebook.functions.insert_campaign_social_media_mapping", mock_insert_campaign_social_media_mapping):

        # Configure the mock_graph_api.put_photo to return a Mock object
        mock_put_photo = Mock()
        mock_put_photo.return_value = {"post_id": "mock_post_id"}
        mock_graph_api.put_photo = mock_put_photo

        # Call the function
        post_graph_api(
            page_at, image_bytes, facebook_caption, facebook_image_url, user_id, campaign_id, social_media_id, company_id
        )
        
        # Simulate a Facebook API error
        mock_graph_api.put_photo.side_effect = fb.GraphAPIError("Simulated API error")

        # Call the function and expect an AccessTokenValidationException
        with pytest.raises(AccessTokenValidationException):
            post_graph_api(
                page_at, image_bytes, facebook_caption, facebook_image_url, user_id, campaign_id, social_media_id, company_id
            )
        
        # Simulate an exception during the function execution
        mock_graph_api.put_photo.side_effect = Exception("Simulated exception")

        # Call the function and expect a FacebookException
        with pytest.raises(FacebookException):
            post_graph_api(
                page_at, image_bytes, facebook_caption, facebook_image_url, user_id, campaign_id, social_media_id, company_id
            )



def test_post_fb_image():
    # Test data
    company_id = 1
    social_media_id = "facebook"
    user_id = 123
    campaign_id = 456
    facebook_caption = "Test caption"
    facebook_image_url = "https://example.com/image.jpg"


    mock_decrypt_access_token = Mock()
    mock_requests_get = Mock()
    mock_session = Mock()

    with patch("src.routers.facebook.functions.SessionLocal", return_value=mock_session), \
         patch("src.routers.facebook.functions.decrypt_access_token", mock_decrypt_access_token), \
         patch("src.routers.facebook.functions.requests.get", mock_requests_get),\
         patch("src.routers.facebook.functions.post_graph_api") as mock_post_graph_api:

        # Simulate successful execution
        mock_decrypt_access_token.return_value = "test_page_at"
        mock_requests_get.return_value.status_code = 200
        mock_requests_get.return_value.content = b"image_binary_data"

        post_fb_image(company_id, social_media_id, user_id, campaign_id, facebook_caption, facebook_image_url)
        
        # Ensure that post_graph_api is called with the expected arguments
        mock_post_graph_api.assert_called_with(
            "test_page_at", b"image_binary_data", facebook_caption, facebook_image_url, user_id, campaign_id, social_media_id, company_id
        )
        
        # Simulate successful execution
        mock_decrypt_access_token.return_value = None
        with pytest.raises(AccessTokenUnavailableException):
            post_fb_image(company_id, social_media_id, user_id, campaign_id, facebook_caption, facebook_image_url)
            
        mock_decrypt_access_token.return_value = "test_page_at"
        mock_requests_get.return_value.status_code = 400
        with pytest.raises(ImageUrlException):
            post_fb_image(company_id, social_media_id, user_id, campaign_id, facebook_caption, facebook_image_url)
        
        mock_requests_get.return_value.status_code = 200
        facebook_caption = "A" * 33001
        
        with pytest.raises(FBLengthExceedException):
            post_fb_image(company_id, social_media_id, user_id, campaign_id, facebook_caption, facebook_image_url)
        
        facebook_caption = "Fb caption"
        mock_post_graph_api.side_effect = fb.GraphAPIError("Simulated API error")
        # Call the function and expect a FacebookException
        with pytest.raises(FacebookException):
            post_fb_image(company_id, social_media_id, user_id, campaign_id, facebook_caption, facebook_image_url)
            
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from tests.test_main  import test_client
from fastapi import UploadFile
from io import BytesIO
from src.routers.super_admin.super_admin import save_testimonial, SaveTestimonialException, get_video_resolution,\
    VideoQualityException, VideoResolutionException, upload_product_video, SaveProductException
import datetime


create_access_token = "src.functions.create_access_token"
decode_access_token = "src.functions.decode_jwt"
session_local = 'src.routers.super_admin.super_admin.SessionLocal'
users_id_list = "[1,2,3]"
authorization = "Bearer fake_access_token"

@pytest.fixture
def mock_logger(mocker):
    return mocker.patch('src.routers.super_admin.super_admin.logger', autospec=True)

@pytest.fixture
def mock_s3(mocker):
    return mocker.patch('src.routers.super_admin.super_admin.s3')

def test_save_welcome_email_template_success(test_client, mocker):
    with patch(session_local) as mock_db_session,\
        patch("src.routers.super_admin.super_admin.upload_edited_image_s3", return_value = True):
        # Mock dependencies
        mock_session = mock_db_session.return_value

        # Mock data
        user_id = 1
        # # Create a BytesIO object with fake file content
        fake_file_content = b"<!DOCTYPE html><html><head><title>Fake Template</title></head><body><p>This is a fake email template.</p></body></html>"

        # Mock behavior of the dependencies
        mock_template_type = mock_session.query.return_value.filter.return_value.first.return_value
        mock_template_type.email_template_type_id = 1

        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Call the API endpoint
        # Call the API endpoint with files parameter
        response = test_client.post(
            "/save_welcome_email_template",
            files={"html_template": ("fake_template.html", fake_file_content, "application/octet-stream")},
            data={"user_id": user_id},  # Ensure user_id is a string
            headers=headers
        )

        # Assert the expected behavior
        assert response.status_code == 200
        assert response.json() == {"message": "Welcome email template saved successfully!"}




def test_save_promotional_email_template_success(test_client, mocker):
    with patch(session_local) as mock_db_session,\
        patch("src.routers.super_admin.super_admin.upload_edited_image_s3", return_value = True):
        # Mock dependencies
        mock_session = mock_db_session.return_value

        # Mock data
        user_id = 1
        # # Create a BytesIO object with fake file content
        fake_file_content = b"<!DOCTYPE html><html><head><title>Fake Template</title></head><body><p>This is a fake email template.</p></body></html>"

        # Mock behavior of the dependencies
        mock_template_type = mock_session.query.return_value.filter.return_value.first.return_value
        mock_template_type.email_template_type_id = 2

        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Call the API endpoint
        # Call the API endpoint with files parameter
        response = test_client.post(
            "/save_promotional_email_template",
            files={"html_template": ("fake_template.html", fake_file_content, "application/octet-stream")},
            data={"user_id": user_id},  # Ensure user_id is a string
            headers=headers
        )

        # Assert the expected behavior
        assert response.status_code == 200
        assert response.json() == {"message": "Promotional email template saved successfully!"}



def test_read_promo_list_success(test_client, mocker):
    user_id = 1  # Replace with a valid user ID for testing

    # Mocking the get_promo_code_list_by_id function
    mocker.patch("src.routers.super_admin.super_admin.get_promo_code_list_by_id", return_value=[{"promo_code": "TEST123", "discount": 10}])

    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    headers = {"Authorization": authorization}

    # Make the request to the API endpoint
    response = test_client.get(f"/promo_code_list?user_id={user_id}", headers=headers)

    assert response.status_code == 200
    

@pytest.mark.asyncio
async def test_save_promo_code_success(test_client, mocker):
    payload = {
        "user_id": 1,
        "promo_name": "test",
        "promo_code": "TEST123",
        "days": 30,
        "users_id_list": users_id_list
    }

    with patch(session_local) as mock_session_local:
        # Mocking SessionLocal behavior
        mock_db = mock_session_local.return_value
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}


        # Make the request to the API endpoint
        response = test_client.post("/promo_code", data=payload,  headers = headers)

    assert response.status_code == 200
    assert response.json() == {"message": "Promo code saved successfully", 'promo_id': None}



@pytest.mark.asyncio
async def test_save_promo_code_existing_code(test_client, mocker):
    payload = {
        "user_id": 1,
        "promo_name": "test",
        "promo_code": "TEST123",
        "days": 30,
        "users_id_list": users_id_list
    }

    with patch(session_local) as mock_session_local:
        # Mocking SessionLocal behavior
        mock_db = mock_session_local.return_value
        mock_db.query.return_value.filter.return_value.first.return_value = True
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}

        # Make the request to the API endpoint
        response = test_client.post("/promo_code", data=payload, headers = headers)

    assert response.status_code == 400  # Assuming 400 is the status code for PromoCodeExistException
    assert response.json() == {"detail": "Promo code already exists, Promo code should be unique"}
    


@pytest.mark.asyncio
async def test_promo_code_email_success(test_client, mocker):
    payload = {
        "promo_id": 1,
        "users_id_list": users_id_list
    }

    with patch(session_local) as mock_session_local:
        with patch('src.routers.super_admin.super_admin.send_user_promo_code_email') as mock_send_user_promo_code_email:
            # Mocking SessionLocal behavior
            mock_user = MagicMock()
            mock_user.email = "user@example.com"
            mock_db = mock_session_local.return_value
            mock_db.query.return_value.filter.return_value.first.return_value = mock_user # assuming user and promo exist

            # Mocking send_user_promo_code_email behavior
            mock_send_user_promo_code_email.return_value = True
            mocker.patch(create_access_token, return_value="fake_access_token")
            mocker.patch(decode_access_token, return_value={"sub": "user_id"})
            headers = {"Authorization": authorization}
            # Make the request to the API endpoint
            response = test_client.post("/send_promo_code_email", data=payload, headers = headers)

    assert response.status_code == 200
    assert response.json() == {"message": "Promo code email sent successfully"}



@pytest.mark.asyncio
async def test_promo_code_email_exception(test_client, mocker):
    payload = {
        "promo_id": 1,
        "users_id_list": users_id_list
    }

    with patch(session_local) as mock_session_local:
        # Mocking SessionLocal behavior
        mock_db = mock_session_local.return_value
        mock_db.query.return_value.filter.return_value.first.return_value = True  # assuming user and promo exist
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Make the request to the API endpoint
        response = test_client.post("/send_promo_code_email", data=payload, headers = headers)

    assert response.status_code == 400 
    assert response.json() == {"detail": "Error while sending promo code email"}


@pytest.mark.asyncio
async def test_promo_code_apply_success(test_client, mocker):
    payload = {
        "user_id": 1,
        "promo_code": "TEST123"
    }

    with patch(session_local) as mock_session_local:
         # Mocking SessionLocal behavior
        mock_db = mock_session_local.return_value
        mock_promo_code = MagicMock()  # Mock PromoCode object
        mock_promo_code.promo_id = 1
        mock_promo_code.days = 30
        mock_db.query.return_value.filter.return_value.first.return_value = mock_promo_code
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}

        # Make the request to the API endpoint
        response = test_client.post("/user_promo_code_apply", data=payload, headers = headers)

    assert response.status_code == 200
    assert response.json() == {"message": "Promo code applied. 30 days added to your current subscription successfully"}
    
    

@pytest.mark.asyncio
async def test_promo_code_apply_exception(test_client, mocker):
    payload = {
        "user_id": 1,
        "promo_code": "TEST123"
    }

    with patch(session_local) as mock_session_local:
        mock_db = mock_session_local.return_value
        
        mock_db.query.return_value.filter.return_value.first.return_value = None  
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}

        # Make the request to the API endpoint
        response = test_client.post("/user_promo_code_apply", data=payload, headers = headers)

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid promo code"}
    
    
    
@pytest.mark.asyncio
async def test_get_subscribed_users_list_success(test_client, mocker):
    with patch(session_local) as mock_session_local:
        # Mocking SessionLocal behavior
        mock_db = mock_session_local.return_value
        mock_db.query.return_value.filter.return_value.all.return_value = [
        {"user_id": 1, "email": "test@gmail.com", "subscription_name": "free"},
    ]
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}

            # Make the request to the API endpoint
        response = test_client.get("/get_subscribed_users_list", headers = headers)

    assert response.status_code == 200

# Test case for successfully saving testimonial
@pytest.mark.asyncio
@patch('src.routers.super_admin.super_admin.upload_media_to_s3')
@patch('src.routers.super_admin.super_admin.update_testimonial_details')
async def test_save_testimonial(mock_uploadmediatos3_instance, mock_updatetestimonialdetails_instance, mock_logger, mock_s3):
    # Mock the data
    author_image = MagicMock()
    author_image.filename = "test_image.jpg"
    author_name = "John Doe"
    author_company = "ABC Inc."
    testimonial_content = "Great Product !"
    rating = 5
    userid = 1
    
    # Mocking the dependencies
    mock_uploadmediatos3_instance.return_value = None
    mock_updatetestimonialdetails_instance.return_value = None
    
    # Call the function
    result = await save_testimonial(author_image, author_name, author_company, testimonial_content, rating, userid)
    
    # Assertions
    assert result == {"message": "Testimonial saved successfully!"}
    mock_logger.info.assert_called_with("Testimonial saved successfully!")
    mock_s3.upload_fileobj_assert_called()
    
# Test case for successfully getting save testimonial exception
@pytest.mark.asyncio
@patch('src.routers.super_admin.super_admin.upload_media_to_s3')
@patch('src.routers.super_admin.super_admin.update_testimonial_details')
async def test_savetestimonial_exception(mock_uploadmediatos3_instance, mock_updatetestimonialdetails_instance, mock_logger, mock_s3):
     # Mock the data
    author_image = MagicMock()
    author_image.filename = "test_image.jpg"
    author_name = "John Doe"
    author_company = "ABC Inc."
    testimonial_content = "Great Product !"
    rating = 5
    userid = 1
    
    # Mocking the dependencies
    mock_uploadmediatos3_instance.return_value = None
    mock_updatetestimonialdetails_instance.side_effect = Exception("Database error")
    
    # Call the function
    with pytest.raises(SaveTestimonialException):
        await save_testimonial(author_image, author_name, author_company, testimonial_content, rating, userid)
    
    # Assertions
    mock_logger.error.assert_called_with("Error while saving testimonial: Database error")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for successfully getting video resolution
@pytest.mark.asyncio
async def test_get_video_resolution(mocker):
    # Mocking the dependencies
    video_file = AsyncMock()
    video_file.read.return_value = b'some_fake_video_bytes' # Mocking video content
    
    # Mock imageio.get_reader to return a fake video
    mocker.patch('imageio.get_reader').return_value.__enter__.return_value.get_data.return_value.shape = (1080, 1920, 3)  # 1080p resolution
    
    # Call the function
    result = await get_video_resolution(video_file)
    
    # Assertions
    assert result is True
    
# Test case for successfully getting video quality exception
@pytest.mark.asyncio
async def test_get_videoquality_exception(mocker, mock_logger):
    # Mocking the dependencies
    video_file = AsyncMock()
    video_file.read.return_value = b'some_fake_video_bytes' # Mocking video content
    
    # Mock imageio.get_reader to return a fake video
    mocker.patch('imageio.get_reader').return_value.__enter__.return_value.get_data.return_value.shape = (480, 640, 3)  # 480p resolution
    
    # Call the function
    with pytest.raises(VideoQualityException):
        await get_video_resolution(video_file)
        
    # Assertions
    mock_logger.error.assert_called_with("Expected video with minimum resolution of 720p but received 480p*640p")
        
# Test case for successfully getting video resolution exception
@pytest.mark.asyncio
async def test_get_videoresolution_exception(mocker, mock_logger, mock_s3):
    # Mocking the dependencies
    video_file = AsyncMock()
    video_file.read.return_value = b'some_fake_video_bytes' # Mocking video content
    
    # Mock imageio.get_reader to return a fake video
    mocker.patch('imageio.get_reader').side_effect = Exception("Reader error") 
    
    # Call the function
    with pytest.raises(VideoResolutionException):
        await get_video_resolution(video_file)
        
    # Assertions
    mock_logger.error.assert_called_with("Error while getting the resolution of the video: Reader error")
    
# Test case for successfully uploading product video
@pytest.mark.asyncio
@patch('src.routers.super_admin.super_admin.upload_media_to_s3')
@patch('src.routers.super_admin.super_admin.update_product_details')
@patch('src.routers.super_admin.super_admin.get_video_resolution')
async def test_upload_product_video(mock_uploadmediatos3_instance, mock_uploadproductdetails_instance, mock_getvideoresolution_instance, mock_s3):
     # Mock the data
        product_video = MagicMock()
        product_video.filename = "product_video.mp4"
        product_title = "Test product"
        product_content = "Test product content"
        userid = 1
        
     # Mocking the dependencies
        mock_uploadmediatos3_instance.return_value = None
        mock_uploadproductdetails_instance.return_value = None
        mock_getvideoresolution_instance.return_value = None
        
     # Call the function
        response = await upload_product_video(product_video,product_title,product_content,userid)
        
     # Assertions
        assert response == {"message": "Product video uploaded successfully!"}
        mock_s3.upload_fileobj.assert_called()
        
# Test case for sucessfully getting save product exception
@pytest.mark.asyncio
@patch('src.routers.super_admin.super_admin.upload_media_to_s3')
@patch('src.routers.super_admin.super_admin.update_product_details')
@patch('src.routers.super_admin.super_admin.get_video_resolution')
async def test_get_saveproduct_exception(mock_uploadmediatos3_instance, mock_uploadproductdetails_instance, mock_getvideoresolution_instance, mock_logger, mock_s3):
    # Mock the data
        product_video = MagicMock()
        product_video.filename = "product_video.mp4"
        product_title = "Test product"
        product_content = "Test product content"
        userid = 1
        
     # Mocking the dependencies
        mock_uploadmediatos3_instance.return_value = True
        mock_uploadproductdetails_instance.return_value = None
        mock_getvideoresolution_instance.side_effect = Exception("Database error")
        
     # Call the function
        with pytest.raises(SaveProductException):
            await upload_product_video(product_video, product_title, product_content, userid)
    
      # Assertions
        mock_logger.error.assert_called_with("Error while saving product video: Database error")
        mock_s3.upload_fileobj.assert_called_once()

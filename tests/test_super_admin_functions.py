import pytest
from unittest.mock import patch, MagicMock
from src.routers.super_admin.functions import get_promo_code_list_by_id, PromoCode, datetime,\
    send_user_promo_code_email, send_welcome_email, upload_edited_image_s3, upload_media_to_s3,\
        update_product_details, ProductUpdateException, update_testimonial_details, TestimonialUpdateException
from sqlalchemy.orm import Session
import json

session_local = "src.routers.super_admin.functions.SessionLocal"

@pytest.fixture
def mock_db_session(mocker):
    return mocker.patch('src.routers.super_admin.functions.SessionLocal')

@pytest.fixture
def mock_logger(mocker):
    return mocker.patch('src.routers.super_admin.functions.logger', autospec=True)

@pytest.fixture
def mock_s3(mocker):
    return mocker.patch('src.routers.super_admin.functions.s3')

with open("src/routers/midjourney/ai_config.json", "r") as ai_json_file:
    ai_config = json.load(ai_json_file) 
    
bucket_name = ai_config['aws_bucket_name']

def test_get_promo_code_list_by_id():
    user_id = 1  # Replace with a valid user ID for testing

    # Mocking SessionLocal behavior
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_filter = mock_query.filter.return_value
    mock_filter.all.return_value = []

    with patch(session_local, return_value=mock_db):
        # Call the function under test
        result = get_promo_code_list_by_id(user_id)

        assert result == {"message": "No promo code created yet"}
    
    # Mocking SessionLocal behavior
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_filter = mock_query.filter.return_value
    mock_filter.all.return_value = [
        PromoCode(
            promo_id=1,
            promo_name="Test Promo",
            promo_code="TEST123",
            days=30,
            created_date=datetime(2024, 1, 17)
        )
    ]
    with patch(session_local, return_value=mock_db):
        # Call the function under test
        result = get_promo_code_list_by_id(user_id)

        assert result == [
                {
                    "promo_id": 1,
                    "promo_name": "Test Promo",
                    "promo_code": "TEST123",
                    "days": 30,
                    "created_date": datetime(2024, 1, 17)
                }
            ]

def test_send_user_promo_code_email_success():
    # Call the function under test
    with patch("src.routers.super_admin.functions.requests.get") as mock_requests_get,\
    patch('src.routers.super_admin.functions.subprocess.run') as mock_subprocess_run:
        # Mocking the successful response from requests.get
        mock_requests_get.return_value.status_code = 200
        mock_requests_get.return_value.text = "<html>{promo_code} {days}</html>"
        mock_subprocess_run.return_value = True
        send_user_promo_code_email("TEST123", "30", "test@example.com", "template_url")


def test_send_welcome_email_success():
    with patch("src.routers.super_admin.functions.requests.get") as mock_requests_get,\
    patch('src.routers.super_admin.functions.subprocess.run') as mock_subprocess_run:
        # Mocking the successful response from requests.get
        mock_requests_get.return_value.status_code = 200
        mock_requests_get.return_value.text = "<html>Welcome to Raver!</html>"
        mock_subprocess_run.return_value = True
        # Call the function under test
        send_welcome_email("your_template_url", "test@example.com")
        

@patch('src.routers.super_admin.functions.boto3.client')
def test_upload_edited_image_s3_success(mock_boto3_client):
    # Mocking the successful upload
    mock_s3 = MagicMock()
    mock_boto3_client.return_value = mock_s3

    # Call the function under test
    template_mock = MagicMock()
    template_mock.file = MagicMock()
    result = upload_edited_image_s3(template_mock, "your_key")

    assert result is True
 
# Test case for successfully uploading media to s3   
@patch('src.routers.super_admin.functions.boto3.client')
def test_upload_media_to_s3(mock_boto3_client, mock_logger):
      # Mocking the successfull upload
      mock_s3 = MagicMock()
      mock_boto3_client.return_value = mock_s3

      # Call the function 
      media_mock = MagicMock()
      media_mock.file = MagicMock()
      result = upload_media_to_s3(media_mock, "your_key")
      
      # Assertions
      assert result.startswith(f"https://{bucket_name}.s3.amazonaws.com")
      mock_logger.info.assert_called_with("Media uploaded to S3 successfully!")
      
# Test case for successfully updating product details
def test_update_product_details(mock_db_session, mock_logger, mock_s3):
    # Mock the data
    userid = 1
    product_video_url = 'Testvideo1.mp4'
    product_title = 'Test product'
    product_content = 'Test content'
    
    # Mock database behaviour
    mock_db = MagicMock()
    mock_db_session.return_value = mock_db
    
    # Call the function
    update_product_details(userid, product_video_url, product_title, product_content)
    
    # Assertions
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called()
    mock_logger.info.assert_called_with("Product details saved successfully !")
    mock_db.close.assert_called_once()
    mock_s3.upload_fileobj.assert_called()
     
# Test case for successfully getting product update exception
def test_get_product_update_exception(mock_db_session, mock_s3, mock_logger):
    # Mock the date
    userid = 1
    product_video_url = 'Testvideo1.mp4'
    product_title = 'Test product'
    product_content = 'Test_content'
    
    # Mocking an exception during query execution
    mock_db = MagicMock()
    mock_db.add.side_effect = Exception("Database error")
    mock_db_session.return_value = mock_db

    # Calling the function and asserting the raised exception
    with pytest.raises(ProductUpdateException):
       update_product_details(userid, product_video_url, product_title, product_content)

    # Assertions
    mock_logger.error.assert_called_with("Error while saving product details to database: Database error")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for successfully updating testimonial details
def test_update_testimonial_detailss(mock_db_session, mock_logger, mock_s3):
    # Mock the data
    userid = 1
    author_image_filename = 'authorimage.jpg'
    author_name = 'Test author'
    author_company = 'Test company'
    testimonial_content = 'Test contents'
    rating = 5
    
    # Mock database behaviour
    mock_db = MagicMock()
    mock_db_session.return_value = mock_db
    
    # Call the function
    update_testimonial_details(userid, author_image_filename, author_name, author_company, testimonial_content, rating)
    
    # Assertions
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called()
    mock_logger.info.assert_called_with("Testimonial details saved successfully !")
    mock_db.close.assert_called_once()
    mock_s3.upload_fileobj.assert_called()
    
# Test case for successfully getting testimonial update exception
def test_get_testimonial_update_exception(mock_db_session, mock_logger, mock_s3):
    # Mock the data
    userid = 1
    author_image_filename = 'authorimage.jpg'
    author_name = 'Test author'
    author_company = 'Test company'
    testimonial_content = 'Test contents'
    rating = 5
    
    # Mock database behaviour
    mock_db = MagicMock()
    mock_db.add.side_effect = Exception("Database error")
    mock_db_session.return_value = mock_db
    
    # Call the function
    with pytest.raises(TestimonialUpdateException):
        update_testimonial_details(userid, author_image_filename, author_name, author_company, testimonial_content, rating)
    
    # Assertions
    mock_logger.error.assert_called_with("Error while saving testimonial to database: Database error")
    mock_s3.upload_fileobj.assert_called_once()
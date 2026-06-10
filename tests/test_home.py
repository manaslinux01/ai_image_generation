import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from src.routers.home.home import get_product_videos, ProductDetailsException, get_testimonials, TestimonialDetailsException
import json
from src.schemas import Product, Testimonials

@pytest.fixture
def mock_db_session(mocker):
    return mocker.patch('src.routers.home.home.SessionLocal')

@pytest.fixture
def mock_logger(mocker):
    return mocker.patch('src.routers.home.home.logger', autospec=True)

@pytest.fixture
def mock_s3(mocker):
    return mocker.patch('src.routers.home.home.s3')

with open("src/routers/midjourney/ai_config.json", "r") as ai_json_file:
    ai_config = json.load(ai_json_file) 

bucket_name = ai_config['aws_bucket_name']

# Test case for successfully getting product videos
@pytest.mark.asyncio
async def test_get_product_videos_with_results(mock_db_session, mock_s3, mock_logger):
    # Mocking database behaviour
    mock_query_result = [
        MagicMock(spec=Product),
        MagicMock(spec=Product)
    ]
    mock_query_result[0].configure_mock(product_id=1, product_title="Product 1", product_content="Content 1", product_video="video1.mp4", product_thumbnail="thumbnail1.jpg")
    mock_query_result[1].configure_mock(product_id=2, product_title="Product 2", product_content="Content 2", product_video="video2.mp4", product_thumbnail="thumbnail2.jpg")
    mock_db_session.return_value.query.return_value.filter.return_value.all.return_value = mock_query_result

    # Call the function
    result =  await get_product_videos()

    # Assertions
    assert result ==[
        {
            "product_id": 1,
            "product_title": "Product 1",
            "product_content": "Content 1",
            "product_video": f"https://{bucket_name}.s3.amazonaws.com/product/video1.mp4",
            "product_thumbnail": "thumbnail1.jpg"
        },
        {
            "product_id": 2,
            "product_title": "Product 2",
            "product_content": "Content 2",
            "product_video": f"https://{bucket_name}.s3.amazonaws.com/product/video2.mp4",
            "product_thumbnail": "thumbnail2.jpg"
        }
    ]
    mock_logger.info.assert_called_with("Product details retrieved successfully!")
    mock_s3.upload_fileobj.assert_called_once()

# Test case for product that has no video
@pytest.mark.asyncio
async def test_get_product_video(mock_db_session, mock_s3, mock_logger):
    # Mock database behaviour
    mock_db_session.return_value.query.return_value.filter.return_value.all.return_value = []
    
    # Call the function
    result = await get_product_videos()
    
    # Assertions
    assert result == [{"message": "There are no product videos"}]
    mock_logger.info.assert_called_with("Product details retrieved successfully!")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for sucessfully getting product detail exception
@pytest.mark.asyncio
async def test_get_product_videos_exception(mock_db_session, mock_s3, mock_logger):
    # Mocking an exception during query execution
    mock_db_session.return_value.query.side_effect = Exception("Database error")

    # Calling the function and asserting the raised exception
    with pytest.raises(ProductDetailsException):
       await get_product_videos()

    # Assertions
    mock_logger.error.assert_called_with("Error while getting product details: Database error")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for successfully getting testimonials
@pytest.mark.asyncio
async def test_get_testimonials_success(mock_db_session, mock_s3, mock_logger):
    # Mock database behaviour
    mock_db_query = [
        MagicMock(spec=Testimonials),
        MagicMock(spec=Testimonials)
    ]
    mock_db_query[0].configure_mock(author_name="Author 1", author_company="Company 1", author_image="image1.jpg", testimonial_content="Testcontent 1", rating=5)
    mock_db_query[1].configure_mock(author_name="Author 2", author_company="Company 2", author_image="image2.jpg", testimonial_content="Testcontent 2", rating=4)
    mock_db_session.return_value.query.return_value.filter.return_value.all.return_value = mock_db_query
    
    # Call the function
    response = await get_testimonials()
    
    # Assertions
    assert response == [
        {
            "author_name": "Author 1",
            "author_company": "Company 1",
            "author_image_url": f"https://{bucket_name}.s3.amazonaws.com/author/image1.jpg",
            "testimonial_content": "Testcontent 1",
            "rating": 5
        },
        {
            "author_name": "Author 2",
            "author_company": "Company 2",
            "author_image_url": f"https://{bucket_name}.s3.amazonaws.com/author/image2.jpg",
            "testimonial_content": "Testcontent 2",
            "rating": 4
        }
    ]
    mock_logger.info.assert_called_with("Testimonials retrieved successfully!")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for no testimonials
@pytest.mark.asyncio
async def test_get_testimonials(mock_db_session, mock_s3, mock_logger):
    # Mock database behaviour
    mock_db_session.return_value.query.return_value.filter.return_value.all.return_value = []
    
    # Call the function
    response = await get_testimonials()
    
    # Assertions
    assert response == [{"message": "There are no testimonials"}]
    mock_logger.info.assert_called_with("Testimonials retrieved successfully!")
    mock_s3.upload_fileobj.assert_called_once()
    
# Test case for successfully getting testimonial detail exception
@pytest.mark.asyncio
async def test_get_testimonials_exception(mock_db_session, mock_s3, mock_logger):
    # Mocking an exception during query execution
    mock_db_session.return_value.query.side_effect = Exception("Database error")

    # Calling the function and asserting the raised exception
    with pytest.raises(TestimonialDetailsException):
       await get_testimonials()

    # Assertions
    mock_logger.error.assert_called_with("Error while getting testimonial details: Database error")
    mock_s3.upload_fileobj.assert_called_once()
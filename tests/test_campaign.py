from tests.test_main  import test_client
from unittest.mock import patch, MagicMock, Mock
from src.routers.campaign.campaign import  EditImageSavingException,\
         save_user_color,AddColorException, get_user_color, RetrieveColorException, Post
import pytest
from src.schemas import Colors, Campaign
from datetime import datetime



create_access_token = "src.functions.create_access_token"
decode_access_token = "src.functions.decode_jwt"
authorization = "Bearer fake_access_token"
session_local = "src.routers.campaign.campaign.SessionLocal"


@pytest.fixture
def mock_db(mocker):
    return mocker.patch(session_local)


@pytest.fixture
def mock_logger(mocker):
    return mocker.patch('src.routers.campaign.campaign.logger', autospec=True)

@pytest.fixture
def mock_s3(mocker):
    return mocker.patch('src.routers.campaign.campaign.s3')

def test_delete_campaign(mock_db, test_client, mocker):
    # Mocking the database query and logger
    mock_db.return_value.query.return_value.filter_by.return_value.update.return_value.rowcount = 1

    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    campaign_id = 1 
    headers = {"Authorization": authorization}
    response =  test_client.delete(
        f"/delete_campaigns/{campaign_id}", 
        headers=headers)
    assert response.status_code == 200
    assert response.json() == {"message": "Campaign deleted"}



def test_get_remaining_credits(test_client, mocker):
    # Replace with valid user_id for testing
    user_id = 123

    # Mocking the get_remain_credits function
    with patch("src.routers.campaign.campaign.get_remain_credits") as mock_get_remain_credits:
        # Set the return value for the mocked function
        mock_get_remain_credits.return_value = 42
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Test successful case
        response = test_client.get(
            f"/get_remaining_credits?user_id={user_id}",
            headers = headers
            )
        assert response.status_code == 200
        assert response.json() == 42
        

def test_image_conversion_endpoint(test_client, mocker):
    # Replace with valid campaign_id and image_url for testing
    campaign_id = 123
    image_url = "https://example.com/image.jpg"

    # Mocking the convert_image_format function
    with patch("src.routers.campaign.campaign.convert_image_format") as mock_convert_image_format:
        # Set the return value for the mocked function
        mock_convert_image_format.return_value = "base64_encoded_image"
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Test successful case
        response = test_client.post(
            "/image_conversion",
            data={"campaign_id": campaign_id, "image_url": image_url},
            headers = headers
        )
        assert response.status_code == 200
        assert response.text == '"base64_encoded_image"'


def test_save_edited_images_endpoint(test_client, mocker):
    # Replace with valid data for testing
    image_filename = "image1.png"
    company_id = 123
    campaign_id = 456
    fake_image = "fake_image_content"

    # Mocking the upload_edited_image_s3 function
    with patch("src.routers.campaign.campaign.upload_edited_image_s3") as mock_upload_edited_image_s3:
        # Set the return value for the mocked function
        mock_upload_edited_image_s3.return_value = "https://example.com/edited_image1.png"

        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        # Test successful case
        response = test_client.post(
            "/save_edited_images",
            files={"image": (image_filename , fake_image, "image/png")},
            data={
                "image_filename": image_filename,
                "company_id": company_id,
                "campaign_id": campaign_id,
            },
            headers= headers
        )
        assert response.status_code == 200
        assert response.json() == {
            "message": "Your changes are saved successfully!",
            "edited_image_details": [{"name": "edited_image1.png", "path": "https://example.com/edited_image1.png"}],
        }
        
        # Test case where upload_edited_image_s3 raises an exception
    with patch("src.routers.campaign.campaign.upload_edited_image_s3") as mock_upload_edited_image_s3:
        # Set the mocked function to raise EditImageSavingException
        mock_upload_edited_image_s3.side_effect = EditImageSavingException()
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": authorization}
        response = test_client.post(
            "/save_edited_images",
            files={"image": (image_filename , fake_image, "image/png")},
            data={
                "image_filename": image_filename,
                "company_id": company_id,
                "campaign_id": campaign_id,
            },
             headers= headers
        )
        assert response.status_code == 400



# Test case for successfully adding color to user
@pytest.mark.asyncio
async def test_save_usercolor_success(mock_db, mock_logger, mock_s3):
    # Mock the data
    userid = '1'
    colorcode = '#FFFFF'
    
    # Mock database session behaviour
    mock_db_session = MagicMock()
    mock_db.return_value = mock_db_session
    
    # Call the function
    response =  await save_user_color(userid, colorcode)
    
    # Assertions
    assert response == {"message": f"Color added successfully to user : {userid}"}
    mock_logger.info.assert_called_with(f"Color added successfully to user : {userid}")
    mock_s3.upload_fileobj.assert_called()

# Test case for exception during color addition
@pytest.mark.asyncio
async def test_save_usercolor_exception(mock_db, mock_logger, mock_s3):
    # Mock data
    userid = 1
    colorname = '#FFFFFF'
    
    # Mocking an exception during database operation
    mock_db.return_value.add.side_effect = Exception("Database error")
    
    # Calling the function and asserting the raised exception
    with pytest.raises(AddColorException):
        await save_user_color(userid, colorname)
    
    # Assertions
    mock_logger.error.assert_called_with("Error occurred while processing : Database error")
    mock_s3.upload_fileobj.assert_called() 
    
 # Test case for successfully reteriving color
@pytest.mark.asyncio
async def test_get_usercolor_success(mock_db, mock_s3, mock_logger):
    # Mock the data
    userid = '1'
    
    # Mock database behaviour
    mock_color_instance = MagicMock(spec=Colors)
    mock_color_instance.color_code = '#FFFFFF'
    mock_db.return_value.query.return_value.filter.return_value.all.return_value = [mock_color_instance]
    
    # Call the function
    result = await get_user_color(userid)
    
    # Assertions
    assert result == {"color_code": ['#FFFFFF']}
    mock_logger.info.assert_called_with(f"Color reterived successfully for user : {userid}")
    mock_s3.upload_fileobj.assert_called()
    
# Test case for user with no color
@pytest.mark.asyncio
async def test_get_usercolor(mock_db, mock_s3, mock_logger):
    # Mock the date
    userid = '1'
    
    # Mock the database behaviour
    mock_db.return_value.query.return_value.filter.return_value.all.return_value = []
    
    # Call the function
    result = await get_user_color(userid)
    
    # Assertions
    assert result ==  {"color_code" : []}
    mock_logger.info.assert_called_with(f"User {userid} has not choosen any color")
    mock_s3.upload_fileobj.assert_called()
    

@pytest.mark.asyncio
async def test_get_usercolor_exception(mock_db, mock_logger, mock_s3):
    # Mock the data
    userid = '1'
    
    # Mocking an exception during database operation
    mock_db.return_value.query.return_value.filter.return_value.all.side_effect = Exception("Database error")
    
    # Calling the function and asserting the raised exception
    with pytest.raises(RetrieveColorException):
        await get_user_color(userid)
        
    # Assertions
    mock_logger.error.assert_called_with(f"Color not reterived for user {userid} : Database error")
    mock_s3.upload_fileobj.assert_called()
    
    
def test_image_list(test_client, mocker):
    campaign_id = 1  # Provide a valid campaign_id
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    headers = {"Authorization": authorization}

    # Mocking responses
    mock_db = MagicMock()
    mock_campaign = Campaign(campaign_id=campaign_id, company_id=1)
    mock_db.query.return_value.filter.return_value.first.return_value = mock_campaign
    mock_get_campaign_images_from_s3 = MagicMock(return_value="base_64")

    with patch(session_local, return_value=mock_db), \
            patch('src.routers.campaign.campaign.get_campaign_images_from_s3', mock_get_campaign_images_from_s3):

        response = test_client.post("/show_images",
                                    data={"campaign_id": campaign_id},
                                    headers=headers
                                    )
        
        # Assertions
        assert response.status_code == 200
        assert response.json() == {"s3_image_list": "base_64"}
        mock_db.query.assert_called_once()
        mock_get_campaign_images_from_s3.assert_called_once_with(campaign_id, 1)
        


def test_post_creation(test_client, mocker):
    user_id = 1  # Provide a valid user_id
    campaign_id = 1  # Provide a valid campaign_id
    social_media_id = 1  # Provide a valid social_media_id
    caption = "Test caption"
    image_url = "image.jpg"

    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": user_id})
    headers = {"Authorization": authorization}

    # Mocking responses
    mock_db = MagicMock()
    mock_post = MagicMock(spec=Post)
    mock_post.post_id = 123
    mock_db.add.return_value = mock_post
    mock_db.commit.return_value = None
    mock_db.refresh.return_value = None


    with patch(session_local, return_value=mock_db), \
            patch('src.routers.campaign.campaign.Post', return_value=mock_post):

        response = test_client.post("/add_post",
                                    data={
                                        "user_id": user_id,
                                        "campaign_id": campaign_id,
                                        "social_media_id": social_media_id,
                                        "caption": caption,
                                        "image_url": image_url,
                                    },
                                    headers=headers
                                    )
        
        # Assertions
        assert response.status_code == 200
        assert response.json() == {"message": "Post added successfully", "post_id": 123}
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()



def test_post_deletion(mock_db, test_client, mocker):
    # Mocking the database query and logger
    mock_db.return_value.query.return_value.filter_by.return_value.update.return_value.rowcount = 1

    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    post_id = 1 
    headers = {"Authorization": authorization}
    response =  test_client.delete(
         f"/delete_post/{post_id}",
        headers=headers)
    assert response.status_code == 200
    assert response.json() == {"message": "Post deleted successfully"}


def test_campaign_info(mock_db, test_client, mocker):
    mock_campaign = Campaign(campaign_id=1, name="Campaign 1", product_info="Product Info 1", optional_info="Optional Info 1")
    # Set the return value for the mocked database query
    mock_db.return_value.query.return_value.filter.return_value.first.return_value = mock_campaign

    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    headers = {"Authorization": authorization}
    campaign_id = 1
    response = test_client.get(
        f"/show_campaign_info/{campaign_id}",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json() == {
        "campaign_name": "Campaign 1",
        "product_info": "Product Info 1",
        "optional_info": "Optional Info 1"
    }

def test_edit_post(test_client, mocker, mock_db):
    mock_session = Mock()
    mock_commit = Mock()
    mock_session.commit = mock_commit
    mocker.patch(session_local, return_value=mock_session)
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})
    headers = {"Authorization": authorization}
    response = test_client.post(
        "/edit_post",
        data = {
            "user_id": 1,
            "post_id": 1,
            "social_media_id": 1,
            "caption": "test caption",
            "image_filename": "test.jpg"
        },
        headers = headers
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Post edited successfully"}
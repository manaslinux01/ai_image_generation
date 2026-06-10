from datetime import datetime, timedelta
from unittest.mock import patch, Mock, MagicMock
from sqlalchemy.orm import Session
from src import functions
from src.functions import logger, User, Campaign, UserCreditUpdate, dalle_image_generation, split_images,\
    convert_image_format, S3RetrivalException, Base64ConversionException, receive_discord_message,\
    dalle_s3_upload, clean_up_s3_folders, upload_image_s3, get_campaign_images_from_s3, upload_edited_image_s3,\
    get_user_details_by_id, get_user_campaign_list, chatgpt_conversation
    
from src.routers.auth.authexceptions import PasswordResetLinkUsedException, UserNotFoundException, PasswordResetLinkExpiredException, PasswordResetMailNotSendException
from src.routers.campaign.campaign_exceptions import CampaignNotFoundException
from src.routers.midjourney.mj_exceptions import DiscordException, DiscordVersionException, DalleException
from urllib.parse import urlunparse
import json
import pytest
import requests
import pandas as pd
import subprocess
import requests_mock
import io
from PIL import Image
from src.functions import openai


# Define some sample data and expires_delta for testing
sample_data = {"user_id": 123, "username": "testuser"}
sample_expires_delta = timedelta(minutes=30)

# Define the SECRET_KEY and ALGORITHM used in your actual implementation
SECRET_KEY = "your_secret_key"
ALGORITHM = "HS256"

with open("src/routers/midjourney/ai_config.json", "r") as ai_json_file:
    ai_config = json.load(ai_json_file) 

bucket_name = ai_config['aws_bucket_name']
waiting_to_start_msg = 'Waiting to start'
func_session_local = 'src.functions.SessionLocal'
func_logger = 'src.functions.logger'
func_retrive_messages = 'src.functions.retrieve_messages'
func_datetime = 'src.functions.datetime'
mj_bot_username = 'Midjourney Bot'

mock_get_route = 'src.functions.requests.get'
mock_read_credentials_route = 'src.functions.read_aws_credentials_from_s3'
mock_boto3_client_route = 'src.functions.boto3.client'
mock_convert_image_format_route = 'src.functions.convert_image_format'

@pytest.fixture
def mock_logger(mocker):
    return mocker.patch("src.functions.logger.error")

@pytest.fixture
def mock_jwt(mocker):
    return mocker.patch("src.functions.jwt.decode")

@pytest.fixture
def mock_s3(mocker):
    return mocker.patch("src.functions.s3.upload_fileobj")

class MockCampaign:
    def __init__(self, company_id, campaign_id, platform_img_url=None):
        self.company_id = company_id
        self.campaign_id = campaign_id
        self.platform_img_url = platform_img_url

def test_dalle_s3_upload():
    with patch(mock_read_credentials_route) as mock_aws_credentials,\
        patch('src.functions.clean_up_s3_folders') as mock_clean_up,\
        patch(mock_boto3_client_route) as mock_boto3_client,\
        patch('src.functions.requests.get') as mock_requests_get:

        # Mocking data
        image_urls = ['https://testexample.com/image1.png', 'https://testexample.com/image2.png']
        prefix = 'test_prefix'

        # Mocking responses
        mock_clean_up.return_value = None
        mock_aws_credentials.return_value = ('mock_access_key', 'mock_secret_key')

        # Mocking boto3 S3 client
        mock_s3_client = mock_boto3_client.return_value
        mock_s3_client.upload_fileobj.side_effect = lambda x, y, z: f"mocked_upload_path/{z}"

        # Mocking response from requests.get
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'mock_image_data'
        mock_requests_get.return_value = mock_response


        # Mocking datetime.utcnow
        mock_datetime_utcnow = Mock()
        mock_datetime_utcnow.return_value = datetime(2022, 1, 1)  # Set a specific datetime for testing
        with patch('src.functions.datetime', Mock(utcnow=mock_datetime_utcnow)):
            # Call the function to be tested
            result = dalle_s3_upload(image_urls, prefix)

            expected_names = ["sub_image_1.png", "sub_image_2.png"]

            for image_info in result:
                assert image_info["name"] in expected_names


def test_receive_discord_message_success():
    with patch('src.functions.collect_results') as mock_collect_results,\
        patch('src.functions.downloading_results') as mock_downloading_results:
        prompt = "Your prompt here"
        prefix = "Your prefix here"

        # Mock the collect_results function to return a DataFrame with some data
        mock_collect_results.return_value = pd.DataFrame({
            'prompt': [prompt],
            'url': ['https://example.com/testimage.jpg'],
            'filename': ['image.jpg'],
            'is_downloaded': [0]
        })

        # Mock the downloading_results function to return some result
        mock_downloading_results.return_value = "Downloaded successfully"

        result = receive_discord_message(prompt, prefix)
        assert result == "Downloaded successfully"



def test_get_user_details_by_id():
    with patch(func_session_local) as mock_session_local:
        # Mock the database session and query
        mock_db_instance = MagicMock()
        mock_db_instance.query.return_value.join.return_value.join.return_value.filter.return_value.group_by.return_value.all.return_value = [
            # Mock a row of results, adjust as needed
            MagicMock(
                user_id=1,
                company_id=1,
                email='test1@example.com',
                profile_image_url='test_image.jpg',
                name='Test Company',
                website='https://www.example.com',
                description='Test Company Description',
                social_media_ids='1,2,3',
                islinked='1,0,1',
                fb_page_name='Test Facebook Page',
                twitter_username='TestTwitter',
                insta_username='TestInstagram'
            )
        ]

        mock_session_local.return_value = mock_db_instance

        # Call the function with sample arguments
        result = get_user_details_by_id(user_id=1, company_id=1)

        # Assertions to verify the expected output
        assert result['user_id'] == 1
        assert result['company_id'] == 1
        assert result['email'] == 'test1@example.com'
        


def test_get_user_campaign_list():
    with patch(func_session_local) as mock_session_local:
        # Mock the database session and query
        mock_db_instance = MagicMock()

        # Mock the first query (campaigns)
        mock_db_instance.query.return_value.filter.return_value.order_by.return_value.limit.return_value.offset.return_value.all.return_value = [
            # Mock a row of campaign results, adjust as needed
            MagicMock(
                campaign_id=1,
                name='Test Campaign 1',
                status=1,
                created_date='2024-01-24'
            ),
        ]

        # Mock the second query (total)
        mock_db_instance.query.return_value.filter.return_value.count.return_value = 2  # Adjust as needed

        mock_session_local.return_value = mock_db_instance

        # Call the function with sample arguments
        campaign_details, total = get_user_campaign_list(user_id=1, page=1, page_size=10)

        
        assert len(campaign_details) == 1
        assert total == 2





def test_get_campaign_images_from_s3_success():
    with patch(mock_read_credentials_route) as mock_read_aws_credentials,\
            patch('src.functions.boto3.resource') as mock_boto3_resource,\
            patch(mock_convert_image_format_route) as mock_convert_image_format:
        # Mocking data
        campaign_id = 'test_campaign'
        company_id = 'test_company'

        # Mocking responses
        mock_read_aws_credentials.return_value = ('mock_access_key', 'mock_secret_key')
        mock_bucket = mock_boto3_resource.return_value.Bucket.return_value
        mock_objects = mock_bucket.objects.filter.return_value
        mock_objects.__iter__.return_value = [Mock(key='company_id=test_company/campaign_id=test_campaign/image1.png'),
                                              Mock(key='company_id=test_company/campaign_id=test_campaign/image2.png')]
        mock_convert_image_format.side_effect = lambda x: f"base64_{x}"
        # Call the function to be tested
        result = get_campaign_images_from_s3(campaign_id, company_id)

        # Assertions
        mock_read_aws_credentials.assert_called_once()
        mock_boto3_resource.assert_called_once_with('s3', aws_access_key_id='mock_access_key', aws_secret_access_key='mock_secret_key')
        mock_bucket.objects.filter.assert_called_once_with(Prefix=f"company_id={company_id}/campaign_id={campaign_id}")
        assert result == [
            f"base64_https://{bucket_name}.s3.amazonaws.com/company_id=test_company/campaign_id=test_campaign/image1.png",
            f"base64_https://{bucket_name}.s3.amazonaws.com/company_id=test_company/campaign_id=test_campaign/image2.png"
        ]



def test_upload_edited_image_s3_success():
    with patch(mock_read_credentials_route) as mock_read_aws_credentials,\
        patch(mock_boto3_client_route) as mock_boto3_client,\
        patch(mock_convert_image_format_route) as mock_convert_image_format:
        # Mocking data
        image_file = Mock()
        key = 'test_key'

        # Mocking responses
        mock_read_aws_credentials.return_value = ('mock_access_key', 'mock_secret_key')

        # Call the function to be tested
        result = upload_edited_image_s3(image_file, key)

        # Assertions
        mock_read_aws_credentials.assert_called_once()
        mock_boto3_client.assert_called_once_with('s3', aws_access_key_id='mock_access_key', aws_secret_access_key='mock_secret_key')
        s3_edited_img_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
        mock_convert_image_format.assert_called_once_with(s3_edited_img_url)

        assert result == mock_convert_image_format.return_value


def test_clean_up_s3_folders():
    with patch(mock_read_credentials_route) as mock_read_aws_credentials_from_s3,\
        patch('src.functions.boto3.resource') as mock_boto3_resource:
        # Mocking data
        bucket_name = 'test_bucket'
        prefix = 'test_prefix'

        # Mocking responses
        mock_read_aws_credentials_from_s3.return_value = ('mock_access_key', 'mock_secret_key')

        # Mocking boto3 S3 resource
        mock_s3_resource = mock_boto3_resource.return_value

        # Mocking S3 bucket and objects
        mock_bucket = Mock()
        mock_s3_resource.Bucket.return_value = mock_bucket
        mock_objects = [Mock(key=f"{prefix}/file1.txt"), Mock(key=f"{prefix}/file2.txt")]
        mock_bucket.objects.filter.return_value = mock_objects

        # Call the function to be tested
        clean_up_s3_folders(bucket_name, prefix)

        # Assertions
        mock_s3_resource.Bucket.assert_called_once_with(bucket_name)
        mock_bucket.objects.filter.assert_called_once_with(Prefix=prefix)

        # Verify that delete method was called for each object
        for mock_object in mock_objects:
            mock_object.delete.assert_called_once()



def test_upload_image_s3():
    with patch(mock_read_credentials_route) as mock_read_aws_credentials_from_s3,\
    patch('src.functions.clean_up_s3_folders') as mock_clean_up_s3,\
    patch(mock_boto3_client_route) as mock_boto3_client, \
    patch(mock_convert_image_format_route) as mock_convert_image_format:
        # Mocking data
        sub_images = [Mock(), Mock()]  # Replace with actual image objects
        prefix = 'test_prefix'


        # Mocking responses
        mock_read_aws_credentials_from_s3.return_value = ('mock_access_key', 'mock_secret_key')
        
        # Mocking boto3 S3 client
        mock_s3_client = mock_boto3_client.return_value

        # Mocking S3 upload_fileobj
        def upload_fileobj_mock(sub_image_io, b_name, key):
            return f"https://{b_name}.s3.amazonaws.com/{key}"

        mock_s3_client.upload_fileobj.side_effect = upload_fileobj_mock
        
        mock_convert_image_format.side_effect = "base_64"
        
        # Call the function to be tested
        result = upload_image_s3(sub_images, prefix)
        mock_clean_up_s3.assert_called_once_with(bucket_name, prefix)
        assert len(result) == len(sub_images)
        



def test_convert_image_format_success():
    with patch(mock_get_route) as mock_get:
        # Mocking a successful response
        mock_get.return_value.status_code = 200
        mock_get.return_value.content = b'Some binary image test data'

        result = convert_image_format('https://example.com/image.jpg')
        assert result is not None

        
def test_convert_image_base64_exception():
    with patch(mock_get_route) as mock_get:
        # Mocking a successful response
        mock_get.return_value.status_code = 200
        mock_get.return_value.content = b'Some binary image data'

        # Mocking a failure during base64 conversion
        with patch('src.functions.base64.b64encode') as mock_b64encode:
            mock_b64encode.side_effect = Base64ConversionException()

            # Verify that Base64ConversionException is raised
            with pytest.raises(Base64ConversionException):
                convert_image_format('https://example.com/image.jpg')


def test_convert_image_format_failed_fetch():
    with patch(mock_get_route) as mock_get:
        # Mocking a failed response
        mock_get.return_value.status_code = 404

        with pytest.raises(S3RetrivalException):
            convert_image_format('https://example.com/nonexistent.jpg')


        
        
def test_dalle_image_generation():
    with patch('src.functions.openai.Image.create') as mock_openai_image_create,\
        patch('src.functions.dalle_s3_upload') as mock_dalle_s3_upload:
        # Mock data
        image_prompt = 'A test prompt for DALL-E image generation.'
        prefix = 'test_prefix'
        example_url = "https://example.com/"
        # Mock responses
        mock_openai_image_create.return_value = {
            'data': [
                {'url': f'{example_url}image1.png'},
                {'url': f'{example_url}image2.png'},
                {'url': f'{example_url}image3.png'},
                {'url': f'{example_url}image4.png'}
            ]
        }
        mock_dalle_s3_upload.return_value = [
            {'name': 'sub_image_1.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_1_123456789.png'},
            {'name': 'sub_image_2.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_2_123456789.png'},
            {'name': 'sub_image_3.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_3_123456789.png'},
            {'name': 'sub_image_4.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_4_123456789.png'}
        ]

        # Call the function
        result = dalle_image_generation(image_prompt, prefix)

        assert result ==  [
            {'name': 'sub_image_1.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_1_123456789.png'},
            {'name': 'sub_image_2.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_2_123456789.png'},
            {'name': 'sub_image_3.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_3_123456789.png'},
            {'name': 'sub_image_4.png', 'path': 'https://test_bucket.s3.amazonaws.com/test_prefixsub_image_4_123456789.png'}
        ]


def test_split_images():
    # Mock data
    image_url = 'https://example.com/test_image.jpg'
    
    # Mock response for requests.get
    mock_response_content = b'Some binary image data'
    
    # Create a mock response object
    mock_response = Mock()
    mock_response.content = mock_response_content
    
    with requests_mock.Mocker() as m:
        # Mock the requests.get call
        m.get(image_url, content=mock_response_content)
        
        # Mock PIL's Image.open method
        with patch('PIL.Image.open') as mock_image_open:
            # Create a mock Image object
            mock_image = Mock(spec=Image.Image)
            mock_image.size = (100, 100)  # Set some dummy size
            
            # Configure the Image.open method to return the mock Image object
            mock_image_open.return_value = mock_image
            
            # Call the function
            result = split_images(image_url)

            # Assert that the result contains four images
            assert len(result) == 4
        
        
        
def test_create_access_token_success(mock_logger):
    data = {"user_id": 123, "username": "testuser"}
    expires_delta = timedelta(minutes=30)

    functions.create_access_token(data, expires_delta)
    mock_logger.assert_not_called()


def test_create_access_token_exception(mocker):
    mock_jwt = mocker.patch("src.functions.jwt.encode")
    mock_logger = mocker.patch("src.functions.logger.error")
    mock_s3_upload = mocker.patch("src.functions.s3.upload_fileobj")

    mock_jwt.side_effect = Exception("Access token exception")

    with pytest.raises(Exception, match="Access token exception"):
        functions.create_access_token({"user_id": 123}, timedelta(minutes=30))

    mock_logger.assert_called_once_with("Error while creating access token!")
    mock_s3_upload.assert_called_once()


def test_decode_jwt_valid_token(mock_jwt, mock_logger, mock_s3):
    mock_jwt.return_value = {"exp": int((datetime.utcnow() + timedelta(minutes=30)).timestamp())}
    
    functions.decode_jwt("valid_token")

    mock_logger.assert_not_called()
    mock_s3.assert_not_called()


def test_decode_jwt_invalid_token(mock_jwt, mock_logger, mock_s3):
    mock_jwt.side_effect = Exception("Test invalid token exception")

    result = functions.decode_jwt("invalid_token")

    assert result == {}
    mock_logger.assert_called_once()
    mock_s3.assert_called_once()


def test_get_completion_percentage_valid():
    message = {'content': 'The completion is 50%'}
    result = functions.get_completion_percentage(message)
    assert result == '50%'


def test_get_completion_percentage_no_match():
    message = {'content': 'No completion percentage in this message'}
    result = functions.get_completion_percentage(message)
    assert result == 'unknown status'


def test_generate_image_path_with_url():
    with patch(mock_convert_image_format_route) as mock_convert_image_format:
        campaign = MockCampaign(company_id=1, campaign_id=100, platform_img_url='image.jpg')
        platform = 'platform'
        mock_convert_image_format.return_value = "base_64"
        
        result = functions.generate_image_path(campaign, platform)
        
        expected_path = f"https://{bucket_name}.s3.amazonaws.com/company_id={campaign.company_id}/campaign_id={campaign.campaign_id}/{campaign.platform_img_url}"
        mock_convert_image_format.assert_called_once_with(expected_path)
        assert result == "base_64"


def test_get_message_details_with_png():
    message = {
        'attachments': [{'filename': 'image1.png', 'url': 'https://example.com/image1.png'}],
        'content': 'Message content'
    }
    
    result = functions.get_message_details(message)
    
    expected_url = 'https://example.com/image1.png'
    expected_filename = 'image1.png'    
    assert result == (expected_url, expected_filename)


def test_update_user_profile_picture(mocker):
    mock_session = mocker.MagicMock(spec=Session)
    mocker.patch(func_session_local, return_value=mock_session)

    mock_user = User(user_id=1, profile_image_url="old_url")
    mock_session.query().filter().first.return_value = mock_user

    result = functions.update_user_profile_picture(user_id=1, profile_pic_url="new_url")

    assert result is True
    assert mock_user.profile_image_url == "new_url"
    assert mock_user.modified_by == 1
    assert mock_user.modified_date is not None

    mock_session.commit.assert_called_once()


def test_get_user_details_by_id_not_found(mocker):
    mock_session = mocker.MagicMock(spec=Session)
    mocker.patch(func_session_local, return_value=mock_session)

    mock_session.query.return_value.join.return_value.join.return_value.filter.return_value.group_by.return_value.all.return_value = []

    result = functions.get_user_details_by_id(user_id=1, company_id=1)
    assert result == {"message": "User not found"}


def test_update_password_success():
    with patch(func_session_local) as mock_session:
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = Mock(user_id=1, flags=0)
        mock_session.return_value.query.return_value = mock_query

        with patch(func_logger) as mock_logger:
            functions.update_password(userid=1, newpassword='new_password')

            mock_logger.info.assert_any_call("Password has been encrypted")
            mock_logger.info.assert_any_call("Updating the new password in database...")
            mock_logger.info.assert_any_call("Password changed successfully!")


def test_update_password_link_used_exception():
    with patch(func_session_local) as mock_session:
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = Mock(user_id=1, flags=1)
        mock_session.return_value.query.return_value = mock_query

        with patch(func_logger) as mock_logger:
            with pytest.raises(PasswordResetLinkUsedException):
                functions.update_password(userid=1, newpassword='new_password')

            mock_logger.error.assert_called_once_with("Error: The password reset has already been used!")



def test_get_discord_image_status():
    with patch(func_retrive_messages) as mock_retrieve_messages:
        with patch('src.functions.get_current_status') as mock_get_current_status:
            sample_messages = [
                {
                    'id': 1,
                    'author': {'username': mj_bot_username},
                    'content': '**Prompt1** -- Status1'
                },
                {
                    'id': 2,
                    'author': {'username': mj_bot_username},
                    'content': '**Prompt2** -- Status2'
                },
                {
                    'id': 3,
                    'author': {'username': 'Another Bot'},
                    'content': '**Prompt3** -- Status3'
                }
            ]

            mock_get_current_status.side_effect = ['Status1', 'Status2']
            mock_retrieve_messages.return_value = sample_messages

            result = functions.get_discord_image_status(user_prompt='Prompt1')
            assert result.equals(pd.DataFrame({'prompt': ['Prompt1'], 'status': ['Status1']}, index=[1]))

            mock_get_current_status.assert_called_once_with(sample_messages[0])


def test_get_current_status_with_png_attachment():
    message = {
        'attachments': [{'filename': 'new_image.png'}]
    }
    result = functions.get_current_status(message)
    assert result == '99.9%'


def test_get_current_status_waiting_to_start():
    message = {
        'attachments': [],
        'content': '(Waiting to start)'
    }
    result = functions.get_current_status(message)
    assert result == 'Waiting to start'


def test_get_image_status_with_empty_list():
    with patch('src.functions.get_discord_image_status') as mock_get_discord_image_status:
        mock_get_discord_image_status.return_value = pd.DataFrame(columns=['prompt', 'status'])
        result = functions.get_image_status(user_prompt='some_prompt')
        assert result == [waiting_to_start_msg]


def test_get_image_status_exception_handling():
    with patch('src.functions.get_discord_image_status') as mock_get_discord_image_status:
        mock_get_discord_image_status.side_effect = Exception("Some error message")

        with patch.object(logger, "error") as mock_logger:
            result = functions.get_image_status(user_prompt='some_prompt')
            assert result == [waiting_to_start_msg]
            mock_logger.assert_called_once_with("Error while getting image status: Some error message")


def test_get_user_id_user_found():
    with patch(func_session_local) as mock_session:
        mock_query = mock_session.return_value.query
        mock_query.return_value.filter.return_value.first.return_value = MagicMock(user_id=123)

        result = functions.get_user_id(url='some_reset_link')
        assert result == 123


def test_get_user_id_user_not_found():
    # Mocking the SessionLocal and the query method to return None (user not found)
    with patch(func_session_local) as mock_session:
        mock_query = mock_session.return_value.query
        mock_query.return_value.filter.return_value.first.return_value = None

        # Mocking the logger.error method
        with patch.object(logger, 'error') as mock_logger_error:
            # Call the function with a specific URL
            with pytest.raises(UserNotFoundException):
                functions.get_user_id(url='some_reset_link')

            # Assert that the logger.error method was called
            assert mock_logger_error.called_once_with("Error: No user associated with this user id")


def test_check_url_validity_expired_link():
    with patch('src.functions.urlparse') as mock_urlparse, \
            patch(func_datetime) as mock_datetime:

        mock_urlparse.return_value.query = 'time=1000000000'
        mock_datetime.fromtimestamp.return_value = datetime(2001, 9, 9, 12, 34, 56)
        mock_datetime.utcnow.return_value = datetime(2022, 6, 1, 13, 0, 0)

        with patch.object(logger, 'error') as mock_logger_error:
            with pytest.raises(PasswordResetLinkExpiredException):
                functions.check_url_validity(url='https://example.com/reset?time=1000000000')

            mock_logger_error.assert_called_once_with("Error: Password reset link has expired!")


def test_collect_results():
    with patch(func_retrive_messages) as mock_retrieve_messages:
        mock_retrieve_messages.return_value = [
            {'id': 1, 'author': {'username': mj_bot_username}, 'content': '**Prompt 1 --**', 'attachments': []},
            {'id': 2, 'author': {'username': mj_bot_username}, 'content': '**Prompt 2 --**', 'attachments': [{'filename': 'image.png', 'url': 'https://example.com/image.png'}]}
        ]

        with patch('src.functions.get_message_details') as mock_get_message_details:
            mock_get_message_details.side_effect = [
                ('https://example.com/image.png', 'image.png'),
                ('https://example.com/image2.png', 'image2.png')
            ]

            existing_df = MagicMock()
            existing_df.index = [1]
            result_df = functions.collect_results(existing_df, user_prompt='Prompt 1')

    mock_retrieve_messages.assert_called_once()
    mock_get_message_details.assert_called_once()

    expected_df = existing_df.copy()
    expected_df.loc[2] = ['Prompt 2', 'https://example.com/image2.png', 'image2.png', 0]
    assert result_df.equals(expected_df)


def test_collect_results_exception():
    with patch(func_retrive_messages) as mock_retrieve_messages:
        mock_retrieve_messages.side_effect = Exception("Simulated retrieve_messages error")

        with patch('src.functions.get_message_details') as mock_get_message_details:
            existing_df = MagicMock()
            existing_df.index = [1]

            with pytest.raises(DiscordException):
                functions.collect_results(existing_df, user_prompt='Prompt 1')

    mock_retrieve_messages.assert_called_once()
    mock_get_message_details.assert_not_called()


def test_update_campaign_data():
    campaign_id = 1
    update_data = {"status": "completed"}

    with patch(func_session_local) as mock_session:
        testing_session = mock_session.return_value
        testing_session.query.return_value.filter.return_value.first.return_value = Campaign(campaign_id=campaign_id, status="active")
        result = functions.update_campaign_data(campaign_id, update_data)
        assert result is True


def test_update_campaign_data_campaign_not_found(caplog):
    campaign_id = 1
    update_data = {"status": "completed"}

    with patch(func_session_local) as mock_session:
        testing_session = mock_session.return_value
        testing_session.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(CampaignNotFoundException):
            functions.update_campaign_data(campaign_id, update_data)

        assert "Error: Campaign with id" in caplog.text


def test_update_campaign_data_general_error(caplog):
    campaign_id = 1
    update_data = {"status": "completed"}

    with patch(func_session_local) as mock_session:
        db_session = mock_session.return_value

        db_session.query.return_value.filter.side_effect = Exception("Test error")

        with pytest.raises(Exception, match="Test error"):
            functions.update_campaign_data(campaign_id, update_data)

        assert "Error while updating campaign details in database:" in caplog.text


def test_insert_campaign_social_media_mapping_success():
    campaign_id = 1
    social_media_id = 2
    post_url = "https://example.com/post"
    user_id = 3
    company_id = 4

    with patch(func_session_local) as mock_session:
        db_session = mock_session.return_value
        company_mapping = MagicMock(mapping_id=10)
        db_session.query.return_value.filter.return_value.first.return_value = company_mapping


        result = functions.insert_campaign_social_media_mapping(campaign_id, social_media_id, post_url, user_id, company_id)
        assert result is True


def test_send_discord_prompt():
    with patch.object(requests, 'post') as mock_requests_post:
        mock_requests_post.return_value.status_code = 204
        result = functions.send_discord_prompt(prompt = "Sample prompt")

    assert result == mock_requests_post.return_value.text
    

def test_send_discord_prompt_exception():
    with patch(func_logger) as mock_logger:
        with pytest.raises(DiscordVersionException):
            with patch.object(requests, 'post') as mock_requests_post:
                mock_requests_post.return_value.status_code = 400
                functions.send_discord_prompt(prompt = "Sample prompt")

    mock_logger.error.assert_called_once_with("Server Error: Invalid version of interaction application command. Please change the version")


def test_send_reset_mail():
    with patch('subprocess.check_output') as mock_check_output:
        fixed_datetime = datetime(2022, 1, 1, 12, 0, 0)
        with patch(func_datetime, MagicMock(utcnow=lambda: fixed_datetime)):
            email = 'test@example.com'
            encrypted_data = 'example_encrypted_data'
            functions.send_reset_mail(email, encrypted_data)

            assert mock_check_output.called


def test_send_reset_mail_exception_handling():
    with patch(func_datetime) as mock_datetime, \
         patch('src.functions.urlunparse') as mock_urlunparse, \
         patch('subprocess.check_output') as mock_check_output, \
         patch('src.functions.logger') as mock_logger:

        fixed_datetime = datetime(2022, 1, 1, 12, 0, 0)
        mock_datetime.utcnow.return_value = fixed_datetime

        mock_urlunparse.return_value = 'mocked_url'
        mock_logger.error.side_effect = lambda msg: print(f"Mocked logger error: {msg}")

        mock_check_output.side_effect = subprocess.CalledProcessError(1, 'command', 'error_output')
        with pytest.raises(PasswordResetMailNotSendException):
            functions.send_reset_mail('test@example.com', 'example_encrypted_data')

    mock_logger.error.assert_called_with("Error while sending password reset link: error_output")
    mock_logger.error.reset_mock()


def test_update_credit_for_existing_user():
    user_id = 123
    with patch(func_session_local) as mock_session:
        mock_session_instance = mock_session.return_value
        mock_query = mock_session_instance.query.return_value
        mock_query.filter.return_value.first.return_value = None

        result = functions.update_credit_for_existing_user(user_id)

        assert result == 100
        mock_session_instance.add.assert_called_once()
        mock_session_instance.commit.assert_called_once()


def test_downloading_results():
    df_data = {'url': ['url1', 'url2', 'url3'], 'is_downloaded': [0, 0, 1]}
    df = pd.DataFrame(df_data)

    with patch('src.functions.split_images') as mock_split_images, \
         patch('src.functions.upload_image_s3') as mock_upload_image_s3:

        mock_split_images.return_value = ['sub_image1', 'sub_image2']
        mock_upload_image_s3.return_value = 'mocked_object_details'
        result = functions.downloading_results(df, 'prefix')
        assert result == 'mocked_object_details'


def test_retrieve_messages():
    with patch(mock_get_route) as mock_get:
        mock_response = MagicMock()
        mock_response.text = '{"message": "mocked message"}'
        mock_get.return_value = mock_response

        result = functions.retrieve_messages()
        assert result == {"message": "mocked message"}
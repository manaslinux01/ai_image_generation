import pytest
from fastapi.testclient import TestClient
from src.main import app
from unittest.mock import patch, Mock

create_access_token = "src.functions.create_access_token"
decode_access_token = "src.functions.decode_jwt"
authorization = "Bearer fake_access_token"

@pytest.fixture
def client():
    return TestClient(app)

@pytest.mark.asyncio
async def test_send_prompt_v2(mocker, client):
    # Example data for the form parameters
    form_data = {
        "company_id": 1,
        "campaign_id": 2,
        "campaign_name": "Test Campaign",
        "product_info": "Test Product Info",
        "optional_info": "Test Optional Info",
    }
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})

    headers = {"Authorization": authorization}
    # Mock the functions or services used within send_prompt_v2
    with patch('src.routers.midjourney.midjourney.SessionLocal') as mock_session, \
         patch('builtins.open', create=True) as mock_open, \
         patch('src.routers.midjourney.midjourney.functions.chatgpt_conversation') as mock_chatgpt_conversation:

        # Mock the file read content
        mock_file_content = "Template content {company_name} {company_description} {product_info} {optional_info}"
        mock_open.return_value.read.return_value = mock_file_content

        mock_db_instance = mock_session.return_value
        mock_db_instance.query.return_value.filter.return_value.first.return_value = Mock(name='Company')
        mock_chatgpt_conversation.return_value = [{'role': 'assistant', 'content': '{"image_prompt": "prompt", "tweet_text": "tweet", "facebook_post_text": "facebook", "instagram_post_text": "instagram"}'}]

        mock_db_image_generation_instance = mock_session.return_value
        mock_db_image_generation_instance.query.return_value.filter.return_value.first.return_value = Mock(name='ImageGenerationMethod', method_description='midjourney')
        
        response =  client.post("/generate_campaign_contents_v2", data=form_data, headers=headers)

    assert response.status_code == 200

def test_get_completion_status(client, mocker):
    mocker.patch(create_access_token, return_value="fake_access_token")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})

    headers = {"Authorization": authorization}
    response =  client.get(
        "/get_completion_status?user_prompt=test&company_id=1&campaign_id=2",
        headers=headers)
    assert response.status_code == 200
    assert response.json() == {"image_status": "Waiting to start"}


def test_get_completion_status_fake_s3(client, mocker):
    mocker.patch("src.functions.get_image_status", return_value=('99.9%',))
    mocker.patch("src.functions.receive_discord_message", return_value="fake_s3_object_url")
    mocker.patch(decode_access_token, return_value={"sub": "user_id"})

    headers = {"Authorization": authorization}

    response = client.get(
        "/get_completion_status?user_prompt=test&company_id=1&campaign_id=2",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json() == {"image_status": "99.9%", "image_url": "fake_s3_object_url"}
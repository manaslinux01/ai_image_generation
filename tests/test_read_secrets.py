import pytest
from unittest.mock import patch, MagicMock
from src.read_secrets import read_aws_credentials_from_s3, SecretManagerReadingException, SecretKeysNotFoundException

@pytest.fixture
def mock_boto3():
    with patch('src.read_secrets.boto3') as mock_boto3:
        yield mock_boto3


def test_read_aws_credentials_from_s3_success(mock_boto3):
    access_key = 'mock_access_key'
    secret_key = 'mock_secret_key'

    mock_boto3.session.Session.return_value.client.return_value.get_secret_value.return_value = {
        'SecretString': '{"S3_Access_Key": "' + access_key + '", "S3_Secret_Key": "' + secret_key + '"}'
    }

    result = read_aws_credentials_from_s3()
    assert result == (access_key, secret_key)


def test_read_aws_credentials_from_s3_secret_manager_error(mock_boto3):
    mock_boto3.session.Session.return_value.client.return_value.get_secret_value.side_effect = Exception('Simulated Secret Manager Error')

    with pytest.raises(SecretManagerReadingException, match="Error while reading the secrets manager: Simulated Secret Manager Error") as exc_info:
        read_aws_credentials_from_s3()
    
    assert str(exc_info.value) == "Error while reading the secrets manager: Simulated Secret Manager Error"


def test_read_aws_credentials_from_s3_missing_keys(mock_boto3):
    mock_boto3.session.Session.return_value.client.return_value.get_secret_value.return_value = {
        'SecretString': '{"invalid_key": "value"}'
    }

    with pytest.raises(SecretKeysNotFoundException, match="Error while reading the secrets manager: Access key ID or secret access key not found in secret.") as exc_info:
        read_aws_credentials_from_s3()

    assert str(exc_info.value) == "Error while reading the secrets manager: Access key ID or secret access key not found in secret."
import pytest
from unittest.mock import patch, Mock
from src.logger_setup import setup_s3_error_logger

def test_setup_s3_error_logger_exception():
    with patch('boto3.client') as mock_boto_client:
        # Mock boto3.client to raise an exception
        mock_boto_client.side_effect = Exception("Simulated exception")

        with patch('builtins.print') as mock_print:
            with pytest.raises(Exception, match="Simulated exception"):
                setup_s3_error_logger()

        # Verify that the expected print statement was called
        mock_print.assert_called_once_with("Error while setting up loggers")

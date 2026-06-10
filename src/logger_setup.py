from src.read_secrets import config
import logging
import io
import boto3
import json



AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']
aws_log_bucket_name = config['aws_log_bucket_name']



def setup_s3_error_logger():
    try:
        # Configure the logger
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.INFO)

        # Create the S3 client
        s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY)

        # Create a stream to hold the log data
        log_stream = io.StringIO()

        # Set up the handler to write logs to the stream
        handler = logging.StreamHandler(log_stream)
        handler.setLevel(logging.INFO)

        # Create a formatter and set it to the handler
        formatter = logging.Formatter('%(asctime)s | %(levelname)s | %(message)s')
        handler.setFormatter(formatter)

        # Add the handler to the logger
        logger.addHandler(handler)

        return logger, log_stream, s3, aws_log_bucket_name
    
    except Exception as error:
        print("Error while setting up loggers")
        raise error
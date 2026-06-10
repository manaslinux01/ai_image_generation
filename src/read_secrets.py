import boto3
import json

with open("config.json","r") as json_file :
    config = json.load(json_file)
    
secret_name = config['secret_name']
aws_profile = config['profile_name']

# secret_name = "Prod_Raver_API"
# aws_profile = "raver-prod-sm"

class SecretManagerReadingException(Exception):
    pass

class SecretKeysNotFoundException(Exception):
    pass


def read_aws_credentials_from_s3():
    try:
        # Use named AWS profile
        session = boto3.session.Session(
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name='us-east-1'  # optional
        )


        secret_client = session.client(
            service_name='secretsmanager',
            region_name = ''
        )

        # Get the secrets from the secret manager
        get_secret_value_response = secret_client.get_secret_value(SecretId=secret_name)
        secret_values = json.loads(get_secret_value_response['SecretString'])
        return secret_values
    
    except SecretKeysNotFoundException as error:
        raise SecretKeysNotFoundException(f"Error while reading the secrets manager: {error}")
    
    except Exception as error:
        raise SecretManagerReadingException(f"Error while reading the secrets manager: {error}")
    
    
config = read_aws_credentials_from_s3()

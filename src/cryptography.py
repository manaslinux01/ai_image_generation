from cryptography.fernet import Fernet
from src.read_secrets import config
import base64
import json



# Deserialize the serialized key from the configuration
serialized_key = config["encode_encryption_key"]
encryption_key = base64.b64decode(serialized_key)

cipher_suite = Fernet(encryption_key)


# Function to encrypt a string
def encrypt_string(text):
    encrypted_text = cipher_suite.encrypt(text.encode('utf-8'))
    return encrypted_text

# Function to decrypt an encrypted string
def decrypt_string(encrypted_text):
    encoded_text = encrypted_text.encode('utf-8')
    decrypted_text = cipher_suite.decrypt(encoded_text).decode('utf-8')
    return decrypted_text

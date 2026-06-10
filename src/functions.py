from fastapi.security import OAuth2PasswordBearer
from datetime import datetime,timedelta
from sqlalchemy import func, and_, or_, desc
from sqlalchemy.orm import joinedload
from PIL import Image
from jose import  jwt
from .database import SessionLocal
from .schemas import Campaign, User, Company, CompanySocialMediaMapping, CampaignSocialMediaMapping, UserCreditUpdate, Post, SocialMedia, ImageGenerationMethod
from src import logger_setup
from src.routers.campaign.campaign_exceptions import CampaignNotFoundException, CampaignListException, CampaignDetailsException, CampaignFileCreationException, ImagePathException, CampaignPostDetailException, ProductInformationException,\
    FileExtensionException, GenerateThumbnailException, UploadImageToS3Exception, PostNotFoundException, S3DownloadException, EditImageSavingException, CloneCampaignException, DownloadCampaignException
from src.routers.midjourney.mj_exceptions import DiscordException, DiscordVersionException, DalleException, S3RetrivalException, Base64ConversionException, S3UploadException
from src.routers.auth.authexceptions import PasswordResetLinkExpiredException, PasswordResetMailNotSendException, InvalidTimestampException, UserNotFoundException, PROCESSISSUEEXCEPTION, PasswordResetLinkUsedException, SubscriptionPlanExpiredException
from src.read_secrets import config
from urllib.parse import urlunparse, parse_qs, urlparse
from datetime import datetime, timedelta
from io import BytesIO
import bcrypt
import json
import openai
import requests
import re
import time
import boto3
import base64
import io
import os
import subprocess
import pandas as pd
import zipfile
import csv
import asyncio
import shutil


logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()
    


AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']
initial_credit = int(config['initial_credit'])
SECRET_KEY = config['secret_key']
ALGORITHM = config['algorithm']
ACCESS_TOKEN_EXPIRE_MINUTES = int(config['access_token_expiry_mins'])
openai.api_key = config['openai_api_key']
model_id = config['gpt_model_name']
bucket_name = config['aws_bucket_name']
smtp_server = config['smtp_server']
smtp_port = config['smtp_port']
smtp_user = config['smtp_user']
smtp_password = config['smtp_password']
from_email = config['from_email']
url_scheme = config['url_scheme']
application_hostname = config['application_hostname']
reset_password_endpoint = config['reset_password_endpoint']
reset_link_expiry_time = int(config['reset_link_expiry_time'])
midjourney_wait_time = int(config['midjourney_wait_time'])
to_emails =config['to_emails']
env = config["environment_name"]
from_display_name = config["from_display_name"]
waiting_to_start_msg = 'Waiting to start'


# OAuth2PasswordBearer for token extraction
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# Token generation
def create_access_token(data: dict, expires_delta: timedelta):
    try:
        to_encode = data.copy()
        expire = datetime.now() + expires_delta
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    except Exception as error:
        logger.error("Error while creating access token!")
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        raise error


def decode_jwt(token: str) -> dict:
    try:
        decoded_token = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return decoded_token if decoded_token["exp"] >= time.time() else None
    except Exception:
        logger.error("Error decoding access token!")
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        return {}


def chatgpt_conversation(conversation_log):
    try:
        response = openai.chat.completions.create(
        model=model_id,
        messages=conversation_log,
        )
        conversation_log.append({
            'role': response.choices[0].message.role, 
            'content': response.choices[0].message.content.strip()
        })

        return conversation_log

    except Exception as error:
        logger.error(f"An chatgpt error occurred: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    

def update_campaign_data(campaign_id, update_data):
    try:      
        db = SessionLocal()

        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        if campaign:
            db.query(Campaign).filter(Campaign.campaign_id == campaign_id).update(update_data)
        else:
            logger.error("Error: Campaign with id {campaign_id} not found!")
            raise CampaignNotFoundException()
        db.commit()
        
        return True
    
    except CampaignNotFoundException as error:
        raise CampaignNotFoundException()    
    except Exception as error:
        logger.error(f"Error while updating campaign details in database: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def update_post_data(post_id, update_data):
    try:      
        db = SessionLocal()

        post = db.query(Post).filter(Post.post_id == post_id).first()
        if post:
            db.query(Post).filter(Post.post_id == post_id).update(update_data)
        else:
            logger.error(f"Error: Post with id {post_id} not found!")
            raise PostNotFoundException()
        db.commit()
        logger.info(f"Post status updated successfully for post id: {post_id}")
        
        return True
    
    except PostNotFoundException as error:
        raise PostNotFoundException()    
    except Exception as error:
        logger.error(f"Error while updating post details in database: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def insert_campaign_social_media_mapping(campaign_id, post_id, social_media_id, post_url, user_id, company_id):
    
    try:
        db = SessionLocal()
        company_mapping = db.query(CompanySocialMediaMapping).filter(
        and_(
            CompanySocialMediaMapping.company_id == company_id,
            CompanySocialMediaMapping.social_media_id == social_media_id
          )
        ).first()

        # If matching rows are found, create a new row in campaign_social_media_mapping
        try:
            new_campaign_mapping = CampaignSocialMediaMapping(
                mapping_id = company_mapping.mapping_id,
                campaign_id=campaign_id,
                post_id = post_id,
                social_media_id=social_media_id,
                status=1,
                created_by=user_id,
                created_date = func.now(),
                post_url=post_url
            )
            
            db.add(new_campaign_mapping)
            db.commit()
        except Exception as error:
            logger.error(f"Error while adding new campaign: {error}")
            raise error

        return True
        
    except Exception as error:
        logger.error(f"Error while inserting campaign details to database: {error}")        
        raise error

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def send_complete_transfer_email(email, campaign_name):
    try:
        subject = "Campaign transferred successfully"
        body = f"Campaign - {campaign_name} transferred successfully"
        # Define the swaks command as a list of arguments
        swaks_command = [
            'swaks',
            # '--from', from_email,
            '--to', email,
            '--server', f'{smtp_server}:{smtp_port}',
            '--tls',
            '--tls-protocol=TLSv1_2',
            '--auth',
            f'--auth-user={smtp_user}',
            f'--auth-password={smtp_password}',
            '--header', f'From: "{from_display_name}" <{from_email}>',
            '--header', f'Subject: {subject}',
            '--add-header', 'MIME-Version: 1.0',
            '--add-header', 'Content-Type: text/html; charset=utf-8',
            '--body', body  # Include the body of the email with the solution
        ]
        

        # Execute the swaks command
        subprocess.run(swaks_command, check=True)
    except Exception as error:
        logger.error("Error while sending transfer success mail")
        raise error
    
    
    
def send_midjourney_failed_mail():
    try:
        subject = f"Error while sending prompt to midjourney in {env}"
        body = "Solution: Check the authorization, version, guild, channel, and application ID."

        for to_email in to_emails:
            # Define the swaks command as a list of arguments
            swaks_command = [
                'swaks',
                # '--from', from_email,
                '--to', to_email,
                '--server', f'{smtp_server}:{smtp_port}',
                '--tls',
                '--tls-protocol=TLSv1_2',
                '--auth',
                f'--auth-user={smtp_user}',
                f'--auth-password={smtp_password}',
                '--header', f'From: "{from_display_name}" <{from_email}>',
                '--header', f'Subject: {subject}',
                '--add-header', 'MIME-Version: 1.0',
                '--add-header', 'Content-Type: text/html; charset=utf-8',
                '--body', body  # Include the body of the email with the solution
            ]
            

            # Execute the swaks command
            subprocess.run(swaks_command, check=True)
        logger.info("Midjourney failed mail send successfully")
    except Exception as error:
        logger.error("Error while sending midjourney failed mail")
        raise error


def send_discord_prompt(prompt): 
    try:
        db = SessionLocal()
        image_generation_method = db.query(ImageGenerationMethod).filter(ImageGenerationMethod.id == 2).first()
        logger.info(f"Prompt to be sent to midjourney: {prompt}")
        header = {'authorization': image_generation_method.authorization}   

        payload = {
            'type': 2, 
            'application_id': image_generation_method.application_id,
            'guild_id': image_generation_method.guild_id,
            'channel_id': image_generation_method.channelid,
            'session_id': image_generation_method.session_id,
            'data': {
                'version': image_generation_method.version,
                'id': image_generation_method.midjourney_id,
                'name': 'imagine',
                'type': 1,
                'options': [{'type': 3, 'name': 'prompt', 'value': str(prompt) + ' ' + image_generation_method.flags}],
                'attachments': []}
            }
        
        try:
            response = requests.post(image_generation_method.interaction_url, json = payload , headers = header)
            if response.status_code != 204:
                logger.error("Server Error: Invalid version of interaction application command. Please change the version")
                send_midjourney_failed_mail()
                raise DiscordVersionException()
            print('Prompt sent successfully!')
            return response.text
        
        except DiscordVersionException as error:
            raise DiscordVersionException()
        
    except Exception as error:
        logger.error(f"Error while sending request to discord: {error}")        
        raise error

    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def dalle_s3_upload(image_urls,prefix):
    try:
        image_objects = []
        s3 = boto3.client('s3', 
                aws_access_key_id = AWS_ACCESS_KEY_ID,
                aws_secret_access_key = AWS_SECRET_ACCESS_KEY)
        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))

        clean_up_s3_folders(bucket_name, prefix)

        for index, url in enumerate(image_urls):
            # Download the image from the URL
            response = requests.get(url)
            if response.status_code == 200:
                image_data = BytesIO(response.content)
                # Define the object key in S3
                s3_object_key = f"{prefix}sub_image_{index+1}_{timestamp}.png"

                # Upload the image as an S3 object
                s3.upload_fileobj(image_data, bucket_name, s3_object_key)
                
                s3_url =  f"https://{bucket_name}.s3.amazonaws.com/{s3_object_key}"
                base64_img = convert_image_format(s3_url)

                # Create the response format for the image
                image_info = {
                    "name": f"sub_image_{index+1}.png",
                    "path": base64_img
                }

                image_objects.append(image_info)
        return image_objects

    except Exception as e:
        logger.error(f"Dall-E image s3 upload Error: {e}")
        
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    
    
    
def dalle_image_generation(image_prompt,prefix):
    try:
        num_images = 5
        image_objects = []
        image_urls = []
        for _ in range(1,num_images):
            # Assuming you've migrated to the new OpenAI API
            img = openai.images.generate(
            model="dall-e-3",
            prompt=image_prompt,
            size="1024x1024",
            quality="standard",
            n=1,
            )
            image_urls.extend([image.url for image in img.data])
        image_objects = dalle_s3_upload(image_urls, prefix)
        return image_objects   
    except Exception as e:
        logger.error(f"Dall-E image generation Error: {e}")        
        raise DalleException()    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



async def split_images(image_url):
    try:
        try:
            logger.info("Splitting the images from midjourney")
            response = requests.get(image_url)
            logger.info("Received images from image url")
        except Exception as error:
            logger.error(f"Error while getting image from image url: {error}")

        try:
            # Load the image using PIL
            original_image = Image.open(io.BytesIO(response.content))

            # Get the dimensions of the original image
            width, height = original_image.size

            # Calculate the dimensions for the four smaller images
            sub_image_width = width // 2
            sub_image_height = height // 2

            # Split the original image into four smaller images
            sub_images = []
            for i in range(2):
                for j in range(2):
                    left = i * sub_image_width
                    upper = j * sub_image_height
                    right = left + sub_image_width
                    lower = upper + sub_image_height
                    sub_image = original_image.crop((left, upper, right, lower))
                    sub_images.append(sub_image)
            logger.info("Images splitted successfully")

            return sub_images
        
        except Exception as error:
            logger.error(f"Error while splitting the images: {error}")
    
    except Exception as error:   
        logger.error(f"Error while splitting the images: {error}")     
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def clean_up_s3_folders(bucket_name, prefix):
    s3_res = boto3.resource('s3', 
                aws_access_key_id = AWS_ACCESS_KEY_ID,
                aws_secret_access_key = AWS_SECRET_ACCESS_KEY)

    bucket = s3_res.Bucket(bucket_name)
    objects = bucket.objects.filter(Prefix = prefix)
    for file in objects:
        path, filename = os.path.split(file.key)
        if filename != "":
            file_path = path + "/" + filename
            print(f"deleting: {file_path}")
        else:
            print("No file name")
        file.delete()



async def call_s3_image_upload(sub_images, prefix,timestamp,company_id):
    try:
        await upload_image_s3(sub_images, prefix,timestamp,company_id)
    
    except Exception as error:
        logger.error(" trying to upload in s3 again due to exception")
        await upload_image_s3(sub_images, prefix,timestamp,company_id)
        logger.error(f"Error while uploading images to s3: {error}")
        raise S3UploadException()
    
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


async def upload_image_s3(sub_images, prefix,timestamp,company_id):

    try:
        # Example usage
        s3 = boto3.client('s3', 
                aws_access_key_id = AWS_ACCESS_KEY_ID,
                aws_secret_access_key = AWS_SECRET_ACCESS_KEY)

        object_details, obj = [], {}
            
        for index, sub_image in enumerate(sub_images):
            sub_image_filename = f'sub_image_{index + 1}_{timestamp}.png'
            
            key = f'{prefix}sub_image_{index + 1}_{timestamp}.png'
            sub_image_io = io.BytesIO()
            sub_image.save(sub_image_io, format='png')
            sub_image_io.seek(0)
            
            try:
                s3.upload_fileobj(sub_image_io, bucket_name, key)
                logger.info(f"Uploaded original image to: {key}")

                try:

                    thumbnail_sizes = [
                            (56, 56, f"campaign_list_thumbnail_{sub_image_filename}"), 
                            (64, 64, f"post_list_thumbnail_{sub_image_filename}"), 
                            (191, 191, f"show_images_thumbnail_{sub_image_filename}"),
                            (1080, 1080, f"edit_thumbnail_{sub_image_filename}")
                        ]
                    for size1, size2, thumbnail_name in thumbnail_sizes:
                        key_thumbnail = f'{prefix}{thumbnail_name}'
                        s3_thumbnail_obj_url = f"https://{bucket_name}.s3.amazonaws.com/{key_thumbnail}"

                        thumbnail = sub_image.copy()
                        thumbnail.thumbnail((size1, size2))
                        thumbnail_io = io.BytesIO()
                        thumbnail.save(thumbnail_io, format='png')
                        thumbnail_io.seek(0)
                        s3.upload_fileobj(thumbnail_io, bucket_name, key_thumbnail)
                        logger.info(f"Uploaded thumbnail image to: {key_thumbnail}")

                        if thumbnail_name.startswith("show_images_thumbnail_"):
                            base64_img = convert_image_format(s3_thumbnail_obj_url)
                            obj = {"name": sub_image_filename, "path": base64_img}
                            object_details.append(obj)

                except Exception as error:
                    logger.error(f"Error while uploading thumbnail images to s3: {error}")
                    raise S3UploadException()     

            except Exception as error:
                logger.error(f"Error while uploading images to s3: {error}")
                raise S3UploadException()

        logger.info("Images uploaded to S3 successfully.")

        shutil.rmtree(os.path.join("cache", company_id))
        
        return object_details
    
    except S3UploadException as error:
        raise S3UploadException()
    
    except Exception as error:
        logger.error(f"Error while uploading images to s3: {error}")
        raise error
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    

def get_default_image_from_s3():
    try:
        object_details, obj = [], {} 
        for index in range(1, 5):
            image_filename = f'default_image_{index}'
            s3_thumbnail_obj_url = f"https://{bucket_name}.s3.amazonaws.com/default-mj-images/edit_thumbnail_{image_filename}.png"
            base64_img = convert_image_format(s3_thumbnail_obj_url)
            obj = {"name": image_filename, "path": base64_img}
            object_details.append(obj)

        return object_details
    
    except Exception as error:
        logger.error(f"Error while getting default images from s3: {error}")
        raise DiscordException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def upload_edited_image_s3(image_content, key):
    try:
        # Open the image from the content
        img = Image.open(io.BytesIO(image_content))

        # Create thumbnail
        thumbnail = img.resize((1080, 1080))
        
        # Upload thumbnail to S3
        with io.BytesIO() as output:
            thumbnail.save(output, format="PNG")
            output.seek(0)
            s3.upload_fileobj(output, bucket_name, key)
        logger.info("Edited images are uploaded to S3 successfully.")                     
    
        # Construct the URL of the uploaded image
        s3_edited_img_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
        logger.info("Returning the s3 edited image url")
        edited_base64_img = convert_image_format(s3_edited_img_url)
        return edited_base64_img
    except Exception as error:
        logger.error(f"Error while uploading images to s3: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def create_and_upload_thumbnail(image_content, key, size):
    try:
        # Open the image from the content
        img = Image.open(io.BytesIO(image_content))

        # Create thumbnail
        thumbnail = img.resize(size)
        
        # Upload thumbnail to S3
        with io.BytesIO() as output:
            thumbnail.save(output, format="PNG")
            output.seek(0)
            s3.upload_fileobj(output, bucket_name, key)

    except Exception as error:
        logger.error(f"Error creating or uploading thumbnail : {str(error)}")
        raise EditImageSavingException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

def retrieve_messages():
    try:
        db = SessionLocal()
        image_generation_method = db.query(ImageGenerationMethod).filter(ImageGenerationMethod.id == 2).first()
        headers = {'authorization': image_generation_method.authorization}
        response = requests.get(f'https://discord.com/api/v10/channels/{image_generation_method.channelid}/messages?limit={100}', headers=headers)
        messages = json.loads(response.text)
        return messages
    except Exception as error:
        logger.error(f"Error while retrieving messages from discord: {error}")
        raise error
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def send_midjourney_receive_failed_mail():
    try:
        subject = f"Error while receiving images from midjourney in {env}"
        body = "Image has been stuck. Solution: Delete the stuck image"
        for to_email in to_emails:
            # Define the swaks command as a list of arguments
            swaks_command = [
                'swaks',
                # '--from', from_email,
                '--to', to_email,
                '--server', f'{smtp_server}:{smtp_port}',
                '--tls',
                '--tls-protocol=TLSv1_2',
                '--auth',
                f'--auth-user={smtp_user}',
                f'--auth-password={smtp_password}',
                '--header', f'From: "{from_display_name}" <{from_email}>',
                '--header', f'Subject: {subject}',
                '--add-header', 'MIME-Version: 1.0',
                '--add-header', 'Content-Type: text/html; charset=utf-8',
                '--body', body  # Include the body of the email with the solution
            ]
            

            # Execute the swaks command
            subprocess.run(swaks_command, check=True)
        logger.info("Midjourney receive failed mail send successfully")
    except Exception as error:
        logger.error("Error while sending midjourney failed mail")
        raise error



def collect_results(df, user_prompt):
    try:
        message_list = retrieve_messages()
        for message in message_list:
            if (message['author']['username'] == 'Midjourney Bot') and ('**' in message['content']):
                msg_id = message['id']
                prompt = message['content'].split('**')[1].split(' --')[0]
                if len(message['attachments']) > 0:
                    url, filename = get_message_details(message)
                    if msg_id not in df.index and user_prompt == prompt:
                            df.loc[msg_id] = [prompt, url, filename, 0]
        return df
    
    except Exception as error:
        send_midjourney_receive_failed_mail()
        logger.error(f"Error while collecting results from discord: {error}")        
        raise DiscordException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def get_message_details(message):
    if (message['attachments'][0]['filename'].endswith('.png')) or ('(Open on website for full quality)' in message['content']):
        url = message['attachments'][0]['url']
        filename = message['attachments'][0]['filename']
        return url, filename                      


async def downloading_results(df):
    try:
        for i in df.index:
            if df.loc[i].is_downloaded == 0:
                sub_images = await split_images(image_url=df.loc[i].url)

                df.loc[i, 'is_downloaded'] = 1

        return sub_images
    
    except Exception as error:
        logger.error(f"Error while downloading images from discord: {error}")        
        raise DiscordException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


async def receive_discord_message(prompt):
    try:
        user_prompt = prompt
        df = pd.DataFrame(columns=['prompt', 'url', 'filename', 'is_downloaded'])
        df = collect_results(df, user_prompt)        
        if not df[df['is_downloaded'] == 0].empty:
            object_details = await downloading_results(df)
            return object_details
        else:
            logger.error("Error while getting images from discord")
            raise DiscordException()

    except DiscordException:
        raise DiscordException()
    
    except Exception as error:
        logger.error(f"Error while receiving message from discord: {error}")
        raise DiscordException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def convert_image_to_base64(image_path):
    with open(image_path, "rb") as image_file:
        encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
    return encoded_string


def process_local_images(local_image_folder):
    image_list = []
    if os.path.exists(local_image_folder) and os.path.isdir(local_image_folder):
        local_images = [os.path.join(local_image_folder, f) for f in os.listdir(local_image_folder) if os.path.isfile(os.path.join(local_image_folder, f))]
        for local_image_path in local_images:
            filename = os.path.basename(local_image_path)
            base64_image = convert_image_to_base64(local_image_path)
            image_list.append({"name": filename, "path": base64_image})
        return image_list


def get_campaign_images_from_s3(campaign_id, company_id):
    local_image_folder = f"cache/{campaign_id}"
    image_list_local = process_local_images(local_image_folder)
        
    s3_res = boto3.resource('s3', 
                aws_access_key_id = AWS_ACCESS_KEY_ID,
                aws_secret_access_key = AWS_SECRET_ACCESS_KEY)
    my_bucket = s3_res.Bucket(bucket_name)
    prefix = f"{company_id}/{campaign_id}/show_images_thumbnail"
    image_list, temp_image_list = [], []
    try:
        objects = my_bucket.objects.filter(Prefix = prefix)
        for file in objects:
            _, filename = os.path.split(file.key)
            if filename != "":
                obj_url = f"https://{bucket_name}.s3.amazonaws.com/{file.key}"
                if obj_url not in image_list:
                    last_modified_time = file.last_modified
                    obj = convert_image_format(obj_url)
                    temp_image_list.append((filename[22:], last_modified_time, obj))

        # Sort images based on last modified date
        sorted_images = sorted(temp_image_list, key=lambda x: x[1], reverse=True)

        # Access sorted images
        for file_name, last_modified, obj in sorted_images:
            image_list.append({"name": file_name, "path": obj})

        # Combining local and S3 image lists if there are local images
        if image_list_local:
            logger.info("Fetching images from cache and s3..")
            combined_image_list = image_list_local + image_list
        else:
            logger.info("Fetching images from s3..")
            combined_image_list = image_list

        return combined_image_list

    except Exception as error:
        logger.info(f"Error while retrieving campaign images from s3: {error}")
        S3RetrivalException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        


def convert_image_format(image_url):
    try:
        response = requests.get(image_url)
        
        if response.status_code == 200:
            logger.info("Converting image into base64 format...")
            # Convert binary data to base64 encoding
            try:
                image_base64 = base64.b64encode(response.content).decode('utf-8')
                logger.info("Image converted to base64 format successfully!")
                return image_base64
            except Exception as error:
                logger.error(f"Error while converting images to base64 format: {error}")
                raise Base64ConversionException()
        else:
            logger.error(f"Failed to fetch image. Status code: {response.status_code}")
            raise S3RetrivalException()

    except S3RetrivalException as error:
        raise S3RetrivalException()
    
    except Base64ConversionException as error:
        raise Base64ConversionException()
    
    except Exception as error:
        raise S3RetrivalException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def generate_image_path(campaign, platform):
    img_url = getattr(campaign, f'{platform}_img_url', None)
    image_path = f"https://{bucket_name}.s3.amazonaws.com/{campaign.company_id}/{campaign.campaign_id}/{img_url}"
    base64_img = convert_image_format(image_path)
    return base64_img if img_url else None



def get_user_campaign_list(user_id, page, page_size):
    try:
        campaign_details, total = [], 0
        db = SessionLocal()

        # Query campaigns
        campaigns = db.query(Campaign).filter(
            and_(
                Campaign.created_by == user_id,
                or_(Campaign.status == 1, Campaign.status == 2, Campaign.status == 3, Campaign.status == 4, Campaign.status == 5),
                Campaign.is_deleted == False
            )
        ).order_by(desc(Campaign.campaign_id)).limit(page_size).offset((page - 1) * page_size).all()

        # Count total campaigns
        total = db.query(Campaign).filter(
            and_(
                Campaign.created_by == user_id,
                or_(Campaign.status == 1, Campaign.status == 2, Campaign.status == 3, Campaign.status == 4, Campaign.status == 5),
                Campaign.is_deleted == False
            )
        ).count()

        if campaigns:
            for campaign in campaigns:
                # Query and count posts for each campaign
                post_count = db.query(func.count(Post.post_id)).filter(
                    and_(
                        Post.campaign_id == campaign.campaign_id,
                        Post.is_deleted == False  # Assuming you have a field for marking deleted posts
                    )
                ).scalar()
                
                # Get image filenames for all posts in the campaign
                post_filenames = db.query(Post.image_filename, Post.social_media_id).filter(
                    and_(
                        Post.campaign_id == campaign.campaign_id,
                        Post.is_deleted == False
                    )
                ).limit(3).all()

                # Generate S3 URLs and convert images to base64
                media_previews = []
                for filename_tuple in post_filenames:
                    image_details = {}
                    filename = filename_tuple[0]
                    new_filename = f"campaign_list_thumbnail_{filename}"
                    image_path = f"https://{bucket_name}.s3.amazonaws.com/{campaign.company_id}/{campaign.campaign_id}/{new_filename}"
                    base64_img = convert_image_format(image_path)
                    image_details["image_path"] = base64_img
                    image_details["social_media_id"] = str(filename_tuple[1])
                    media_previews.append(image_details)

                campaign_details.append({
                    "campaign_id": campaign.campaign_id,
                    "name": campaign.name,
                    "status": campaign.status,
                    "created_date": campaign.created_date,
                    "post_count": post_count,
                    "media_previews": media_previews
                })
        return campaign_details, total
    except Exception as error:
        logger.error(f"Error while getting campaign details from database: {error}")
        raise CampaignListException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()




def get_user_details_by_id(user_id, company_id):
    try:        
        db = SessionLocal()
        target_company_id = company_id
        target_user_id=user_id
        
        results = db.query(
            User.user_id,
            User.company_id,
            User.email,
            User.username,
            User.profile_image_url,
            Company.name,
            Company.website,
            Company.description,
            Company.phone_number,
            func.group_concat(CompanySocialMediaMapping.social_media_id).label('social_media_ids'),
            func.group_concat(CompanySocialMediaMapping.islinked).label('islinked'),
            func.group_concat(func.ifnull(CompanySocialMediaMapping.fb_page_name, 'None')).label('fb_page_name'),
            func.group_concat(func.ifnull(CompanySocialMediaMapping.twitter_username, 'None')).label('twitter_username'),
            func.group_concat(func.ifnull(CompanySocialMediaMapping.insta_username, 'None')).label('insta_username'),
        ).join(
            Company,
            User.company_id == Company.company_id
        ).join(
            CompanySocialMediaMapping,
            User.user_id == CompanySocialMediaMapping.created_by
        ).filter(
            User.company_id == target_company_id, User.user_id == target_user_id
        ).group_by(
            User.company_id
        ).all()

        if results:
            # Process the results to display unique social media IDs only once
            processed_data = {}

            # Process the results to display unique social media IDs only once
            for row in results:
                # Split the concatenated social media IDs, convert to set to remove duplicates, and join them back
                social_media_ids = set(row.social_media_ids.split(','))
                # Create a list of dictionaries for social media details
                social_media_details = []
                for social_media_id in social_media_ids:
                    # Extract index for the current social media ID
                    index = row.social_media_ids.split(',').index(social_media_id)

                    # Extract islinked for the current social media ID
                    islinked_list = [bool(int(islinked)) for islinked in row.islinked.split(',')] if row.islinked else None
                    islinked = islinked_list[index] if islinked_list else None
                    
                    # Extract fb_page_name for the current social media ID
                    fb_page_name_list = [fb_page_name.strip() if fb_page_name.strip() != 'None' else None for fb_page_name in row.fb_page_name.split(',')] if row.fb_page_name else None
                    fb_page_name = fb_page_name_list[index] if fb_page_name_list else None
                    
                    # Extract insta_username for the current social media ID
                    insta_username_list = [insta_username.strip() if insta_username.strip() != 'None' else None for insta_username in row.insta_username.split(',')] if row.insta_username else None
                    insta_username = insta_username_list[index] if insta_username_list else None
                    
                    # Extract twitter_username for the current social media ID
                    twitter_username_list = [twitter_username.strip() if twitter_username.strip() != 'None' else None for twitter_username in row.twitter_username.split(',')] if row.twitter_username else None
                    twitter_username = twitter_username_list[index] if twitter_username_list else None

                    social_media_details.append({
                        "social_media_id": social_media_id,
                        "is_linked": islinked,
                        "fb_page_name" : fb_page_name,
                        "insta_username" : insta_username,
                        "twitter_username" : twitter_username
                    })

                if row.profile_image_url != None:
                    settings_image_url = f"https://{bucket_name}.s3.amazonaws.com/profile-image/user-id={user_id}/settings_thumbnail_user_{row.profile_image_url}"
                    settings_image = convert_image_format(settings_image_url)
                    header_image_url = f"https://{bucket_name}.s3.amazonaws.com/profile-image/user-id={user_id}/header_thumbnail_user_{row.profile_image_url}"
                    header_image = convert_image_format(header_image_url)
                else:
                    settings_image = None
                    header_image = None

                # Create a dictionary with the processed data
                processed_data = {
                    "user_id": row.user_id,
                    "company_id": row.company_id,
                    "email": row.email,
                    "username": row.username,
                    "profile_image": settings_image,
                    "header_image": header_image,
                    "company_name": row.name,
                    "company_website": row.website,
                    "company_description": row.description,
                    "phone_number": row.phone_number,
                    "social_media_details": social_media_details
                }

                return processed_data       

        else:
            return {"message": "User not found"}
        
    except Exception as error:
        print(error)
        logger.error(f"Error while getting user details from database: {error}")
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def update_user_profile_picture(user_id, profile_pic_url):
    try:
        db = SessionLocal()
        user = db.query(User).filter(User.user_id == user_id).first()

        if user:
            user.profile_image_url = profile_pic_url
            user.modified_by = user_id
            user.modified_date = func.now()
            db.commit()
            return True

    except Exception as error:
        logger.error(f"Error while updating profile picture in database: {error}")
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def send_reset_mail(email, encrypted_data):
    try:
        expiration_time_in_minutes = datetime.now()+ timedelta(minutes = int(reset_link_expiry_time))
        logger.info(f"Expiration time of the link: {expiration_time_in_minutes}")        

        query = f'encrypted_data={encrypted_data}&time={(expiration_time_in_minutes.timestamp())}'

        # Create the URL using urlunparse
        url = urlunparse((url_scheme, application_hostname, reset_password_endpoint, '', query, ''))    
        
        subject = "Password Reset"        
        body = f"""<html>
            <body>
                To reset your RAVER password please click <a href={url}>here</a>.<br><br>
                If you didn't ask for a password reset please contact our support at: <a href='mailto:help@raver.ai'>help@raver.ai</a>
            </body>
          </html>"""

        # Define the swaks command as a list of arguments
        swaks_command = [
            'swaks',
            '--to', email,
            # '--from', from_email,
            '--server', f'{smtp_server}:{smtp_port}',
            '--tls',
            '--tls-protocol=TLSv1_2',
            '--auth',
            f'--auth-user={smtp_user}',
            f'--auth-password={smtp_password}',
            '--header', f'From: "{from_display_name}" <{from_email}>',
            '--header', f'Subject: {subject}',
            '--header', 'Content-Type: text/html',
            '--body', body  
        ]

        # Send email using Swaks command
        try:
            # Run the command and capture the output
            subprocess.check_output(swaks_command, stderr=subprocess.STDOUT, text=True)
            logger.info("Email sent for resetting the password")
            return url, expiration_time_in_minutes
        
        except subprocess.CalledProcessError as error:
            logger.error(f"Error while sending password reset link: {error.output}")
            raise PasswordResetMailNotSendException()
        
        except Exception as error:
            logger.error(f"Error while sending password reset link to user: {error}")
            raise PasswordResetMailNotSendException()
        
    except PasswordResetMailNotSendException as error:
        raise PasswordResetMailNotSendException()
    except Exception as error:
        logger.error(f"Error while generating password reset link: {error}")
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    

def check_url_validity(url):
    try:
        parse_url = urlparse(url)
        extract_query = parse_qs(parse_url.query)
        query_result = (extract_query['time'][0])
        print(query_result)

        try:
            extracted_time = datetime.fromtimestamp(float(query_result))
        except Exception as error:
            logger.error("Error: Received invalid timestamp in the URL!")
            raise InvalidTimestampException()
        
        current_time = datetime.now()
        if extracted_time.time() < current_time.time():
            logger.error("Error: Password reset link has expired!")
            raise PasswordResetLinkExpiredException()
        else:
            return True
    
    except InvalidTimestampException as error:
        raise InvalidTimestampException()
    except PasswordResetLinkExpiredException as error:
        raise PasswordResetLinkExpiredException()
    except Exception as error:
        logger.error(f"Error while validating password reset link: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    

def get_user_id(url):
    try:
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.reset_link == url).first()
            if user:
                return user.user_id
            else:
                logger.error("Error: No user associated with this user id")
                raise UserNotFoundException()
            
        except UserNotFoundException as error:
            raise UserNotFoundException()            
        except Exception as error:
            logger.error(f"Error while validating password reset link: {error}")
            raise error

    except UserNotFoundException as error:
        raise UserNotFoundException()    
    except Exception as error:
        logger.error(f"Error while getting user id from database: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    


def get_discord_image_status(user_prompt):
    try:
        message_list = retrieve_messages()
        awaiting_list = pd.DataFrame(columns=['prompt', 'status'])
        for message in message_list:
            if (message['author']['username'] == 'Midjourney Bot') and ('**' in message['content']):
                msg_id = message['id']
                prompt = message['content'].split('**')[1].split(' --')[0]
                if user_prompt == prompt:
                    status = get_current_status(message)
                    awaiting_list.loc[msg_id] = [prompt, status]              
        return awaiting_list
    
    except Exception as error:
        logger.error(f"Error while getting discord image status: {error}")
        raise DiscordException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def get_current_status(message):
    try:
        status = '0%'
        if len(message['attachments']) > 0:
            if (message['attachments'][0]['filename'].endswith('.png')) or ('(Open on website for full quality)' in message['content']):                        
                status = '99.9%'
            else:
                if ('(fast)' in message['content']) or ('(relaxed)' in message['content']):
                    status = get_completion_percentage(message)
        else:
            if '(Waiting to start)' in message['content']:
                status = waiting_to_start_msg
            else:
                status = '0%'

        return status
    
    except Exception as error:
        logger.error(f"Error while getting the current status: {error}")
        raise DiscordException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def get_completion_percentage(message):
    try:
        completion_percentage = re.findall("(\w*%)", message['content'])[0]
        return completion_percentage
    except Exception:
        completion_percentage = 'unknown status'
        return completion_percentage        


def get_image_status(user_prompt):
    try:
        awaiting_list = get_discord_image_status(user_prompt)
        if awaiting_list.empty:
            logger.info("Received empty dataframe. Your request is not sent to discord.")
            image_status = [waiting_to_start_msg]
        else:
            image_status = awaiting_list['status'].tolist() 
        
        logger.info(f"Image completion status: {image_status}")
        return image_status

    except Exception as error:
        logger.error(f"Error while getting image status: {error}")
        image_status = [waiting_to_start_msg]
        return image_status
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def update_password(userid, newpassword):
    try:
        db = SessionLocal()
        user = db.query(User).filter(User.user_id == userid).first()

        if user and user.flags == 0:
            # Hash the password
            pwd_bytes = newpassword.encode('utf-8')
            salt = bcrypt.gensalt()
            hashed_password = bcrypt.hashpw(password=pwd_bytes, salt=salt)
            logger.info("Password has been encrypted successfully")

            # Update the is_deleted field in the Campaign table
            logger.info("Updating the new password in database...")
            db.query(User).filter(User.user_id == userid).update(
                    {
                        "password": hashed_password,
                        "modified_by": userid,
                        "modified_date": func.now(),
                        "flags": 1
                    }
                )
            db.commit()
            logger.info("Password changed successfully!")

        else:                        
            logger.error("Error: The password reset has already been used!")
            raise PasswordResetLinkUsedException()

    except PasswordResetLinkUsedException:
        raise PasswordResetLinkUsedException()
    except Exception as error:
        logger.error(f"Error while updating the password to database: {error}")
        raise error
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def update_credit_for_existing_user(userid):
    try:
        db = SessionLocal()
        check_user = db.query(UserCreditUpdate).filter(UserCreditUpdate.user_id == userid).first()
        if not check_user:
            newuser_credit = UserCreditUpdate(
                user_id = userid,
                current_credit = initial_credit,
                updated_by = userid,
                last_updated_date = datetime.now()
        )
            db.add(newuser_credit)
            db.commit()
            logger.info("Credits assigned to existing user successfully !")
            return newuser_credit.current_credit
        else:
           check_user = db.query(UserCreditUpdate).filter(UserCreditUpdate.user_id == userid).first() 
           if check_user:
               return check_user.current_credit
    except Exception as error:
        logger.error(f"Error while processing : {error}")
        raise PROCESSISSUEEXCEPTION()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def list_object_urls(company_id, campaign_id):
    try:
        s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY)
        object_urls, local_paths = [], []
        local_directory = 'temp'
        os.makedirs(local_directory, exist_ok=True)

        db = SessionLocal()
        post_details = db.query(Post).filter(
                            Post.campaign_id == campaign_id, 
                            Post.is_deleted == 0,
                            ).all()
        for post in post_details:
            file_name = post.image_filename 
            if file_name is not None:           
                key = f"{company_id}/{campaign_id}/{file_name}"  
                object_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
                object_urls.append(object_url)

                local_path = os.path.join(local_directory, os.path.basename(key))
                if not os.path.exists(local_path):
                    s3.download_file(bucket_name, key, local_path)
                    local_paths.append(local_path)
                else:
                    logger.info(f"File {local_path} already present skipping...")   

        return local_paths
    
    except Exception as error:
        logger.error(f"Error while getting post images from S3 : {error}")
        raise S3DownloadException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def create_zip_file(file_paths, zip_file_path):
    with zipfile.ZipFile(zip_file_path, 'w') as zip_file:
        for file_path in file_paths:
            zip_file.write(file_path, os.path.basename(file_path))


def extract_data_and_write_to_txt(campaign_id):
    try:
        db = SessionLocal()

        campaign_details = (db.query(
                            Campaign.name,
                            Campaign.product_info,
                            Campaign.optional_info,
                            SocialMedia.social_media_name,
                            Post.caption,
                            Post.image_filename,
                            Post.scheduled_time
                        )
                        .join(Campaign, Post.campaign_id == Campaign.campaign_id)
                        .join(SocialMedia, Post.social_media_id == SocialMedia.social_media_id)
                        .filter(
                            Campaign.campaign_id == campaign_id,
                            Campaign.is_deleted == 0,
                            Post.is_deleted == 0
                        ).all()
                    )
        
        columns = ['Campaign Name', 'Product Information', 'Additional Guidance', 'Social Media Platform', 'Caption', 'Image Filename', 'Scheduled Time (UTC)']
        df = pd.DataFrame(campaign_details, columns=columns)
        campaign_name = df['Campaign Name'].tolist()[0]

        local_directory = 'temp'
        os.makedirs(local_directory, exist_ok=True)
        file_path = os.path.join(local_directory, os.path.basename(f"{campaign_name}.csv"))

        # Writing to CSV
        df.to_csv(file_path, index=False, encoding='utf-8')
        logger.info(f"Campaign content retrieved and saved to the file: {file_path}")

        return file_path
    
    except Exception as error:
        logger.error(f"Error while retrieving and writing the campaign contents: {error}")
        raise CampaignFileCreationException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def update_campaign_and_post_status(campaign_id, user_id):
    try:
        logger.info("Updating campaign and post details in database...")
        db = SessionLocal()

        db.query(Campaign).filter(Campaign.campaign_id == campaign_id).update({
                        "modified_date": func.now(),
                        "modified_by": user_id,
                        "is_downloaded": True,
                      })

        post_details = db.query(Post).filter(
                            Post.campaign_id == campaign_id, 
                            Post.is_deleted == 0,
                            ).all()
        
        for post in post_details:
            db.query(Post).filter(Post.post_id == post.post_id).update({
                        "modified_date": func.now(),
                        "modified_by": user_id,
                        "is_downloaded": True,
                      })
        
        db.commit()
        logger.info("Campaign and post download status are updated successfully!")
        
    except Exception as error:
        print(error)
        logger.error(f"Error while updating campaign status in database: {error}")
        raise DownloadCampaignException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

def get_user_campaign_post_list(user_id, campaign_id, company_id, page, page_size):
    try:
        user_post_details = []
        total_count = 0
        db = SessionLocal()
        post_lists = db.query(Post).filter(
            and_(Post.created_by == user_id, Post.campaign_id == campaign_id, Post.is_deleted == False)
        ).order_by(desc(Post.post_id)).limit(page_size).offset((page - 1) * page_size).all()
        
        total_count = db.query(Post).filter(
            and_(Post.created_by == user_id, Post.campaign_id == campaign_id, Post.is_deleted == False)
        ).count()
        
        prefix = 'post_list_thumbnail'
        
        if post_lists:
            for post_list in post_lists:                
                path_info = create_image_path(post_list.image_filename, company_id, campaign_id, prefix)
                post_id = post_list.post_id
                compaign_social_media_mapping = db.query(CampaignSocialMediaMapping).filter(CampaignSocialMediaMapping.post_id == post_id).first()
                if compaign_social_media_mapping:
                    post_url = compaign_social_media_mapping.post_url
                else:
                    post_url = " "
                    
                user_post_details.append({
                    "post_id" : post_list.post_id,
                    "caption" : post_list.caption,
                    "post_url" : post_url,
                    "social_media" : post_list.social_media_id,  
                    "status": post_list.status,         
                    "errors":  post_list.errors if post_list.errors is not None else "",         
                    "scheduled_datetime" : post_list.scheduled_time,
                    "created_date": post_list.created_date,
                    "image_path" : path_info["path"]
                })
                
        logger.info(f"Campaign post details for user {user_id} with campaign {campaign_id} retrieved successfully !")
        return user_post_details, total_count
    except Exception as error:
        logger.error(f"Error while obtaining campaign post details for user {user_id} : {error}")
        raise CampaignPostDetailException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def create_image_path(file_name, company_id, campaign_id, prefix):
    try:
        logger.info("Creating image path and base64 conversion")
        prefix_values = ["campaign_list_thumbnail", "post_list_thumbnail", "show_images_thumbnail", "edit_thumbnail"]
        if prefix in prefix_values:
            image_path = f"https://{bucket_name}.s3.amazonaws.com/{company_id}/{campaign_id}/{prefix}_{file_name}"
            converted_base64_image = convert_image_format(image_path)
        logger.info("Image path created and converted to base64 successfully !")
        return {"name" : file_name, "path" : converted_base64_image}
    except Exception as error:
        logger.error(f"Error while generating image path for campaign {campaign_id} : {error}")
        raise ImagePathException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

        
def get_product_information(campaign_id):
    try:
        db = SessionLocal()
        get_campaign_id = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        if get_campaign_id:
            logger.info("Product information retrieved successfully !")
            return get_campaign_id.product_info
        else:
            raise ProductInformationException()
    except Exception as error:
        logger.error(f"Product information not found for this campaign id {campaign_id} : {error}")
        raise ProductInformationException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def check_file_extension(file_extension):
    try:
        allowed_extensions = ["jpg", "jpeg", "png"]
        if file_extension not in allowed_extensions:
            logger.error(f"Particular file extension {file_extension} is not supported")
            raise FileExtensionException()
        else:
            logger.info("File extension supported")
            return True
    except Exception as error:
        logger.error(f"Error while checking file extension : {error}")
        raise FileExtensionException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def create_thumbnails(image_file, thumbnail_size):
    try:        
        image_thumbnails = []
        for sizes in thumbnail_size:
            image_copy = image_file.copy()
            image_copy.thumbnail(sizes)
            image_thumbnails.append(image_copy)
            logger.info(f"Thumbnail generated for image with size {sizes}")
        logger.info("Thumbnails created successfully")
        return image_thumbnails
    except Exception as error:
        logger.error(f"Error while generating thumbnail for image : {error}")
        raise GenerateThumbnailException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def load_image_to_s3(image_thumbnails, timestamp, prefix, thumbnail_values):
    try:
        
        for index, (thumbnail_image, value) in enumerate(zip(image_thumbnails, thumbnail_values)):
            thumbnail_filename = f"{value}_{timestamp}.png"
            thumbnail_key = f"{prefix}{thumbnail_filename}"
            thumbnail_bytes = io.BytesIO()
            thumbnail_image.save(thumbnail_bytes, format="png")
            thumbnail_bytes.seek(0)
            s3.upload_fileobj(thumbnail_bytes, bucket_name, thumbnail_key)
            
        logger.info("Thumbnail images uploaded successfully !")

    except Exception as error:
        logger.error(f"Error while uploading images to s3: {error}")        
        raise UploadImageToS3Exception()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

def transfer_s3_images(super_admin_campaign_id, super_admin_company_id, new_campaign_id, company_id):
    s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY)

    # Define the S3 paths for the original and new campaigns
    original_path = f"{super_admin_company_id}/{super_admin_campaign_id}/"
    new_path = f"{company_id}/{new_campaign_id}/"

    try:
        # List objects in the original campaign folder
        objects = s3.list_objects_v2(Bucket=bucket_name, Prefix=original_path)

        # Copy each object to the new campaign folder
        for obj in objects.get('Contents', []):
            key = obj['Key']
            new_key = key.replace(original_path, new_path)
            s3.copy_object(Bucket=bucket_name, CopySource={'Bucket': bucket_name, 'Key': key}, Key=new_key)

        return True

    except Exception as error:
        logger.error(f"Error while cloning s3 images:{error}")
        raise CloneCampaignException()
        
        
def clone_s3_images(original_campaign_id, new_campaign_id, company_id):
    s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY)

    # Define the S3 paths for the original and new campaigns
    original_path = f"{company_id}/{original_campaign_id}/"
    new_path = f"{company_id}/{new_campaign_id}/"

    try:
        # List objects in the original campaign folder
        objects = s3.list_objects_v2(Bucket=bucket_name, Prefix=original_path)

        # Copy each object to the new campaign folder
        for obj in objects.get('Contents', []):
            key = obj['Key']
            new_key = key.replace(original_path, new_path)
            s3.copy_object(Bucket=bucket_name, CopySource={'Bucket': bucket_name, 'Key': key}, Key=new_key)

        return True

    except Exception as error:
        logger.error(f"Error while cloning s3 images:{error}")
        raise CloneCampaignException()
    

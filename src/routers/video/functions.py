from fastapi import UploadFile
from src.routers.video.exceptions import FBVideoPublishException, VideoPublishException, InvalidUsernameException
from src.database import SessionLocal
from src.read_secrets import config
from src import logger_setup
from datetime import datetime
from PIL import Image
import boto3
import os
from moviepy.editor import VideoFileClip
import tempfile
import base64
from io import BytesIO
import requests
import io
import time
import facebook as fb
import json
from PIL import Image, ImageDraw, ImageFont
import random

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()
    
bucket_name = config['aws_bucket_name']
AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']
fb_app_id= config["fb_app_id"]
UPLOAD_API_URL = "https://graph.facebook.com/v20.0"

def upload_video_to_s3(video_file: UploadFile, user_id: int, upload_video_id: int):
    try:
        s3_client = boto3.client('s3', 
                                aws_access_key_id=AWS_ACCESS_KEY_ID, 
                                aws_secret_access_key=AWS_SECRET_ACCESS_KEY)
        
        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))
        video_filename = f"original_video_{timestamp}.mp4"
        s3_key = f"video/{user_id}/{upload_video_id}/{video_filename}"

        # Upload the video file to S3
        s3_client.upload_fileobj(video_file.file, bucket_name, s3_key, ExtraArgs={"ContentType": video_file.content_type})
        s3_url = f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"
        logger.info(f"Video uploaded to {s3_url}")

        return video_filename, s3_url
    
    except Exception as e:
        logger.error(f"Error uploading video: {e}")
        raise e
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def download_video_from_s3(s3_url: str):
    try:
        s3_client = boto3.client('s3', 
                                aws_access_key_id=AWS_ACCESS_KEY_ID, 
                                aws_secret_access_key=AWS_SECRET_ACCESS_KEY)
        
        # Parse S3 key from the URL
        s3_key = s3_url.replace(f"https://{bucket_name}.s3.amazonaws.com/", "")
        
        # Create a temporary file to download the video
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_video_file:
            s3_client.download_fileobj(bucket_name, s3_key, temp_video_file)
            temp_video_path = temp_video_file.name
        
        return temp_video_path
    
    except Exception as e:
        logger.error(f"Error downloading video: {e}")
        raise e
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def generate_thumbnail_with_moviepy(video_path: str, output_path: str):
    try:
        # Create the directory for the thumbnail if it does not exist
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # Load the video file from the temporary path
        with VideoFileClip(video_path) as video:
            thumbnail_path = f"{output_path}.jpg"
            video.save_frame(thumbnail_path, t=1)  # Get frame at 1 second

        return thumbnail_path

    except Exception as e:
        logger.error(f"Error generating thumbnail with MoviePy: {e}")
        raise e
    finally:
        # Clean up the temporary video file
        if os.path.exists(video_path):
            os.remove(video_path)
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

            

def upload_thumbnail_to_s3(thumbnail_path: str, user_id: int, upload_video_id: int, timestamp):
    try:
        s3_client = boto3.client('s3', 
                                aws_access_key_id=AWS_ACCESS_KEY_ID, 
                                aws_secret_access_key=AWS_SECRET_ACCESS_KEY)
        thumbnail_filename = f"thumbnail_{timestamp}.png"
        s3_key = f"video/{user_id}/{upload_video_id}/{thumbnail_filename}"

        # Upload the thumbnail to S3
        with open(thumbnail_path, "rb") as f:
            s3_client.upload_fileobj(f, bucket_name, s3_key, ExtraArgs={"ContentType": "image/jpeg"})
        logger.info(f"Thumbnail uploaded to S3: {s3_key}")

        return thumbnail_filename 
    except Exception as e:
        logger.error(f"Error uploading thumbnail: {e}")
        raise e
    finally:
        # Clean up local file
        if os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

        
def upload_thumbnail_to_s3(thumbnail_path: str, user_id: int, upload_video_id: int, timestamp):
    try:
        # Initialize S3 client
        s3_client = boto3.client('s3',
                                 aws_access_key_id=AWS_ACCESS_KEY_ID,
                                 aws_secret_access_key=AWS_SECRET_ACCESS_KEY)

        # Upload original thumbnail to S3
        original_thumbnail_filename = f"original_thumbnail_{timestamp}.png"
        original_s3_key = f"video/{user_id}/{upload_video_id}/{original_thumbnail_filename}"
        with open(thumbnail_path, "rb") as f:
            s3_client.upload_fileobj(f, bucket_name, original_s3_key, ExtraArgs={"ContentType": "image/png"})
        logger.info(f"Original thumbnail uploaded to S3: {original_s3_key}")

        # Open and resize the image to 56x56
        with Image.open(thumbnail_path) as img:
            img_resized = img.resize((56, 56))
            resized_thumbnail_path = f"/tmp/resized_list_thumbnail_{timestamp}.png"
            img_resized.save(resized_thumbnail_path, format="PNG")

        # Upload resized thumbnail to S3
        resized_thumbnail_filename = f"resized_list_thumbnail_{timestamp}.png"
        resized_s3_key = f"video/{user_id}/{upload_video_id}/{resized_thumbnail_filename}"
        with open(resized_thumbnail_path, "rb") as f:
            s3_client.upload_fileobj(f, bucket_name, resized_s3_key, ExtraArgs={"ContentType": "image/png"})
        logger.info(f"Resized thumbnail uploaded to S3: {resized_s3_key}")

        return original_thumbnail_filename, resized_thumbnail_filename


    except Exception as e:
        logger.error(f"Error uploading thumbnail: {e}")
        raise e
    finally:
        # Clean up local files
        if os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)
        if os.path.exists(resized_thumbnail_path):
            os.remove(resized_thumbnail_path)

        # Log cleanup and upload to S3
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3_client.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def fetch_image_from_s3(s3_url: str) -> bytes:
    try:
        # Initialize boto3 S3 client
        s3_client = boto3.client('s3', 
                                 aws_access_key_id=AWS_ACCESS_KEY_ID, 
                                 aws_secret_access_key=AWS_SECRET_ACCESS_KEY)
        
        # Parse S3 key from the URL
        bucket_name = s3_url.split('.')[0].replace('https://', '')  # e.g. bucket_name
        s3_key = '/'.join(s3_url.split('/')[3:])  # e.g. path/to/image

        # Download the image from S3 into memory
        image_data = BytesIO()
        s3_client.download_fileobj(bucket_name, s3_key, image_data)
        image_data.seek(0)

        return image_data.read()

    except Exception as e:
        logger.error(f"Error fetching image from S3: {e}")
        raise e
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def convert_image_to_base64(image_data: bytes) -> str:
    try:
        # Convert the image data to base64
        base64_image = base64.b64encode(image_data).decode('utf-8')
        return base64_image
    except Exception as e:
        logger.error(f"Error converting image to base64: {e}")
        raise e
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
 
        

def convert_image_format(s3_url: str) -> str:
    try:
        # Fetch the image from S3 and convert it to base64
        image_data = fetch_image_from_s3(s3_url)
        return convert_image_to_base64(image_data)
    except Exception as e:
        logger.error(f"Error converting image to base64: {e}")
        raise e
        
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def publish_video_to_instagram(insta_account_id, user_access_token, s3_url, insta_caption, user_tags, cover_url):
    try:
        INSTAGRAM_API_URL = "https://graph.facebook.com/v20.0"
        
        # Step 1: Create Media Container
        create_media_url = f"{INSTAGRAM_API_URL}/{insta_account_id}/media"

        params = {
            "access_token": user_access_token,
            "media_type": "REELS",  
            "video_url": s3_url,
            "caption": insta_caption,
            "user_tags":json.dumps(user_tags),
            "cover_url": cover_url
        }

        try:
            # Create media container
            response = requests.post(create_media_url, params=params)
            response_data = response.json()
            if response.status_code != 200:
                response_error = response_data.get("error", {})
                if response_error.get("code") == 110 and response_error.get("error_subcode") == 2207018:
                    logger.error(f"Invalid user id or private account: {response_error.get('error_user_msg')}")
                    raise InvalidUsernameException(response_error.get("error_user_msg"))
            
            container_id = response.json().get("id")
            if not container_id:
                logger.error(f"Failed to create media container - {response.text}")
                raise error
            
            logger.info(f"Media container created: {container_id}")

        except requests.RequestException as error:
            logger.error(f"Error creating media container: {error}")
            raise error

        # Step 2: Check the video upload status
        status_url = f"{INSTAGRAM_API_URL}/{container_id}"
        check_params = {
            "access_token": user_access_token,
            "fields": "status_code"
        }
        
        upload_finished = False
        while not upload_finished:
            try:
                status_response = requests.get(status_url, params=check_params)
                status_response.raise_for_status()
                status_data = status_response.json()
                status_code = status_data.get("status_code")
                logger.info(f"Upload status: {status_code}")
                
                if status_code == "FINISHED":
                    upload_finished = True
                else:
                    time.sleep(5)  # Wait before checking the status again
                
            except requests.RequestException as error:
                logger.error(f"Error checking upload status: {error}")
                raise error

        # Step 3: Publish the media once upload is complete
        publish_media_url = f"{INSTAGRAM_API_URL}/{insta_account_id}/media_publish"
        publish_params = {
            "access_token": user_access_token,
            "creation_id": container_id,
        }

        try:
            publish_response = requests.post(publish_media_url, params=publish_params)
            publish_response.raise_for_status()
            media_id = publish_response.json().get("id")
            if not media_id:
                logger.error(f"Failed to publish media.{response.text}")
                raise error
            
            logger.info(f"Media published successfully: {media_id}")
            return  media_id
        
        except requests.RequestException as error:
            logger.error(f"Error publishing media: {error}")
            raise error
    
    except InvalidUsernameException:
        raise InvalidUsernameException(response_error.get("error_user_msg"))
    except Exception as error:
        logger.error(f"Error while uploading video to instagram: {error}")
        raise VideoPublishException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

    



def publish_video_to_facebook(fb_caption, page_at, page_id, s3_url, title):
    try:

        video_path = download_video_from_s3(s3_url)
        logger.info(f"Temp Video path: {video_path}")

        url = f'https://graph-video.facebook.com/v20.0/{page_id}/videos'


        # Video upload payload
        payload = {
            'access_token': page_at,  # Make sure to replace this with the correct access token
            'title': title,
            'description': fb_caption
        }

        # Open the file in binary mode
        with open(video_path, 'rb') as video_file:
            files = {'source': video_file}

            # Send the POST request to Facebook API
            response = requests.post(url, files=files, data=payload, verify=True)

        # Check response status
        if response.status_code == 200:
            logger.info("Video uploaded successfully to facebook")
            return response.json()["id"]
        else:
            logger.error(f"Failed to upload video. Status Code: {response.status_code}")
            logger.error(f"Response: {response.text}")
            raise error
        
    except Exception as error:
        logger.error(f"Error while uploading video to facebook: {error}")
        raise FBVideoPublishException()
    
    finally:
        if os.path.exists(video_path):
            os.remove(video_path)
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

emoji_list = ['👍', '✨', '🌟', '🔥', '💪', '🎉', '💥', '🎯']


def create_cover_image_for_instagram(upload_video_id, thumbnail_s3_url, user_id, overlay_text):
    try:
        # Step 1: Download the thumbnail image from S3
        response = requests.get(thumbnail_s3_url)
        if response.status_code != 200:
            logger.error("Error fetching thumbnail from S3.")
            raise error

        # Step 2: Open the image and set up drawing context
        thumbnail_image = Image.open(io.BytesIO(response.content))
        draw = ImageDraw.Draw(thumbnail_image)

        # Load a bold sans-serif font (Arial Bold) for the text
        try:
            font = ImageFont.truetype("arialbd.ttf", size=40)
        except IOError:
            font = ImageFont.load_default()  # Fallback to default if custom font fails

        # Dynamically adjust font size based on image width
        font_size = max(thumbnail_image.width // 15, 20)
        font = ImageFont.truetype("arialbd.ttf", font_size)

        # Calculate text size and position for center alignment using textbbox
        text_bbox = draw.textbbox((0, 0), overlay_text, font=font)
        text_width, text_height = text_bbox[2] - text_bbox[0], text_bbox[3] - text_bbox[1]
        text_x = (thumbnail_image.width - text_width) // 2
        text_y = (thumbnail_image.height - text_height) // 2 - 300  # Move text 60 pixels higher

        # Define colors
        outline_color = (0, 0, 0)  # Black outline
        fill_color = (173, 216, 230)  # Light Blue for the text fill

        # Add a black outline around the text by drawing it multiple times with slight offsets
        outline_offset = 3
        for dx in range(-outline_offset, outline_offset+1):
            for dy in range(-outline_offset, outline_offset+1):
                if dx != 0 or dy != 0:
                    draw.text((text_x + dx, text_y + dy), overlay_text, font=font, fill=outline_color)

        # Add the main light blue text on top
        draw.text((text_x, text_y), overlay_text, font=font, fill=fill_color)

        # Step 3: Choose a random emoji from the list for top and bottom placement
        random_emoji = random.choice(emoji_list)

        # Use a larger font size for the emojis
        emoji_font = ImageFont.truetype("seguiemj.ttf", size=60)  # Adjusted size for emojis

        # Calculate the size of the emoji using textbbox
        emoji_bbox = draw.textbbox((0, 0), random_emoji, font=emoji_font)
        emoji_width, emoji_height = emoji_bbox[2] - emoji_bbox[0], emoji_bbox[3] - emoji_bbox[1]

        # Adjust the position for top and bottom emojis in vertical thumbnails
        emoji_x_top = text_x - emoji_width - 10  # Position the top emoji to the left of the text
        emoji_y_top = text_y - emoji_height - 10  # Position the top emoji above the text, with more space if needed

        emoji_x_bottom = text_x + text_width + 10  # Position the bottom emoji to the right of the text
        emoji_y_bottom = text_y + text_height + 10  # Position the bottom emoji further down below the text

        # Adjusting for the vertical thumbnail by moving the emojis closer to the text
        if thumbnail_image.height > thumbnail_image.width:  # Detect vertical thumbnail
            emoji_y_top = text_y - emoji_height - 5  # Slightly closer for vertical layout
            emoji_y_bottom = text_y + text_height + 5  # Slightly closer for vertical layout

        # Draw the top-left emoji
        draw.text((emoji_x_top, emoji_y_top), random_emoji, font=emoji_font, fill=(255, 255, 255))

        # Draw the bottom emoji directly below the text
        draw.text((emoji_x_bottom, emoji_y_bottom), random_emoji, font=emoji_font, fill=(255, 255, 255))

        # Step 4: Save the modified image locally
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        local_filename = f"cover_image_{timestamp}.png"
        thumbnail_image.save(local_filename, format="PNG")

        logger.info(f"Cover image saved locally as: {local_filename}")

        s3_client = boto3.client('s3',
                                 aws_access_key_id=AWS_ACCESS_KEY_ID,
                                 aws_secret_access_key=AWS_SECRET_ACCESS_KEY)

        # Step 5: Upload the cover image to S3
        with open(local_filename, "rb") as file:

            s3_key = f"video/{user_id}/{upload_video_id}/{local_filename}"

            s3_client.upload_fileobj(file, bucket_name, s3_key)

        return local_filename
    
    except Exception as error:
        logger.error(f"Error while creating cover image:{error}")
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

    

    

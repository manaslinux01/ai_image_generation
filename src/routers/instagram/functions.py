from src.database import SessionLocal
from src.schemas import CompanySocialMediaMapping, Post, UserInstagramAccount
from src.routers.instagram.instagramexceptions import AccessTokenDecryptionException, LinkInstagramException,\
AccessTokenValidationException, InstaLengthExceedException, InstagramException
from src.functions import  update_post_data, insert_campaign_social_media_mapping
from src.cryptography import decrypt_string
from src import logger_setup
from sqlalchemy import func
from datetime import datetime
import requests
import json
import io

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

post_error = "Post error updated in database"

                            
def update_db_after_posting(campaign_id, post_id, insta_post_url , user_id, social_media_id, company_id):
    try:
        logger.info("Updating instagram details to database...")

        update_data = {
                "status": "3",
                "modified_by": user_id,
                "modified_date": func.now()
        }

        update_post_data(post_id, update_data)
        insert_campaign_social_media_mapping(campaign_id, post_id, social_media_id, insta_post_url, user_id, company_id)
        logger.info(f"post id: {post_id} posted in instagram successfully")
        
    except Exception as error:
            logger.error(f"Error while updating the post details to database: {error}")
            raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

def post_insta_image(company_id, post_id, social_media_id, user_id,campaign_id,instagram_caption, instagram_image_url):
    try:
        logger.info(f"Posting in instagram for post_id: {post_id}")
        db=SessionLocal()

        social_media = db.query(CompanySocialMediaMapping).filter_by(
            company_id=company_id, social_media_id=social_media_id, created_by = user_id
        ).first()
        
        if social_media:
            try:    
                logger.info("Decrypting access tokens from database...")
                fb_access_token=decrypt_string(social_media.user_access_token)
                instagram_account_id=social_media.insta_page_id
            except Exception as error:
                logger.error("Error while decrypting instagram access tokens")
                raise AccessTokenDecryptionException()

            if social_media.islinked == 0:
                logger.error("Error: Instagram account of this user has not been linked")
                raise LinkInstagramException()
               
        # Check length of facebook caption
        instagram_caption_length = len(instagram_caption)
        logger.info("Facebook caption length check")
        if instagram_caption_length > 2200:
            logger.error("Error: Length of the instagram caption is greater than 2200 characters.")
            raise InstaLengthExceedException()

        post_url = f'https://graph.facebook.com/v17.0/{instagram_account_id}/media'

        payload = {
        'image_url': instagram_image_url,
        'caption': instagram_caption,
        'access_token': fb_access_token
        }        
        r = requests.post(post_url, data=payload)
        results = json.loads(r.text)
        if 'error' in results:
            logger.error("Error while posting campaign in instagram")
            logger.error(results["error"]["message"])
            raise AccessTokenValidationException()
        if 'id' in results:
            creation_id = results['id']
            second_url = f'https://graph.facebook.com/v17.0/{instagram_account_id}/media_publish'
            second_payload = {
            'creation_id': creation_id,
            'access_token': fb_access_token,
            }
            r = requests.post(second_url, data=second_payload)
            insta_post_id=json.loads(r.text)
            logger.info("Image uploaded in Instagram account")

            #get post id
        if 'id' in insta_post_id:
            c_id=insta_post_id['id']
            #post_url for insta
            url=f"https://graph.facebook.com/v18.0/{c_id}?fields=media_url,permalink,shortcode&access_token={fb_access_token}"
            response = requests.get(url)
            insta_post_url= response.json()["permalink"]
            logger.info("Retrieved the post url")  
     
            update_db_after_posting(campaign_id, post_id, insta_post_url, user_id, social_media_id, company_id)
                
    except AccessTokenDecryptionException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in Instagram"
        logger.error(post_error)
        db.commit()
        raise AccessTokenDecryptionException()
    except AccessTokenValidationException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Invalid or expired social media keys"
        logger.error(post_error)
        db.commit()
        raise AccessTokenValidationException()
    except LinkInstagramException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Instagram account not linked"
        logger.error(post_error)
        db.commit()
        raise LinkInstagramException()
    except InstaLengthExceedException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Your instagram caption must be lesser than 2200 characters"
        logger.error(post_error)
        db.commit()
        raise InstaLengthExceedException()
    except Exception as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in Instagram"
        logger.error(post_error)
        db.commit()
        logger.error(f"Error while posting campaign to instagram: {error}")
        raise InstagramException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
    


def add_instagram_account(user_id, access_token,instagram_account_id,instagram_username, fb_page_name):
    try:
        db = SessionLocal()
        new_user_instagram_account = UserInstagramAccount(
                                    user_id = user_id,
                                    user_access_token = access_token,
                                    insta_page_id =  instagram_account_id,
                                    insta_username = instagram_username,
                                    fb_page_name = fb_page_name
                                    )
        db.add(new_user_instagram_account)
        db.commit()
        logger.info(f"Added new instagram account successfully for user_id: {user_id}")
    except Exception as error:
            logger.error(f"Error while adding the instagram account to database: {error}")
            raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

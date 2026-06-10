from src.database import SessionLocal
from src.schemas import CompanySocialMediaMapping, Post
from src.routers.facebook.facebookexceptions import FBLengthExceedException, ImageUrlException,\
AccessTokenValidationException, AccessTokenUnavailableException, LinkFacebookException,\
AccessTokenDecryptionException, FacebookException
from src.functions import  update_post_data, insert_campaign_social_media_mapping
from src.schemas import UserFacebookPages
from src.cryptography import decrypt_string
from src import logger_setup
from sqlalchemy import func
from datetime import datetime
import facebook as fb
import requests
import io

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

post_error = "Post error updated in database"

def decrypt_access_token(islinked, page_access_token):
    try:
        if islinked == 0:
                logger.error("Error: Facebook account of this user has not been linked")
                raise LinkFacebookException()
        page_at=decrypt_string(page_access_token)
        return page_at
    except LinkFacebookException as error:
        raise LinkFacebookException()
    except Exception as error:
        logger.error(f"Error while decrypting facebook access tokens; {error}")
        raise AccessTokenDecryptionException()
    

def post_graph_api(page_at, image_bytes, facebook_caption):
    try:
        try:
            # Use the 'facebook-sdk' library to interact with the Facebook Graph API
            graph = fb.GraphAPI(page_at)

            # Upload the image to Facebook and get the media ID
            re = graph.put_photo(image=image_bytes, message=facebook_caption, published=True)
            logger.info("Image uploaded in facebook page")

        except fb.GraphAPIError as error:
            logger.error(f"Error in validating the access token: {error}")
            raise AccessTokenValidationException()
        
        # Upload the image to Facebook and get the media ID
        if 'post_id' in re:
            post_id = re['post_id']
            fb_post_url=f"https://www.facebook.com/{post_id}"
            logger.info("Retrieved the post url")  
        return fb_post_url
    except AccessTokenValidationException as error:
        raise AccessTokenValidationException()
    except Exception as error:
        logger.error(f"Error while posting  to facebook: {error}")
        raise FacebookException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

                            
def update_db_after_posting(campaign_id, post_id, fb_post_url , user_id, social_media_id, company_id):
    try:
        logger.info("Updating facebook details to database...")

        update_data = {
                "status": "3",
                "modified_by": user_id,
                "modified_date": func.now()
        }

        update_post_data(post_id, update_data)
        insert_campaign_social_media_mapping(campaign_id, post_id, social_media_id, fb_post_url, user_id, company_id)
        logger.info(f"post id: {post_id} posted in facebook successfully")
        
    except Exception as error:
            logger.error(f"Error while updating the post details to database: {error}")
            raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

def post_fb_image(company_id, post_id, social_media_id, user_id,campaign_id,facebook_caption, facebook_image_url):
    try:
        logger.info(f"Posting in facebook for post_id: {post_id}")
        global page_at
        db=SessionLocal()

        social_media = db.query(CompanySocialMediaMapping).filter_by(
            company_id=company_id, social_media_id=social_media_id, created_by = user_id
        ).first()

        if social_media:
            logger.info("Decrypting page access tokens from database...")
            page_at=decrypt_access_token(social_media.islinked, social_media.page_access_token)

        if page_at is None:
            logger.error("Error: Access token not available. Please complete Facebook OAuth first.")
            raise AccessTokenUnavailableException()
         # Fetch the image from the URL as bytes
        image_response = requests.get(facebook_image_url)
        if image_response.status_code != 200:
            logger.error("Error while fetching the image from the URL.")
            raise ImageUrlException()
        logger.info("Image converted to bytes")
        image_bytes = image_response.content

        # Check length of facebook caption
        facebook_caption_length = len(facebook_caption)
        logger.info("Facebook caption length check")
        if facebook_caption_length > 63206:
            logger.error("Error: Length of the facebook caption is greater than 63206 characters.")
            raise FBLengthExceedException()
        else:
            fb_post_url = post_graph_api(page_at, image_bytes, facebook_caption)
            update_db_after_posting(campaign_id, post_id, fb_post_url, user_id, social_media_id, company_id)
    except AccessTokenUnavailableException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Invalid or expired social media keys"
        logger.error(post_error)
        db.commit()
        raise AccessTokenUnavailableException()
    except ImageUrlException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in Facebook"
        logger.info(post_error)
        db.commit()
        raise ImageUrlException()
    except FBLengthExceedException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Your facebook caption must be lesser than 63206 characters"
        logger.error(post_error)
        db.commit()
        raise FBLengthExceedException()
    except Exception as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in Facebook"
        logger.info(post_error)
        db.commit()
        logger.error(f"Error while posting campaign to facebook: {error}")
        raise FacebookException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



def add_user_facebook_pages(user_id, page_name, page_access_token, page_id, user_access_token):
    try:
        db = SessionLocal()
        new_user_facebook_pages = UserFacebookPages(
                                    user_id = user_id,
                                    fb_page_id = page_id,
                                    fb_page_name =  page_name,
                                    fb_page_access_token = page_access_token,
                                    user_access_token = user_access_token
                                    )
        db.add(new_user_facebook_pages)
        db.commit()
        logger.info(f"Added new facebook pages successfully for user_id: {user_id}")
    except Exception as error:
            logger.error(f"Error while adding the facebook pages to database: {error}")
            raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
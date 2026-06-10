from src.database import SessionLocal
from src.schemas import CompanySocialMediaMapping, Post
from src.cryptography import decrypt_string
from src.functions import  update_post_data, insert_campaign_social_media_mapping
from src.routers.twitter.twitterexceptions import TokenException, LinkTwitterException, \
TwitterPostingException, TwitterLengthExceedException, TwitterConnectionException, TwitterPostURLException
from src import logger_setup
from datetime import datetime
from sqlalchemy import func
import requests
import tweepy
from src.read_secrets import config
import io

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


bucket_name = config['aws_bucket_name']
post_error = "Post error updated in database"

def get_tweet_url(tweet_response):
    try:
        logger.info("Getting twitter post URL...")
        # Look for URLs in the tweet text
        response_data = tweet_response.data
        # Extract the 'text' and 'id' from the 'data' attribute
        tweet_text = response_data['text']

        # Find the URL in the tweet text
        start = tweet_text.rfind("https://t.co/")
        if start != -1:
            end = tweet_text.find(" ", start)
        if end == -1:
            end = len(tweet_text)

        tweet_url = tweet_text[start:end]
        logger.info("Twitter post URL received successfully!")
        return tweet_url
    
    except Exception as error:
        logger.error(f"Error while getting twitter url: {error}")        
        raise TwitterPostURLException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
            
            
def get_twitter_conn_v1(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret) -> tweepy.API:
    try:
        """Get twitter conn 1.1"""

        logger.info("Getting twitter 1.1 connection...")
        auth = tweepy.OAuth1UserHandler(tweet_api_key, tweet_api_secret)
        auth.set_access_token(
        tweet_access_token,
        tweet_access_token_secret,
        )

        logger.info("Twitter 1.1 connection established successfully")
        return tweepy.API(auth)
    
    except Exception as error:
        logger.error(f"Error while getting twitter 1.1 connection: {error}")        
        raise TwitterConnectionException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def get_twitter_conn_v2(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret) -> tweepy.Client:
    try:
        """Get twitter conn 2.0"""

        logger.info("Getting twitter 2.0 connection...")
        client = tweepy.Client(
        consumer_key=tweet_api_key,
        consumer_secret=tweet_api_secret,
        access_token=tweet_access_token,
        access_token_secret=tweet_access_token_secret,
        )

        logger.info("Twitter 2.0 connection established successfully")
        return client

    except Exception as error:
        logger.error(f"Error while getting twitter 2.0 connection: {error}")
        raise TwitterConnectionException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name) 



def check_linked_status(social_media):
    try:
        if social_media.islinked == 0:
            raise LinkTwitterException()
    except LinkTwitterException as error:
        logger.error(f"Twitter account of the user is not linked : {error}")
        raise LinkTwitterException()
    except Exception as error:
        logger.error(f"Error occurred while posting in twitter : {error}")
        raise TwitterPostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def validate_tweet_length(caption):
    try:
        tweet_length = len(caption)
        if tweet_length > 280:
            logger.error("Error: Length of the twitter caption is greater than 280 characters.")
            raise TwitterLengthExceedException()
    except TwitterLengthExceedException:
        logger.error("Caption length is exceeded")
        raise TwitterLengthExceedException()
    except Exception as error:
        logger.error(f"Error occurred while posting in twitter : {error}")
        raise TwitterPostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
                            
def update_db_after_posting(campaign_id, post_id, tweet_url, user_id, social_media_id, company_id):
    try:
        logger.info("Updating twitter details to database...")

        update_data = {
                "status": "3",
                "modified_by": user_id,
                "modified_date": func.now()
        }

        update_post_data(post_id, update_data)
        insert_campaign_social_media_mapping(campaign_id, post_id, social_media_id, tweet_url, user_id, company_id)
        logger.info(f"post id: {post_id} posted in twitter successfully")
        
    except Exception as error:
            logger.error(f"Error while updating the post details to database: {error}")
            raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        

def post_tweet(company_id, post_id, social_media_id, user_id, campaign_id, tweet_caption, tweet_image_url):
    
    try:
        logger.info(f"Posting  in twitter for post_id: {post_id}")    
        global tweet_api_key
        global tweet_api_secret
        global tweet_access_token
        global tweet_access_token_secret
        db=SessionLocal()

        social_media = db.query(CompanySocialMediaMapping).filter(
            CompanySocialMediaMapping.company_id == company_id, CompanySocialMediaMapping.social_media_id == social_media_id, CompanySocialMediaMapping.created_by == user_id
        ).first()

        if social_media:
            try:
                logger.info("Decrypting twitter access tokens from database...")
                tweet_api_key=decrypt_string(social_media.api_key)
                tweet_api_secret=decrypt_string(social_media.api_secret)
                tweet_access_token=decrypt_string(social_media.access_token)
                tweet_access_token_secret=decrypt_string(social_media.access_token_secret)
            except Exception as error:
                logger.error("Error while decrypting twitter access tokens")
                logger.error(f"Error: {error}")
                raise TokenException()
            
            check_linked_status(social_media)
    
        media_path=tweet_image_url
        response=requests.get(media_path)
        byte_io=io.BytesIO(response.content)

        try:
            validate_tweet_length(tweet_caption)
            client_v1 = get_twitter_conn_v1(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret)
            client_v2 = get_twitter_conn_v2(tweet_api_key, tweet_api_secret, tweet_access_token, tweet_access_token_secret)

            media = client_v1.media_upload(filename="image.jpg",file=byte_io)
            media_id = media.media_id
                    
                # Post a tweet with the image using v2 client
            try:
                logger.info("Creating tweet...")
                tweet_response =client_v2.create_tweet(text=tweet_caption, media_ids=[media_id])
                tweet_url = get_tweet_url(tweet_response)
                logger.info("Tweet created in twitter successfully!")
            except Exception as error:
                logger.error(f"Error while posting to twitter: {error}")
                raise TwitterPostingException()
            
        except TwitterLengthExceedException:
            logger.error("Raising TwitterLengthExceedException")
            raise TwitterLengthExceedException()
        except TwitterPostingException as error:
            raise TwitterPostingException()
        except Exception as error:
            logger.error(f"Error while creating connection to twitter: {error}")
            raise TokenException() 
                
        update_db_after_posting(campaign_id, post_id, tweet_url, user_id, social_media_id, company_id)
    except LinkTwitterException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "X(Twitter) account not linked"
        logger.error(post_error)
        db.commit()
        raise LinkTwitterException()
    except TwitterLengthExceedException :
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Your tweet caption must be lesser than 280 characters"
        logger.error(post_error)
        logger.error("Raising TwitterLengthExceedException")
        db.commit()
        raise TwitterLengthExceedException()
    except TwitterPostingException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in X(Twitter)"
        logger.error(post_error)
        db.commit()
        raise TwitterPostingException()
    except TokenException as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Invalid or expired social media token and keys"
        logger.info(post_error)
        db.commit()
        raise TokenException()
    except Exception as error:
        post = db.query(Post).filter(Post.post_id == post_id).first()
        post.errors = "Unexpected error occurred while posting in X(Twitter)"
        logger.info(post_error)
        db.commit()
        logger.error(f"Error while posting campaign to twitter: {error}")
        raise TwitterPostingException()
    finally:        
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
    

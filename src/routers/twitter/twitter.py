from src.schemas import CompanySocialMediaMapping
from fastapi import APIRouter, Form,Request, Query, Depends
from fastapi.responses import RedirectResponse,JSONResponse
from src.database import SessionLocal
from src.cryptography import encrypt_string
from src.routers.twitter.twitterexceptions import  TwitterAuthorizationException, \
    TwitterUnlinkException
from src import logger_setup
from src.read_secrets import config
from sqlalchemy import func
from datetime import datetime
from src.routers.auth.auth_bearer import JWTBearer
import tweepy
import io
import json
from urllib.parse import urlparse, parse_qs




router=APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


bucket_name = config['aws_bucket_name']
tweet_callback_url=config["tweet_callback_url"]
# Replace with your Twitter API credentials
api_key = config["api_key"]
api_secret_key = config["api_secretkey"]
callback_redirect_url=config["callback_redirect_url"]


@router.get('/tweetauth', dependencies= [Depends(JWTBearer())])
async def index(request: Request,user_id:int=Query(...),
                company_id:int=Query(...),
                social_media_id:int=Query(...)):
    try:
        logger.info("Initiating API call for /tweetauth")
        db = SessionLocal()
        logger.info(f"Getting twitter authorization for the company id: {company_id}")
        
        auth = tweepy.OAuthHandler(api_key, api_secret_key,tweet_callback_url)
       
        auth_url = auth.get_authorization_url()

        # Parse the URL string
        parsed_url = urlparse(auth_url)

        # Extract the query parameters
        query_params = parse_qs(parsed_url.query)

        # Get the value of the 'oauth_token' parameter
        oauth_token = query_params.get('oauth_token', [''])[0]

        print("OAuth Token:", oauth_token)
        db.query(CompanySocialMediaMapping).filter(CompanySocialMediaMapping.created_by == user_id,
                                                    CompanySocialMediaMapping.company_id == company_id,
                                                    CompanySocialMediaMapping.social_media_id == social_media_id).update({"oauth_token":oauth_token})
        db.commit()
        logger.info("OAuth token update in database")
        
        response = JSONResponse({"auth_url": auth_url})
        logger.info("Authorization URL received from Twitter successfully!")
      
        return response
  
    except Exception as error:
        error_message = f"An error occurred: {str(error)}"
        logger.error(f"Error while linking to twitter account: {error_message}")
        raise TwitterAuthorizationException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

@router.get('/tweet_callback')
def callback(request: Request):
    try:
        logger.info("Initiating API call for /tweet_callback")
        db =SessionLocal()
        social_media_id = 2
        # Extract the denied parameter from the request query parameters
        denied_value = request.query_params.get('denied')
        if denied_value:
            # Handle user rejection here
            redirect_settings_url = f"{callback_redirect_url}?denied={denied_value}"
            logger.info("Redirecting twitter authorization for the denied user")
            return RedirectResponse(url = redirect_settings_url)
            
        oauth_token = request.query_params.get('oauth_token')
        print(oauth_token)
        oauth_verifier = request.query_params.get('oauth_verifier')
        company_social_media_mapping = db.query(CompanySocialMediaMapping).filter(CompanySocialMediaMapping.oauth_token == oauth_token).first()
        user_id = company_social_media_mapping.created_by
        company_id = company_social_media_mapping.company_id
       
        if oauth_token is None or oauth_verifier is None:
            logger.error("OAuth token or verifier not found in query parameters")
            return RedirectResponse(url=callback_redirect_url)
        
        auth = tweepy.OAuthHandler(api_key, api_secret_key)
        auth.request_token = {'oauth_token': oauth_token, 'oauth_token_secret': ''}
        access_token = auth.get_access_token(oauth_verifier)
        logger.info("Received access token from twitter")
    
        
        # Store the access tokens temporarily
        at = access_token[0]
        ats = access_token[1]
        auth.set_access_token(at, ats)
        api = tweepy.API(auth)

        # Make a request to the Twitter API to get the user's details
        user_info = api.verify_credentials()

        # Extract the Twitter username from the user's details
        twitter_username = user_info.screen_name
               
        logger.info("Saving access tokens in database...")
        existing_record= (
            db.query(CompanySocialMediaMapping).filter_by(company_id=company_id, created_by=user_id, social_media_id=social_media_id).first()
        )
            
        if existing_record:
            try:
                encrypted_api_key = encrypt_string(api_key)
                encrypted_api_secret_key = encrypt_string(api_secret_key)
                encrypted_access_token = encrypt_string(at)
                encrypted_access_token_secret = encrypt_string(ats)
            except Exception as error:
                logger.error("Error while encrypting twitter access tokens")
                return RedirectResponse(url=callback_redirect_url)
            
            db.query(CompanySocialMediaMapping).filter_by(
                company_id=company_id, created_by=user_id, social_media_id=social_media_id
            ).update(
                {
                    "api_key": encrypted_api_key,
                    "api_secret": encrypted_api_secret_key,
                    "access_token": encrypted_access_token,
                    "access_token_secret": encrypted_access_token_secret,
                    "twitter_username": twitter_username,
                    "islinked": 1,
                    "modified_by": user_id,
                    "modified_date": func.now() 
                }
            )
            db.commit()

        message= "X(Twitter) linked successfully"
        settings_page_url = f"{callback_redirect_url}?user_id={user_id}&company_id={company_id}&social_media_id={social_media_id}&message={message}"  # Replace with your actual settings page URL
        logger.info("X(Twitter) linked successfully!")
        return RedirectResponse(url=settings_page_url)
    
    except Exception as error:
        logger.error(f"Error while redirecting from twitter: {error}")
        return RedirectResponse(url=callback_redirect_url) 
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

@router.post("/unlink_twitter")
async def unlink_twitter(user_id:int=Form(...),company_id:int=Form(...),social_media_id:int=Form(...)):
    try:
        logger.info("Initiating API call for /unlink_twitter")
        db=SessionLocal()
        logger.info(f"Unlinking twitter for the user: {user_id}")
        existing_record=(
            db.query(CompanySocialMediaMapping).filter_by(company_id=company_id,created_by=user_id,social_media_id=social_media_id).first()
        )
        
        if existing_record:
            db.query(CompanySocialMediaMapping).filter_by(
                company_id=company_id,created_by=user_id,social_media_id=social_media_id
            ).update(
                {
                "api_key": None,
                "api_secret": None,
                "access_token": None,
                "access_token_secret": None,
                "twitter_username": None,
                "oauth_token": None,
                "islinked": 0,
                "modified_by": user_id,
                "modified_date": func.now()                   
                }
            )
            db.commit()

        logger.info("X(Twitter) unlinked successfully!")
        return {"message":"X(Twitter) unlinked successfully"}
    
    except Exception as error:
        logger.error(f"Error while unlinking to twitter account: {error}")        
        raise TwitterUnlinkException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
  
        

       
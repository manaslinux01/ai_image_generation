from fastapi import Query, Form,APIRouter,Request, Depends
from starlette.requests import Request
from starlette.responses import RedirectResponse,JSONResponse
from fastapi.responses import RedirectResponse
from src.database import SessionLocal
from src.schemas import CompanySocialMediaMapping, UserInstagramAccount
from src.cryptography import encrypt_string
from src import logger_setup
from ..auth.auth_bearer import JWTBearer
from .instagramexceptions import AccessTokenEncryptionException, DatabaseUpdateException,  \
    InstaUnlinkException, InstaLinkException, UserInstagramAccountListException
from src.routers.instagram.functions import add_instagram_account
from sqlalchemy import func
from datetime import datetime
from src.read_secrets import config
import requests
import json
import io
from pydantic import BaseModel
from src.cryptography import decrypt_string

router=APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


	
fb_redirect_uri=config["insta_redirect_uri"]
fb_app_id= config["fb_app_id"]
fb_app_secret = config["fb_app_secret"]
callback_redirect_url=config["insta_callback_redirect_url"]



# Constants
FB_GRAPH_API_VERSION = "v19.0"
FB_GRAPH_API_BASE_URL = f"https://graph.facebook.com/{FB_GRAPH_API_VERSION}/"
LOG_DATE_FORMAT = '%Y-%m-%d'
LOG_FILE_DATE_FORMAT = '%Y%m%d'

# Error messages
ERROR_AUTHORIZATION_FAILED = "authorization_failed"
ERROR_UNABLE_TO_RETRIEVE = "Unable to retrieve"

def update_social_media_mapping(
     company_id, user_id, social_media_id, user_access_token,insta_page_id, instagram_username, fb_page_name
):
    try:
        db =SessionLocal()
        existing_record= (
            db.query(CompanySocialMediaMapping).filter_by(company_id=company_id, created_by=user_id, social_media_id=social_media_id).first()
            )
        if existing_record:
            try:
                encrypted_user_access_token=encrypt_string(user_access_token)
            except Exception as error:
                logger.error("Error while encrypting instagram access tokens")
                raise AccessTokenEncryptionException()
            
            db.query(CompanySocialMediaMapping).filter_by(
                company_id=company_id, created_by=user_id, social_media_id=social_media_id
            ).update(
                {
                    "islinked": 1,
                    "user_access_token": encrypted_user_access_token,
                    "insta_page_id":insta_page_id,
                    "insta_username": instagram_username,
                    "fb_page_name": fb_page_name,
                    "modified_by": user_id,
                    "modified_date": func.now() 
                }
            )
            db.commit()

    except AccessTokenEncryptionException as error:
        raise AccessTokenEncryptionException()          
    except Exception as error:
        db.rollback()  # Rollback changes in case of an error
        logger.error(f"Error while updating database: {error}")
        raise DatabaseUpdateException()
    finally :
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get('/insta_auth', dependencies= [Depends(JWTBearer())])
async def index(request: Request,user_id:int=Query(...),
                company_id:int=Query(...),
                social_media_id:int=Query(...)):
    
    try:
        state = str(user_id) + "_" + str(company_id)
        auth_url = f"https://www.facebook.com/v19.0/dialog/oauth?client_id={fb_app_id}&redirect_uri={fb_redirect_uri}&state={state}&scope=pages_show_list,public_profile,instagram_basic,instagram_content_publish,business_management,pages_read_engagement"  # Adding required scopes
        response =  JSONResponse({"auth_url": auth_url})
    
        return response
    except Exception as error:
        logger.error(f"Error while linking to instagram account: {error}")
        raise InstaLinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

@router.post("/unlink_instagram")
async def unlink_instagram(user_id:int=Form(...),company_id:int=Form(...),social_media_id:int=Form(...)):
    try:
        db=SessionLocal()
        existing_record=(
            db.query(CompanySocialMediaMapping).filter_by(company_id=company_id,created_by=user_id,social_media_id=social_media_id).first()
        )
        
        if existing_record:
            db.query(CompanySocialMediaMapping).filter_by(
                company_id=company_id,created_by=user_id,social_media_id=social_media_id
            ).update(
                {
                    "islinked": 0,
                    "user_access_token": None,
                    "insta_page_id":None,
                    "insta_username" : None,
                    "fb_page_name": None,
                    "modified_by": user_id,
                    "modified_date": func.now()                     
                }
            )
            db.commit()
            logger.info("Instagram unlinked successfully !")
        return {"message":"instagram unlinked successfully"}
    
    except Exception as error:
        logger.error(f"Error while unlinking to instagram account: {error}")
        raise InstaUnlinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



# Helper functions
def exchange_code_for_access_token(code):
    token_url = f"{FB_GRAPH_API_BASE_URL}oauth/access_token"
    params = {
        "client_id": fb_app_id,
        "redirect_uri": fb_redirect_uri,
        "client_secret": fb_app_secret,
        "code": code
    }
    response = requests.get(token_url, params=params)
    if response.status_code == 200:
        return response.json().get("access_token")
    return None

def extend_access_token(short_access_token):
    extend_access_token_url = f"{FB_GRAPH_API_BASE_URL}oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": fb_app_id,
        "client_secret": fb_app_secret,
        "fb_exchange_token": short_access_token
    }
    response = requests.get(extend_access_token_url, params=params)
    if response.status_code == 200:
        return response.json().get("access_token")
    return None

def get_facebook_pages(access_token):
    pages_url = f"{FB_GRAPH_API_BASE_URL}me/accounts"
    params = {"access_token": access_token}
    response = requests.get(pages_url, params=params)
    if response.status_code == 200:
        return response.json().get("data", [])
    return None


def find_instagram_account(user_id, pages_data, access_token):
    instagram_account_id_flag = None
    for page in pages_data:
        fb_page_id = page.get("id")
        fb_page_name = page.get("name")
        if fb_page_id:
            instagram_account_url = f"{FB_GRAPH_API_BASE_URL}{fb_page_id}?fields=instagram_business_account&access_token={access_token}"
            response = requests.get(instagram_account_url)
            if response.status_code == 200:
                instagram_account_data = response.json().get("instagram_business_account", {})
                instagram_account_id = instagram_account_data.get("id")
                if instagram_account_id:
                    instagram_account_id_flag = instagram_account_id
                    instagram_username_url = f"{FB_GRAPH_API_BASE_URL}{instagram_account_id}?fields=biography%2Cid%2Cusername%2Cwebsite&access_token={access_token}"
                    username_response = requests.get(instagram_username_url)
                    instagram_username_data = username_response.json()
                    instagram_username = instagram_username_data.get("username")
                    add_instagram_account(user_id, access_token,instagram_account_id,instagram_username, fb_page_name)
    return instagram_account_id_flag


# Function to handle Instagram callback
@router.get('/insta_callback/')
def callback(request: Request):
    try:
        db = SessionLocal()
        code = request.query_params.get('code')
        state = request.query_params.get('state')
        # Splitting the state variable by underscore
        user_id_str, company_id_str = state.split('_')

        # Extract user ID from the first part of the split
        user_id = int(user_id_str)

        # Extract company ID from the second part of the split
        company_id = int(company_id_str)


        social_media_id = 3
        failed_redirect_settings_url = f"{callback_redirect_url}?user_id={user_id}&company_id={company_id}&social_media_id={social_media_id}&error={ERROR_AUTHORIZATION_FAILED}"
        user_instagram_account = db.query(UserInstagramAccount).filter(UserInstagramAccount.user_id == user_id).all()
        if user_instagram_account:
            for account in user_instagram_account:
                db.delete(account)
            db.commit()
        logger.info("Deleted user instagram accounts")
        if not code:
            logger.error("No authorization code received from Facebook.")
            return RedirectResponse(url=failed_redirect_settings_url)

        # Exchange code for short-lived access token
        access_token = exchange_code_for_access_token(code)
        if not access_token:
            logger.error(f"{ERROR_UNABLE_TO_RETRIEVE} access token.")
            return RedirectResponse(url=failed_redirect_settings_url)

        # Extend short-lived access token
        access_token = extend_access_token(access_token)
        if not access_token:
            logger.error(f"{ERROR_UNABLE_TO_RETRIEVE} long-lived access token.")
            return RedirectResponse(url=failed_redirect_settings_url)

        # Retrieve user's pages
        pages_data = get_facebook_pages(access_token)
        if not pages_data:
            logger.error("No pages for this account")
            return RedirectResponse(url=failed_redirect_settings_url)

        # Process pages to find Instagram Business Account ID
        instagram_account_id = find_instagram_account(user_id, pages_data, access_token)
        if not instagram_account_id:
            logger.error(f"{ERROR_UNABLE_TO_RETRIEVE} Instagram Business Account ID.")
            return RedirectResponse(url=failed_redirect_settings_url)

        # Redirect to settings page
        message = "Instagram linked successfully"
        settings_page_url = f"{callback_redirect_url}?user_id={user_id}&company_id={company_id}&social_media_id={social_media_id}&message={message}"
        return RedirectResponse(url=settings_page_url)

    except Exception as error:
        logger.error(f"Error while linking to Instagram account: {error}")
        return RedirectResponse(url=failed_redirect_settings_url)

    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime(LOG_DATE_FORMAT)}/logs_{current_time_utc.strftime(LOG_FILE_DATE_FORMAT)}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.get('/get_user_instagram_account_list', dependencies= [Depends(JWTBearer())] )
async def user_instagram_account_list(user_id:int = Query(...)):
    try:
        logger.info("Initiating 'get_user_instagram_account_list' API")
        db = SessionLocal()
        instagram_account_list = []
        user_instagram_account = db.query(UserInstagramAccount).filter(UserInstagramAccount.user_id == user_id).all()
        if user_instagram_account:
            for account in user_instagram_account:
                user_instagram_account_id = account.user_instagram_account_id
                insta_username = account.insta_username
                instagram_account_list.append({
                    "user_instagram_account_id": user_instagram_account_id,
                    "insta_username" : insta_username
                })
        logger.info("Instagram account list retrieved successfully")
        return {"instagram_account_list": instagram_account_list}
    except Exception as error:
        logger.error(f"Error while retrieving user instagram account list: {error}")
        raise UserInstagramAccountListException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

@router.post("/link_selected_instagram_account")
async def link_instagram_account(user_instagram_account_id: int = Form(...), user_id: int = Form(...), social_media_id: int = Form(...)):
    try:
        logger.info("Initiating '/link_selected_instagram_account' API")
        db = SessionLocal()
        user_instagram_account = db.query(UserInstagramAccount).filter(UserInstagramAccount.user_instagram_account_id == user_instagram_account_id,
                                                                UserInstagramAccount.user_id == user_id).first()
        if user_instagram_account:
            insta_username = user_instagram_account.insta_username
            insta_page_id = user_instagram_account.insta_page_id
            user_access_token = user_instagram_account.user_access_token
            fb_page_name = user_instagram_account.fb_page_name
            encrypted_user_access_token=encrypt_string(user_access_token)
            
            db.query(CompanySocialMediaMapping).filter_by(
                created_by=user_id, social_media_id=social_media_id
            ).update(
                {
                    "islinked": 1,
                    "user_access_token": encrypted_user_access_token,
                    "insta_page_id": insta_page_id,
                    "insta_username":insta_username,
                    "fb_page_name": fb_page_name,
                    "modified_by": user_id,
                    "modified_date": func.now() 
                }
            )
            db.commit()
            logger.info("Values updated in company social media mapping")
            return{"message": "Instagram account linked successfully"}
    except Exception as error:
        logger.error(f"Error while linking selected instagram account : {error}")
        raise InstaLinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        


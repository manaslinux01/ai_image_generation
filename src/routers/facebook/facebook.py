from fastapi import APIRouter, Request,Query,Form, Depends, UploadFile, File
from fastapi.responses import RedirectResponse,JSONResponse
from src.database import SessionLocal
from src.cryptography import encrypt_string
from src.schemas import CompanySocialMediaMapping
from src.schemas import UserFacebookPages
from src.routers.facebook.functions import add_user_facebook_pages
from src import logger_setup
from src.read_secrets import config
from .facebookexceptions import AccessTokenEncryptionException, DatabaseUpdateException,\
    FBUnlinkException, FBLinkException, UserFacebookPagesListException
from sqlalchemy import func
from ..auth.auth_bearer import JWTBearer
from datetime import datetime
import requests
import io
import json
import os
import tempfile
from src.cryptography import decrypt_string

router = APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()



fb_redirect_uri=config["fb_redirect_uri"]
	

fb_app_id= config["fb_app_id"]
fb_app_secret = config["fb_app_secret"]
callback_redirect_url=config["callback_redirect_url"]



def update_social_media_mapping(
     company_id, user_id, social_media_id, user_access_token, page_access_token, page_id, page_name
):
    try:
        db =SessionLocal()
        existing_record= (
            db.query(CompanySocialMediaMapping).filter_by(company_id=company_id, created_by=user_id, social_media_id=social_media_id).first()
            )
        if existing_record:
            try:
                encrypted_user_access_token= encrypt_string(user_access_token)
                encrypted_page_access_token=encrypt_string(page_access_token)
                logger.info("Access token is encrypted successfully !")
            except Exception as error:
                logger.error(f"Error while encrypting facebook access tokens : {error}")
                raise AccessTokenEncryptionException()

            
            db.query(CompanySocialMediaMapping).filter_by(
                company_id=company_id, created_by=user_id, social_media_id=social_media_id
            ).update(
                {
                    "islinked": 1,
                    "user_access_token": encrypted_user_access_token,
                    "page_access_token": encrypted_page_access_token,
                    "fb_page_id": page_id,
                    "fb_page_name":page_name,
                    "modified_by": user_id,
                    "modified_date": func.now() 
                }
            )
            db.commit()
            logger.info("Database is updated with the required insta page id, modified by user and date")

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



@router.get("/fb_auth", dependencies= [Depends(JWTBearer())])
async def index(request: Request,user_id:int=Query(...),
                company_id:int=Query(...),
                social_media_id:int=Query(...)):
    try:

        state = str(user_id) + "_" + str(company_id)

        auth_url = f"https://www.facebook.com/v19.0/dialog/oauth?client_id={fb_app_id}&redirect_uri={fb_redirect_uri}&state={state}&scope=public_profile,pages_show_list,pages_manage_posts,pages_read_engagement,business_management"  # Adding required scopes
        
        response =  JSONResponse({"auth_url": auth_url})
        logger.info("Facebook authorized successfully !")

        return response
    except Exception as error:
        logger.error(f"Error while linking to facebook account: {error}")
        raise FBLinkException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

 

@router.post("/unlink_facebook")
async def unlink_facebook(user_id:int=Form(...),company_id:int=Form(...),social_media_id:int=Form(...)):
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
                    "page_access_token": None,
                    "fb_page_id": None,
                    "fb_page_name": None,
                    "modified_by": user_id,
                    "modified_date": func.now()                  
                }
            )
            db.commit()
            logger.info("Facebook unlinked successfully !")
        return {"message":"Facebook unlinked successfully"}
    
    except Exception as error:
        logger.error(f"Error while unlinking to facebook account: {error}")        
        raise FBUnlinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()




@router.get('/get_user_facebook_pages_list', dependencies= [Depends(JWTBearer())] )
async def user_facebook_pages_list(user_id:int = Query(...)):
    try:
        logger.info("Initiating 'get_user_facebook_pages_list' API")
        db = SessionLocal()
        facebook_pages_list = []
        user_facebook_pages = db.query(UserFacebookPages).filter(UserFacebookPages.user_id == user_id).all()
        if user_facebook_pages:
            for page in user_facebook_pages:
                user_facebook_pages_id = page.user_facebook_pages_id
                fb_page_name = page.fb_page_name
                facebook_pages_list.append({
                    "user_facebook_pages_id": user_facebook_pages_id,
                    "facebook_page_name" : fb_page_name
                })
        logger.info("Facebook pages list retrieved successfully")
        return {"facebook_pages_list": facebook_pages_list}
    except Exception as error:
        logger.error(f"Error while retrieving user facebook pages list: {error}")
        raise UserFacebookPagesListException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

@router.post("/link_selected_facebook_page")
async def link_facebook_page(user_facebook_pages_id: int = Form(...), user_id: int = Form(...), social_media_id: int = Form(...)):
    try:
        logger.info("Initiating '/link_selected_facebook_page' API")
        db = SessionLocal()
        user_facebook_page = db.query(UserFacebookPages).filter(UserFacebookPages.user_facebook_pages_id == user_facebook_pages_id,
                                                                UserFacebookPages.user_id == user_id).first()
        if user_facebook_page:
            fb_page_name = user_facebook_page.fb_page_name
            fb_page_id = user_facebook_page.fb_page_id
            fb_page_access_token = user_facebook_page.fb_page_access_token
            user_access_token = user_facebook_page.user_access_token
            encrypted_page_access_token=encrypt_string(fb_page_access_token)
            encrypted_user_access_token = encrypt_string(user_access_token)
            
            
            db.query(CompanySocialMediaMapping).filter_by(
                created_by=user_id, social_media_id=social_media_id
            ).update(
                {
                    "islinked": 1,
                    "page_access_token": encrypted_page_access_token,
                    "fb_page_id": fb_page_id,
                    "fb_page_name":fb_page_name,
                    "user_access_token": encrypted_user_access_token,
                    "modified_by": user_id,
                    "modified_date": func.now() 
                }
            )
            db.commit()
            logger.info("Values updated in company social media mapping")
            return{"message": "Facebook page linked successfully"}
    except Exception as error:
        logger.error(f"Error while linking selected facebook page: {error}")
        raise FBLinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
        


# Helper functions
def exchange_code_for_access_token(code):
    token_url = "https://graph.facebook.com/v19.0/oauth/access_token"
    params = {
        "client_id": fb_app_id,
        "redirect_uri": fb_redirect_uri,
        "client_secret": fb_app_secret,
        "code": code
    }
    response = requests.get(token_url, params=params)
    return response.json()["access_token"] if response.status_code == 200 else None

def extend_short_access_token(short_access_token):
    extend_access_token_url = "https://graph.facebook.com/v19.0/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": fb_app_id,
        "client_secret": fb_app_secret,
        "fb_exchange_token": short_access_token
    }
    response = requests.get(extend_access_token_url, params=params)
    return response.json() if response.status_code == 200 else None

def get_user_pages(access_token):
    pages_url = "https://graph.facebook.com/v19.0/me/accounts"
    params = {"fields": "name,access_token", "access_token": access_token}
    response = requests.get(pages_url, params=params)
    return response.json().get('data', []) if response.status_code == 200 else None

def process_pages(pages_data, user_id, user_access_token):
    for page in pages_data:
        page_name = page.get('name')
        page_access_token = page.get('access_token')
        page_id = page.get('id')
        add_user_facebook_pages(user_id, page_name, page_access_token, page_id, user_access_token)


@router.get('/fb_callback/')
def callback(request: Request):
    try:
        db = SessionLocal()
        social_media_id = 1
        code = request.query_params.get('code')
        state = request.query_params.get('state')
        # Splitting the state variable by underscore
        user_id_str, company_id_str = state.split('_')

        # Extract user ID from the first part of the split
        user_id = int(user_id_str)

        # Extract company ID from the second part of the split
        company_id = int(company_id_str)
        failed_redirect_settings_url = f"{callback_redirect_url}?user_id={user_id}&company_id={company_id}&social_media_id={social_media_id}&error=authorization_failed"
        user_facebook_pages = db.query(UserFacebookPages).filter(UserFacebookPages.user_id == user_id).all()
        if user_facebook_pages:
            for page in user_facebook_pages:
                db.delete(page)
            db.commit()
        logger.info("Deleted user facebook pages")
        if not code:
            logger.info("No authorization code received from Facebook")
            return RedirectResponse(url=failed_redirect_settings_url)
        # Exchange code for short-lived access token
        access_token = exchange_code_for_access_token(code)
        if not access_token:
            logger.info("Error: Unable to retrieve access token.")
            return RedirectResponse(url=failed_redirect_settings_url)
        # Extend short-lived access token
        extend_access_token_response = extend_short_access_token(access_token)
        if not extend_access_token_response:
            logger.info("Error: Unable to retrieve long-lived access token.")
            return RedirectResponse(url=failed_redirect_settings_url)
        extend_access_token = extend_access_token_response.get("access_token")

        # Retrieve user's pages
        pages_data = get_user_pages(extend_access_token)
        if not pages_data:
            logger.info("Error: Unable to retrieve user's pages.")
            return RedirectResponse(url=failed_redirect_settings_url)
        
        # Process user's pages
        process_pages(pages_data, user_id, extend_access_token)

        # Redirect to settings page
        message = "Facebook linked successfully"
        settings_page_url = f"{callback_redirect_url}?user_id={user_id}&company_id={company_id}&social_media_id={social_media_id}&message={message}"
        logger.info("Facebook linked successfully and redirecting to settings page")
        return RedirectResponse(url=settings_page_url)

    except Exception as error:
        logger.error(f"Error while redirecting from Facebook: {error}")
        return RedirectResponse(url=failed_redirect_settings_url)

    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



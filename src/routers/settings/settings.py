from fastapi import APIRouter, HTTPException,Form, Depends, UploadFile
from src.functions import get_user_details_by_id, update_user_profile_picture, check_file_extension, create_thumbnails, load_image_to_s3
from src.routers.settings.settings_exception import UserDetailsException, S3UploadException, UpdateProfilePictureException, CompanyDoesNotExistException, UpdateException
from ..auth.auth_bearer import JWTBearer
from sqlalchemy.sql import func
from src import logger_setup
from src import schemas
from src import database
from src.read_secrets import config
from datetime import datetime
from PIL import Image
import io
import json

router = APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


bucket_name = config['aws_bucket_name']


@router.get("/get_user_details", dependencies= [Depends(JWTBearer())])
def get_user_details(user_id: int, company_id: int):
    try:
        logger.info("Initiating API call for /get_user_details")
        logger.info(f"Fetching the details of user: {user_id}")
        user_details = get_user_details_by_id(user_id, company_id)
        logger.info("User details fetched successfully!")
        return user_details
    except Exception as error:
        logger.error(f"Error while fetching user details: {error}")        
        raise UserDetailsException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

    
@router.post("/update_profile_picture", dependencies= [Depends(JWTBearer())])
async def update_profile_picture(user_id: int, file: UploadFile):
    try:
        logger.info("Initiating API call for /update_profile_picture")
        logger.info(f"Updating profile picture of user: {user_id}")
        
        try:
            # Check file extension of image
            extension = file.filename.split(".")[-1].lower()
            validate_extension = check_file_extension(extension)

            if validate_extension: 
                # Read image file and create thumbnails
                image_bytes = await file.read()
                file.file.seek(0)
                image = Image.open(io.BytesIO(image_bytes))
                thumbnail_size = [(300,300), (48, 48)]
                image_thumbnails = create_thumbnails(image, thumbnail_size)

                # Generate timestamp
                current_time = datetime.now()
                timestamp = str(int(current_time.timestamp()))

                prefix = f"profile-image/user-id={user_id}/"

                # upload original profile image to s3
                filename = f"profile_image_{timestamp}.png"
                key = f"{prefix}{filename}"
                s3.upload_fileobj(file.file, bucket_name, key)
                logger.info("Profile picture uploaded successfully")

                # Upload thumbnail images to S3
                thumbnail_values = ["settings_thumbnail_user_profile_image", "header_thumbnail_user_profile_image"]
                load_image_to_s3(image_thumbnails, timestamp, prefix, thumbnail_values)
                
                logger.info("User profile pictures and thumbnail images are uploaded to s3 successfully !")

        except Exception as error:
            logger.error(f"Error while uploading profile picture: {error}")
            raise S3UploadException()
        
        # Update the image in database
        updated_info = update_user_profile_picture(user_id, filename)
        if updated_info:
           return {"message": "Profile picture updated successfully!"}
        
    except S3UploadException as error:
        raise S3UploadException()

    except Exception as error:
        logger.error(f"Error while updating the profile picture: {error}")
        raise UpdateProfilePictureException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

     
@router.post("/edit_settings", dependencies= [Depends(JWTBearer())])
async def update_settings(
    user_id: int =Form(...),
    company_id:int =Form(...),
    company_name: str =Form(None),
    company_description: str =Form(None),
    website: str = Form(None),
    phone_number: str = Form(None)
):
    try:
        logger.info("Initiating API call for /get_user_details")
        db=database.SessionLocal()
        logger.info(f"Fetching the company details of user: {user_id} with company id: {company_id}")     
        company=(
            db.query(schemas.Company).filter_by(company_id=company_id,created_by=user_id).first()
            )     
             
        if company:
            logger.info("Updating company details in database...")                
            db.query(schemas.Company).filter_by(
                company_id=company_id,created_by=user_id
            ).update(
                {
                    "name": company_name,
                    "website": website,
                    "description":company_description,
                    "modified_date": func.now(),
                    "modified_by": user_id,
                    "phone_number": phone_number
                }
            )
            db.commit()
            logger.info("Company details updated successfully!")
 
            return {"message": "Company details updated successfully"}
        
        else:
            logger.error(f"Error while getting company details: The request company with company id {company_id} for the user {user_id} is not found")
            CompanyDoesNotExistException()

    except CompanyDoesNotExistException:
        raise CompanyDoesNotExistException() 
    
    except Exception as error:
        print(error)
        logger.error(f"Error while trying to update settings: {error}")
        raise UpdateException()  
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        if 'db' in locals():
            db.close()
        
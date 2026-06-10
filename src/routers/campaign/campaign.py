from fastapi import APIRouter, Form, Depends, UploadFile, Query, File
from fastapi_pagination import Page, add_pagination
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from src.database import SessionLocal, job_defaults, job_store, executors
from src.schemas import Campaign, CampaignOut, Colors, Post, CampaignPostResponse, UserCredit, CreditUsed, CompanySocialMediaMapping,\
    ImageCount, User
from src.functions import update_campaign_data, convert_image_format, upload_edited_image_s3, get_user_campaign_list, \
    list_object_urls, create_zip_file, extract_data_and_write_to_txt, get_user_campaign_post_list, get_product_information, \
    check_file_extension, create_thumbnails, load_image_to_s3, get_campaign_images_from_s3, create_image_path, create_and_upload_thumbnail,\
    clone_s3_images, update_campaign_and_post_status
from src import logger_setup
from datetime import datetime, timezone
from ..auth.auth_bearer import JWTBearer
from .campaign_exceptions import  CampaignExistsException, EditImageSavingException, ImageConversionException, CampaignListException, \
    CampaignNotFoundException, CampaignDeletionException, AddColorException, RetrieveColorException, PostingException, StopSchedulingException,\
    ImageListShowException, AddPostException, DownloadCampaignException, DeletePostException, ShowCampaignInfoException, EditPostException, StartCampaignException,\
    EditCampaignInfoException, CampaignPostListException, ShowPostInfoException, UploadImageException, CloneCampaignException,  \
    InvalidStatusException, InvalidCampaignStatusException, InvalidPostStatusException, NoSubscriptionException, LowCreditAvailabilityException,\
    OriginalImageException, NoPostDownloadException, FBNotLinkedException, InstaNotLinkedException, TwitterNotLinkedException
from .campaign_functions import scheduler, check_available_credits, capture_credit_transaction, generate_unique_name, update_campaign_status, process_posts
from .campaign_functions import check_available_credits, capture_credit_transaction, generate_unique_name
import io
import os
import ast
import math
import boto3
from src.read_secrets import config
from PIL import Image
from fastapi.encoders import jsonable_encoder
import pytz


router = APIRouter()
add_pagination(router)


bucket_name = config['aws_bucket_name']
AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()



async def start_scheduler():
    scheduler.configure(jobstores=job_store, executors=executors, job_defaults=job_defaults, timezone=pytz.utc)
    scheduler.start()

async def stop_scheduler():
    scheduler.shutdown()


@router.delete("/delete_campaigns/{campaign_id}", dependencies= [Depends(JWTBearer())])
def delete_campaign(campaign_id: int ):
    logger.info("Initiating API call for /delete_campaign")
    # Create a database session
    db = SessionLocal()

    try:
        # Delete the campaigns that are in draft or done status
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        if campaign:
            campaign_status = int(campaign.status)
            if campaign_status != 4:
                logger.info(f"Deleting the campaign ID: {campaign_id}")
                db.query(Campaign).filter(Campaign.campaign_id == campaign_id).update({"is_deleted": True})
                db.commit()
                logger.info("Campaign deleted successfully!")
                return {"message": "Campaign deleted successfully!"}
            
            else: # ongoing campaigns cannot be deleted
                logger.error(f"Campaign of status {campaign.status} cannot be deleted!")
                raise InvalidStatusException()
        
        else:
            logger.error(f"Campaign with campaign ID {campaign_id} not found")
            raise CampaignNotFoundException()

    except InvalidStatusException:
        raise InvalidStatusException()        

    except Exception as error:
        db.rollback()  # Rollback changes in case of an exception
        logger.error(f"Error while deleting the campaign: {error}")
        raise CampaignDeletionException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        # Close the database session
        db.close()



@router.post("/new_campaign", dependencies= [Depends(JWTBearer())])
async def save_draft(
    user_id: int = Form(...), 
    company_id: int = Form(...), 
    campaign_id: int = Form(None),
    campaign_name: str = Form(...),
    product_info: str = Form(None),
    optional_info: str = Form(None),
    ):
           
    try:
        # Get company name and description from the database
        db = SessionLocal()
  
        if campaign_id:
            update_data = {
                "company_id": company_id,
                "name": campaign_name,
                "product_info": product_info,
                "optional_info": optional_info,
                "modified_by": user_id,
                "modified_date": func.now()
            }
            update_campaign_data(campaign_id, update_data)
            logger.info(f"Campaign draft details updated for {campaign_id} successfully !")
            return {"message": "Your draft campaign has been updated.", "campaign_id": campaign_id}
    
        else:
            new_campaign = Campaign(
                company_id=company_id,
                name=campaign_name,
                product_info=product_info,
                optional_info=optional_info,
                status=1,
                created_by=user_id,
                created_date=func.now()
            )

            # Add the new campaign record to the session
            db.add(new_campaign)

            # Commit the changes to the database to obtain the campaign_id
            db.commit()
            db.refresh(new_campaign)
            campaign_id = new_campaign.campaign_id
            logger.info(f"New campaign details added to database with campaign id : {campaign_id}")
            return {"message": "Your campaign has been saved as a draft.", "campaign_id": campaign_id}
    
    except CampaignExistsException as error:
        logger.error("Error: Campaign with same name already exists.")
        raise CampaignExistsException()
    except Exception as error:
        logger.error(f"Error while creating new campaign: {error}")        
        raise error
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()  
        
        
        
@router.post("/start_campaign", dependencies= [Depends(JWTBearer())])
async def start_campaign(campaign_id: int = Form(...)):
    try:
        logger.info("Initiating '/start_campaign' API")
        db = SessionLocal()
        db.query(Campaign).filter(Campaign.campaign_id == campaign_id).update(
            {
                "status" : 2
            }
        )
        db.commit()
        return{"message": "Campaign Created successfully"}
    except Exception as error:
        logger.error(f"Error while creating the campaign for campaign_id-{campaign_id}: {error}")
        raise StartCampaignException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        


@router.post("/image_conversion", dependencies= [Depends(JWTBearer())])
async def base64_conversion(
    campaign_id: int = Form(...),
    image_url : str = Form(...)
    ):
    
    try:
        image_base64=convert_image_format(image_url)
        logger.info(f"Converted image url to base 64 for campaign id: {campaign_id}")
        return image_base64
    
    except Exception as error:
        logger.error(f"Error while image conversion for campaign id: {campaign_id}")
        logger.error(f"Error: {error}")
        raise ImageConversionException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/save_edited_image", dependencies= [Depends(JWTBearer())])
async def save_edited_image(
        image: UploadFile,
        image_filename:str = Form(...),
        company_id:int = Form(...),
        campaign_id: int = Form(...)        
    ):  
    try:
        logger.info("Initiating 'save_edited_image' API")
        object_details= []
        image_content = await image.read()
        # image.file.seek(0) 
        edited_filename=f"edited_{image_filename}"
        key = f"{company_id}/{campaign_id}/{edited_filename}"
        edited_img_base64 = upload_edited_image_s3(image_content, key)
        logger.info(f"Edited image uploaded in s3 for campaign id {campaign_id}")
        obj = {"name": edited_filename, "path": edited_img_base64}
        object_details.append(obj)

        # Define thumbnail sizes and prefixes
        thumbnail_sizes = [(56, 56), (64, 64), (191, 191), (1080, 1080)]
        thumbnail_prefixes = ["campaign_list_thumbnail_", "post_list_thumbnail_", "show_images_thumbnail_", "edit_thumbnail_"]
        # Create and upload thumbnails using a loop
        for size, prefix in zip(thumbnail_sizes, thumbnail_prefixes):
            thumbnail_key = f"{company_id}/{campaign_id}/{prefix}{edited_filename}"
            create_and_upload_thumbnail(image_content,thumbnail_key, size)
            
        logger.info("Thumbnails created and uploaded successfully")
        logger.info("Edited images saved successfully")
        return {"message": "Your changes are saved successfully!","edited_image_details": object_details}

    except Exception as error:
        logger.error(f"Error while saving edited image in s3: {error}")
        raise EditImageSavingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

        


@router.get("/get_campaign_list", response_model=Page[CampaignOut], dependencies= [Depends(JWTBearer())])
def get_campaign_list(
    user_id: int,
    page: int = Query(1, gt=0),
    page_size: int = Query(10, gt=0, le=100)
):
    try:
        logger.info("Initiating API call for /get_campaign_list")
        campaign_details, total = get_user_campaign_list(user_id, page, page_size)
        if total > 0:
            pages = math.ceil(total / page_size)
            logger.info("Campaign details retrieved successfully!")
        else:
            logger.info(f"No campaigns created for the user: {user_id}")
            pages = 0

        return Page(items=campaign_details, total=total, page=page, size=page_size, pages=pages)
        
    except Exception as error:
        print(error)
        logger.error(f"Error while fetching campaign list of a user: {error}")        
        raise CampaignListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/save_user_color", dependencies= [Depends(JWTBearer())])
async def save_user_color(user_id: int = Form(...), color_data: str = Form(...)):
    try:
        logger.info("Initiating API call for /set_color")
        db = SessionLocal()
        add_new_color = Colors(
            user_id = user_id,
            color_data = color_data,
            created_date = func.now()
        )
        db.add(add_new_color)
        db.commit()
        logger.info(f"Color added successfully to user : {user_id}")
        return{"message": "Color added successfully"}
    except Exception as error:
        logger.error(f"Error occurred while processing : {error}")
        raise AddColorException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
@router.get("/get_user_color", dependencies= [Depends(JWTBearer())])
async def get_user_color(user_id: int):
    try:
        logger.info("Initiating API call for /retrieve_color")
        db = SessionLocal()
        get_color =  db.query(Colors).filter(Colors.user_id == user_id).all()
        if get_color:
            logger.info(f"Color retrieved successfully for user : {user_id}")
            color_data = [color.color_data for color in get_color]
            return {"color_data": color_data}
        else:
            logger.info(f"User {user_id} has not chosen any color")
            return {"color_data": []}
    except Exception as error:
        logger.error(f"Color not retrieved for user {user_id} : {error}")
        raise RetrieveColorException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/show_images", dependencies= [Depends(JWTBearer())])
async def image_list(campaign_id : int = Form(...)):
    try:
        logger.info("Initiating API for '/show_images'")
        db = SessionLocal()
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        
        if campaign:            
            s3_image_list = get_campaign_images_from_s3(campaign.campaign_id, campaign.company_id)            

            post_images = {
                "s3_image_list": s3_image_list
            }
        logger.info("Image list retrieved successfully")
        return post_images
    except Exception as error:
        logger.info(f"Error while showing image list: {error}")
        raise ImageListShowException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        


@router.post("/add_post", dependencies= [Depends(JWTBearer())])
async def post_creation(user_id:int = Form(...),
                        campaign_id: int = Form(...),
                        social_media_id: int = Form(...),
                        caption: str = Form(...),
                        image_filename: str = Form(...),
                        scheduled_time: str = Form(None)
                        ):
    try:
        logger.info("Initiating '/add_post' API")
        db = SessionLocal()
         
        new_post = Post(
            campaign_id = campaign_id,
            social_media_id = social_media_id,
            caption = caption,
            image_filename = image_filename,
            created_by = user_id,
            created_date = func.now(),
            status =1,
            scheduled_time = scheduled_time
        )     
        db.add(new_post)
        db.commit()
        db.refresh(new_post)
        post_id = new_post.post_id
    
        logger.info(f"Post added successfully with ID : {post_id}")
        
        if scheduled_time:
            scheduled_time_utc = datetime.strptime(scheduled_time, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            current_utc_time = datetime.now().replace(tzinfo=timezone.utc)

            if scheduled_time_utc <= current_utc_time:
                logger.info(f"Post ID - {post_id} scheduled time set to past date")
                
        return {"message" : "Post saved successfully!", "post_id" : post_id }
    
    except Exception as error:
        logger.error(f"Error while adding the post: {error}")
        raise AddPostException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    

@router.post("/edit_post", dependencies= [Depends(JWTBearer())])
async def edit_post(
                    user_id: int = Form(...),
                    post_id: int = Form(...),
                    social_media_id: int = Form(...),
                    caption: str = Form(...),
                    image_filename: str = Form(...),
                    scheduled_time: str = Form(None)
                    ):
    try:
        logger.info("Initiating '/edit_post' API")
        db = SessionLocal()
        if scheduled_time:
            scheduled_time_utc = datetime.strptime(scheduled_time, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            current_utc_time = datetime.now().replace(tzinfo=timezone.utc)

            if scheduled_time_utc <= current_utc_time:
                logger.info(f"Post ID - {post_id} scheduled time set to past date")
            
        db.query(Post).filter(Post.post_id == post_id).update(
            {
                "social_media_id": social_media_id,
                "caption": caption,
                "image_filename": image_filename,
                "modified_date": func.now(),
                "modified_by": user_id,
                "scheduled_time": scheduled_time,
                "status": 1
        }
        ) 
        db.commit()
            
        logger.info("Post details updated successfully in database")
        return {"message": "Post saved successfully!"}
    
    except Exception as error:
        logger.error(f"Error while Editing the post with post_id:{post_id}: {error}")
        raise EditPostException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.delete("/delete_post", dependencies= [Depends(JWTBearer())])
async def post_deletion(campaign_id: int, post_id: int):
    try:
        logger.info(f"Initiating 'delete_post' API for post id: {post_id}")
        db = SessionLocal()
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        if campaign:
            campaign_status = int(campaign.status)
            if campaign_status == 2 or campaign_status == 3:
                db.query(Post).filter(Post.post_id == post_id, Post.campaign_id == campaign_id).update({Post.is_deleted : 1})
                db.commit()
                logger.info(f"Post with post_id : {post_id} deleted")
                return{"message": "Post deleted successfully"}
            else:
                logger.error(f"Posts under the campaign status {campaign_status} cannot be deleted!")
                raise InvalidPostStatusException()
        else:
            logger.error(f"Campaign with ID: {campaign_id} not found!")
            raise DeletePostException()
        
    except InvalidPostStatusException:
        raise InvalidPostStatusException()

    except Exception as error:
        logger.error(f"Error while deleting the post_id-{post_id}: {error}")
        raise DeletePostException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

   
        
@router.get("/download_campaign_contents", dependencies= [Depends(JWTBearer())])
async def download_campaign_contents(user_id: int, company_id: int, campaign_id: int):
    try:
        logger.info("Initiating API call for /download_campaign_contents")
        db = SessionLocal()
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id, Campaign.is_deleted == 0).first()

        if campaign:
            post_count = db.query(Post).filter(
                                Post.campaign_id == campaign_id, 
                                Post.is_deleted == 0,
                            ).count()
            if post_count == 0:
                logger.error(f"No post found for campaign id : {campaign_id}")
                raise NoPostDownloadException()
            check_available_credits(user_id, post_count)

            local_paths = list_object_urls(company_id, campaign_id)
            file_path = extract_data_and_write_to_txt(campaign_id)
            local_paths.append(file_path)

            zip_buffer = io.BytesIO()
            create_zip_file(local_paths, zip_buffer)

            for local_path in local_paths:
                os.remove(local_path)

            response = StreamingResponse(iter([zip_buffer.getvalue()]), media_type="application/zip")
            response.headers["Content-Disposition"] = 'attachment; filename="campaign_details.zip"'
            response.headers["message"] = f"Campaign contents downloaded successfully. {post_count} credit has been deducted from your balance!"

            update_campaign_and_post_status(campaign_id, user_id)
            capture_credit_transaction(user_id, campaign_id, post_count)

            logger.info("Campaign contents downloaded successfully!")
            return response
        
        else:
            logger.error(f"Campaign with campaign ID: {campaign_id} cannot be found!")
            raise CampaignNotFoundException()

    except NoPostDownloadException:
        raise NoPostDownloadException()
    
    except NoSubscriptionException:        
        raise NoSubscriptionException()
    
    except LowCreditAvailabilityException:        
        raise LowCreditAvailabilityException()
    
    except InvalidCampaignStatusException:
        raise InvalidCampaignStatusException()

    except Exception as error:
        logger.error(f"Error while creating zip file for the campaign contents: {error}")
        raise DownloadCampaignException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/show_campaign_info/{campaign_id}", dependencies= [Depends(JWTBearer())])
async def campaign_info(campaign_id: int):
    try:
        logger.info("Initiating '/show_campaign_info' API")
        db = SessionLocal()
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        logger.info(f"Campaign info for campaign_id:{campaign_id} retrieved successfully")
        return{
            "campaign_name": campaign.name,
            "product_info": campaign.product_info,
            "optional_info": campaign.optional_info,
            "status": campaign.status
        }
    except Exception as error:
        logger.error(f"Error while retrieving campaign info: {error}")
        raise ShowCampaignInfoException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        

@router.post("/edit_campaign_info", dependencies= [Depends(JWTBearer())])
async def edit_campaign(campaign_id: int = Form(...),
                        campaign_name: str = Form(...),
                        product_info: str = Form(...),
                        optional_info: str = Form(None)):
    try:
        logger.info("Initiating '/edit_campaign_info' API")
        db = SessionLocal()
        db.query(Campaign).filter(Campaign.campaign_id == campaign_id).update(
            {
                "name":campaign_name,
                "product_info": product_info,
                "optional_info": optional_info,
                "status": 3
            }
        )
        db.commit()
        logger.info(f"Campaign info edited successfully for campaign id: {campaign_id}")
        return {"message": "Campaign info edited successfully"}
    except Exception as error:
        logger.error(f"Error while editing the campaign info: {error}")
        raise EditCampaignInfoException()     
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
@router.get('/show_post_list', response_model=CampaignPostResponse, dependencies = [Depends(JWTBearer())])
async def show_post_list(
    user_id: int, 
    campaign_id: int, 
    company_id : int, 
    page_no: int = Query(1, gt=0), 
    page_size: int = Query(10, gt=0, le=100)
):
    try:
        logger.info("Initiating API call for /show_post_list")
        campaign_post_details, counts = get_user_campaign_post_list(user_id, campaign_id, company_id, page_no, page_size) # page size refers to items_per_page
        if counts > 0 :
            required_pages = math.ceil(counts/page_size)
            logger.info("Campaign post details retrieved successfully !")
        else:
            logger.info(f"No post exists for campaign : {campaign_id}")
            required_pages = 0    

        db = SessionLocal()
        campaign_details = db.query(Campaign.name, Campaign.status).filter(Campaign.campaign_id == campaign_id, Campaign.is_deleted == False).first()
        campaign_name = campaign_details.name
        campaign_status = campaign_details.status

        response_data = {
            "items": campaign_post_details,
            "campaign_id": campaign_id,
            "campaign_name": campaign_name,
            "campaign_status": campaign_status,
            "total": counts,
            "page": page_no,
            "size": page_size,
            "pages": required_pages
        }
        
        return CampaignPostResponse(**response_data)
    
    except Exception as error:
        logger.error(f"Error while obtaining campaign post details list for user {user_id} with campaign {campaign_id} : {error}")
        raise CampaignPostListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close() 
        
@router.get("/show_post_details", dependencies = [Depends(JWTBearer())])
async def show_post_details(post_id : int, company_id : int):
    try:
        logger.info("Initiating API call for /show_post_details")
        db = SessionLocal()
        post_details = []
        prefix = 'edit_thumbnail'
        get_post = db.query(Post).filter(Post.post_id == post_id).first()
        if get_post:
            post_details.append({
                "post_image" : create_image_path(get_post.image_filename, company_id, get_post.campaign_id, prefix),
                "social_media" : get_post.social_media_id,
                "scheduled_time" : get_post.scheduled_time,
                "post_content" : get_post.caption,
                "product_information" : get_product_information(get_post.campaign_id)
            })
            logger.info("Post details retrieved successfully !")
            return post_details 
        else:
            raise ShowPostInfoException()
    except Exception as error:
        logger.error(f"Post details not found for post id {post_id} : {error}")
        raise ShowPostInfoException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)  
        
@router.post("/upload_image", dependencies = [Depends(JWTBearer())])
async def upload_image(company_id: int, campaign_id: int, image_filename: UploadFile):
    try:
        db = SessionLocal()
        logger.info("Initiating API call for /upload_image")
        # Check file extension of image
        extension = image_filename.filename.split(".")[-1].lower()
        validate_extension = check_file_extension(extension)

        if validate_extension:
            # Read image file and create thumbnails
            image_bytes = await image_filename.read()
            image = Image.open(io.BytesIO(image_bytes))
            thumbnail_size = [(56,56), (64, 64), (191,191), (1080, 1080)]
            image_thumbnails = create_thumbnails(image, thumbnail_size)

            # Generate timestamp
            current_time = datetime.now()
            timestamp = str(int(current_time.timestamp()))

            # Define folder structure
            prefix = f"{company_id}/{campaign_id}/"
            
            # Upload original image to S3
            original_image_filename = f'user_uploaded_image_{timestamp}.png'
            original_key = f'{prefix}{original_image_filename}'
            # Open the image from the content
            img = Image.open(io.BytesIO(image_bytes))

            # Create thumbnail
            thumbnail = img.resize((1080, 1080))
            
            # Upload thumbnail to S3
            with io.BytesIO() as output:
                thumbnail.save(output, format="PNG")
                output.seek(0)
                s3.upload_fileobj(output, bucket_name, original_key)
                
            # Upload thumbnail images to S3
            thumbnail_values = ["campaign_list_thumbnail_user_uploaded_image", "post_list_thumbnail_user_uploaded_image", "show_images_thumbnail_user_uploaded_image", "edit_thumbnail_user_uploaded_image"]
            load_image_to_s3(image_thumbnails, timestamp, prefix, thumbnail_values)
            user = db.query(User).filter(User.company_id == company_id).first()
            user_id = user.user_id
            new_image_count = ImageCount(
                    user_id = user_id,
                    upload_image_count = 1,
                    created_by = user_id,
                    created_on = func.now(),
                )
            db.add(new_image_count)
            db.commit()
            logger.info("User upload Image count added to database")
            logger.info("User uploaded image and thumbnail images  uploaded to s3 successfully !")
            return {"message": "Images uploaded successfully!"}
            
    except Exception as error:
        logger.error(f"Error while uploading image for post {campaign_id} : {error}")
        raise UploadImageException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name) 
        
        
     
@router.post("/clone_campaign")
async def clone_campaign(
                        company_id:int = Form(...), 
                        original_campaign_id: int = Form(...)
                        ):
    try:
        logger.info("Initiating '/clone_campaign' API")
        db = SessionLocal()
        # Clone campaign
        original_campaign = db.query(Campaign).filter(Campaign.campaign_id == original_campaign_id, Campaign.is_deleted == False).first()
        if original_campaign is None:
            raise CampaignNotFoundException()

        new_campaign_data = jsonable_encoder(original_campaign)
        new_campaign_name = generate_unique_name(new_campaign_data["name"], company_id)
        del new_campaign_data["campaign_id"], new_campaign_data["modified_by"], new_campaign_data["modified_date"], new_campaign_data["created_date"], new_campaign_data["name"]# Remove campaign_id to create a new entry
        new_campaign_data["name"] = new_campaign_name
        new_campaign_data["status"] = 2
        new_campaign_data["is_deleted"] = False
        new_campaign_data["is_downloaded"] = False
        new_campaign_data["created_date"]  = func.now()
        new_campaign = Campaign(**new_campaign_data)
        db.add(new_campaign)
        db.flush()  # Flush to get the auto-generated campaign_id

        # Clone posts associated with the original campaign
        original_posts = db.query(Post).filter(Post.campaign_id == original_campaign_id, Post.is_deleted == False).all()
        for original_post in original_posts:
            new_post_data = jsonable_encoder(original_post)
            del new_post_data["post_id"], new_post_data["modified_by"], new_post_data["modified_date"], new_post_data["errors"], new_post_data["scheduled_time"], new_post_data["job_id"], new_post_data["created_date"]
            new_post_data["campaign_id"] = new_campaign.campaign_id  # Set the new campaign_id
            new_post_data["status"] = 1
            new_post_data["is_deleted"] = False
            new_post_data["is_downloaded"] = False
            new_post_data["created_date"] = func.now()
            new_post = Post(**new_post_data)
            db.add(new_post)

        db.commit()
        logger.info("Campaign and post records clone in database")
        
        #clone campaign images to s3
        clone_s3_images(original_campaign_id, new_campaign.campaign_id, company_id)
        logger.info("Campaign images cloned successfully in S3")
        
        logger.info(f"Campaign with campaign id-{original_campaign_id} cloned successfully as campaign id-{new_campaign.campaign_id }")
        return {"message": "Campaign cloned successfully", "new_campaign_id": new_campaign.campaign_id}

    except CampaignNotFoundException as error:
        logger.error(f"campaign with campaign id-{original_campaign_id} not found: {error} ")
        raise CampaignNotFoundException()
    except Exception as error:
        logger.error(f"Error while cloning the campaign with campaign id-{original_campaign_id}: {error}")
        raise CloneCampaignException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        



@router.post("/start_posting", dependencies= [Depends(JWTBearer())])
async def start_posting(
                        user_id: int = Form(...),
                        company_id: int = Form(...),
                        campaign_id: int = Form(...)
                        ):
    try:
        
        logger.info("Initiating '/start_posting' API")
        db = SessionLocal()
        distinct_social_media_list = db.query(Post.social_media_id).filter(Post.campaign_id == campaign_id, Post.is_deleted == False).distinct().all()
        for distinct_social_media_tuple in distinct_social_media_list:
            distinct_social_media = distinct_social_media_tuple[0] 
            company_social_media_mapping = db.query(CompanySocialMediaMapping.social_media_id).filter(CompanySocialMediaMapping.company_id == company_id, 
                                                                                       CompanySocialMediaMapping.social_media_id == distinct_social_media, 
                                                                                       CompanySocialMediaMapping.islinked == 0).first()
            if company_social_media_mapping:
                if distinct_social_media == 1:
                    raise FBNotLinkedException()
                elif distinct_social_media == 2:
                    raise TwitterNotLinkedException()
                elif distinct_social_media == 3:
                    raise InstaNotLinkedException()
                    
        post_list = db.query(Post).filter(Post.campaign_id == campaign_id, Post.is_deleted == False).all()
        successfully_posted_count = 0
        failed_post_count = 0
        fb_and_insta_count = 0
        total_posts = len(post_list)
        check_available_credits(user_id, total_posts)
        logger.info("User credit check completed")
        successfully_posted_count, failed_post_count, fb_and_insta_count = process_posts(user_id, company_id, campaign_id, post_list, successfully_posted_count, failed_post_count, fb_and_insta_count)
        update_campaign_status(user_id, campaign_id)
        logger.info(f"Campaign posted successfully for campaign_id: {campaign_id}")
        credits_to_be_deducted = total_posts - (failed_post_count + fb_and_insta_count)
        capture_credit_transaction(user_id, campaign_id, credits_to_be_deducted)
        return {"message": f"{successfully_posted_count}/{total_posts} posts posted successfully. {credits_to_be_deducted} credit has been deducted from your balance!"}
    except FBNotLinkedException:
        raise FBNotLinkedException()
    except InstaNotLinkedException:
        raise InstaNotLinkedException()
    except TwitterNotLinkedException:
        raise TwitterNotLinkedException()
    except NoSubscriptionException:        
        raise NoSubscriptionException()
    except LowCreditAvailabilityException:        
        raise LowCreditAvailabilityException()
    except Exception as error:
        print(error)
        logger.error(f"Error while posting in twitter: {error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
    
@router.post("/get_original_image", dependencies = [Depends(JWTBearer())])
async def get_original_image(company_id:int = Form(...),
                             campaign_id:int = Form(...),
                             image_filename:str = Form(...)):
    try:
        logger.info("Initiating 'get_original_image' API")
        s3_client = boto3.client('s3',
                                 aws_access_key_id=AWS_ACCESS_KEY_ID,
                                 aws_secret_access_key=AWS_SECRET_ACCESS_KEY)
        
        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix=f"{company_id}/{campaign_id}/{image_filename}",
            MaxKeys=1  # Limit to 1 result
        )
        
        if 'Contents' in response:
            file = response['Contents'][0]  # Get the first object
            _, filename = os.path.split(file['Key'])
            if filename:
                obj_url = f"https://{bucket_name}.s3.amazonaws.com/{file['Key']}"
                obj = convert_image_format(obj_url)
                logger.info("Original image retrieved successfully")
                return {"name": image_filename, "path": obj}
        
        return None  # Return None if no image found
    except Exception as error:
        logger.error(f"Error while retrieving original image: {error}")
        raise OriginalImageException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

        
        

 
@router.post("/stop_scheduled_posting", dependencies= [Depends(JWTBearer())])
async def stop_scheduled_posting(campaign_id: int = Form(...)):
    try:
        logger.info("Initiating '/stop_scheduled_posting' API")
        db = SessionLocal()
        scheduled_posts = db.query(Post).filter(Post.campaign_id == campaign_id, Post.status == 2, Post.is_deleted == False).all()
        scheduled_posts_count = len(scheduled_posts)
        
        for scheduled_post in scheduled_posts:
            job_id = scheduled_post.job_id
            scheduler.remove_job(job_id)
            scheduled_post.status = 5
            db.commit()
        logger.info("Removed scheduled jobs in scheduler, Changed status in database")
        
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()
        campaign.status = 5
        db.commit()
        logger.info("campaign status updated to done in database")
        
        credit = db.query(UserCredit).filter(UserCredit.user_id == campaign.created_by).first()
        if credit:
            if credit.current_credit is None:
                # Add to free credit
                credit.free_credit += scheduled_posts_count
            else:
                # Add to current credit
                credit.current_credit += scheduled_posts_count
        db.commit()
        logger.info("Credit added to user for stopping scheduled posts")
        credit_used = db.query(CreditUsed).filter(CreditUsed.user_id == campaign.created_by).first()
        if credit_used:
            credit_used.credit_used -= 1
        db.commit() 
        logger.info("Refunded credits deducted from credit used table")
        logger.info("Successfully stopped scheduled posting")
        return {"message": f"The scheduled post has been stopped. {scheduled_posts_count} credit has been added to your balance!"}
            
    except Exception as error:
        logger.error(f"Error while stopping scheduled post: {error}")
        raise StopSchedulingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        

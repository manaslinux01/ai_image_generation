from fastapi import APIRouter, Form, UploadFile, File, Depends, Query, BackgroundTasks
from fastapi_pagination import Page, add_pagination
from src.routers.auth.auth_bearer import JWTBearer
from src.database import SessionLocal
from sqlalchemy import desc
from src.schemas import Campaign, Post, EmailTemplate, func, PromoCode, UserPromoCodeDetails, OrderDetails,\
User, UserSubscriptionOrder, EmailTemplateType, UserCredit, SubscriptionDetails, PlanType, ReferralCodes,\
ReferralCodeUsersMapping, Orders
from src.routers.super_admin.functions import send_user_promo_code_email, get_promo_code_list_by_id, update_testimonial_details, \
    upload_edited_image_s3, upload_media_to_s3, update_product_details, get_all_order_details, transfer_campaign_task
from src.routers.super_admin.exceptions import TemplateSaveException, PromoSaveException, \
    PromoCodeEmailException, UserPromoCodeApplyException, PromoCodeExistException, UserPromoCodeException, \
    PromoCodeListException, PromoCodeUsedException, InvalidPromoCodeException, SubscribedUsersException, \
    InvalidVideoFormatException, MediaUploadException, SaveProductException, SaveTestimonialException, \
    VideoResolutionException, VideoQualityException, InvalidThumbnailFormatException, OrdersDetailException,\
    GetUsersListException, AddFreeCreditException, GetCampaignListException, TransferCampaignException,\
    CampaignNotFoundException, ReferralCodeExistsException, ReferralCodeCreateException,\
    UserDoesNotFoundException, ExpirationDateException,ReferralCodeNotFoundException, GetReferralCodeUsersException, ReferralCodePatternException,\
    ReferralCodeTrackRevenueException, GetReferralCodeListException, CancelReferralCodeListException
from datetime import datetime, timedelta, timezone
from fastapi.encoders import jsonable_encoder
from src import logger_setup
import io
import ast
import numpy as np
from src.read_secrets import config
import math
import imageio
from pydantic import EmailStr
import re
from copy import deepcopy

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

router = APIRouter()
add_pagination(router)


url_scheme =  config["url_scheme"]
application_hostname = config["application_hostname"]


referral_not_found = "Referral code not found"

@router.post("/save_welcome_email_template", dependencies= [Depends(JWTBearer())])
async def welcome_email_template(user_id : int = Form(...), html_template: UploadFile = File(...)):
    try:
        logger.info("Initiating '/save_welcome_email_template' API")
        db=SessionLocal()
        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))
        template_type = db.query(EmailTemplateType).filter(EmailTemplateType.email_template_type_name == 'Welcome').first()
        template_type_id = template_type.email_template_type_id
        template_filename=f"welcome_mail_{timestamp}.html"
        key = f"email_template/template_type_id = {template_type_id}/{template_filename}"
        upload_edited_image_s3(html_template, key)
        
        logger.info("Welcome email template of uploaded successfully in s3")
        
        db.query(EmailTemplate).filter(
            EmailTemplate.email_template_type_id == template_type_id
            ).update(
                {
                    "is_active" : 0
                }
            )
        db.commit()
        
        new_email_template = EmailTemplate(
            email_template_type_id = template_type_id,
            template_url = template_filename,
            is_active = 1,
            last_modified = func.now(),
            modified_by = user_id
        )
        db.add(new_email_template)
        db.commit()
        template_id =new_email_template.email_template_id
        
        logger.info("new email_template record created in database")
        logger.info(f"Welcome email template of template id: {template_id} has been saved")

        return {"message": "Welcome email template saved successfully!"}
    
    except Exception as error:
        logger.error(f"Error while saving the welcome email template: {error}")
        raise TemplateSaveException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/save_promotional_email_template", dependencies= [Depends(JWTBearer())])
async def promotional_email_template(user_id : int = Form(...), html_template: UploadFile = File(...)):
    try:
        logger.info("Initiating '/save_promotional_email_template API")
        db=SessionLocal()
        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))
        template_type = db.query(EmailTemplateType).filter(EmailTemplateType.email_template_type_name  == 'Promotional').first()
        template_type_id = template_type.email_template_type_id
        template_filename=f"promotional_mail_{timestamp}.html"
        key = f"email_template/template_type_id = {template_type_id}/{template_filename}"
        upload_edited_image_s3(html_template, key)
        logger.info("Promotional email template of uploaded successfully in s3")
        
        db.query(EmailTemplate).filter(
            EmailTemplate.email_template_type_id == template_type_id
            ).update(
                {
                    "is_active" : 0
                }
            )
        db.commit()
        
        new_email_template = EmailTemplate(
            email_template_type_id = template_type_id,
            template_url = template_filename,
            is_active = 1,
            last_modified = func.now(),
            modified_by = user_id
        )
        
        db.add(new_email_template)
        db.commit()
        template_id =new_email_template.email_template_id
        
        logger.info("new email_template record created in database")
        logger.info(f"Promotional email template of template id: {template_id} has been saved")
        
        return {"message": "Promotional email template saved successfully!"}
        
    except Exception as error:
        logger.error(f"Error while saving the Promotional email template: {error}")
        raise TemplateSaveException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        


@router.get("/promo_code_list", dependencies= [Depends(JWTBearer())])
async def  read_promo_list(user_id: int):
    try:
        promo_code_list = get_promo_code_list_by_id(user_id)
        logger.info("Promo code list retrieved successfully !")
        return promo_code_list
    except Exception as error:
        logger.error(f"Error while fetching promo code list: {error}")        
        raise PromoCodeListException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/promo_code", dependencies= [Depends(JWTBearer())])
async def save_promo_code(
    user_id : int = Form(...),
    promo_name : str = Form(...),
    promo_code : str = Form(...),
    days : int = Form(...),
    users_id_list : str = Form(...)
):
    try:
        # Convert users into list
        users_list = ast.literal_eval(users_id_list)
        logger.info("Initiating '/promo_code' API")
        db=SessionLocal()
        # Check if the promo code already exists
        existing_promo_code = db.query(PromoCode).filter(PromoCode.promo_code == promo_code).first()
        if existing_promo_code:
            raise PromoCodeExistException()
        
        new_promo_code =PromoCode(
            promo_name = promo_name,
            promo_code = promo_code,
            days = days,
            created_by = user_id,
            created_date =  func.now()
        )
        db.add(new_promo_code)
        db.commit()

        promo_id = new_promo_code.promo_id 
        logger.info(f"Promo code record with id {promo_id} created successfully in database")
        
        for user in users_list:
            new_user_promo_code_details = UserPromoCodeDetails(
                promo_id = promo_id,
                user_id = user,
                status = 1,      
            )
            db.add(new_user_promo_code_details)
            db.commit()
        logger.info("User Promo code details records created successfully in database")
        
        return {"promo_id": promo_id, "message":"Promo code saved successfully"}
    except PromoCodeExistException as error:     
        logger.error("Promo code already exists")
        raise PromoCodeExistException()
    except Exception as error:
        logger.error(f"Error while trying to save promo code: {error}")
        raise PromoSaveException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

@router.post('/send_promo_code_email', dependencies= [Depends(JWTBearer())])
async def promo_code_email(promo_id : int = Form(...), users_id_list : str = Form(...)):
    try:
        logger.info("Initiating '/send_promo_code_email' API")
        # Convert users into list
        users_list = ast.literal_eval(users_id_list)
        db= SessionLocal()
        email_template=db.query(EmailTemplate).filter(
            EmailTemplate.email_template_type_id == 2,EmailTemplate.is_active == 1
            ).first()     
        if email_template:
            template_url = email_template.template_url
            logger.info("Promotional email template url retrieved database")
        else:
            logger.info("No active promotional email template found in database.")
        for user in users_list:
            user_email=db.query(User).filter(User.user_id == user).first()
            to_email = user_email.email
            promo_code = db.query(PromoCode).filter(PromoCode.promo_id == promo_id).first()
            user_promo_code = promo_code.promo_code
            days = promo_code.days
            str_days = str(days)
            send_user_promo_code_email(user_promo_code,str_days,to_email, template_url)
        logger.info("Promo code sent to selected users successfully")
        return {"message" : "Promo code email sent successfully"}

    except Exception as error:
        logger.error(f"Error while sending promo code email : {error}")
        raise PromoCodeEmailException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        

@router.post('/user_promo_code_apply', dependencies= [Depends(JWTBearer())])
async def promo_code_apply(user_id : int = Form(...),promo_code : str = Form(...)):
    try:
        logger.info("Initiating '/user_promo_code_apply' API")
        db=SessionLocal()
        
        promo_code_filter = db.query(PromoCode).filter(PromoCode.promo_code == promo_code).first()
  
        if promo_code_filter:
            logger.info("promo_code records retrieved from database")
            promo_id = promo_code_filter.promo_id
            days_to_add = promo_code_filter.days
            
            user_promo_code = db.query(UserPromoCodeDetails).filter(
                UserPromoCodeDetails.user_id == user_id,
                UserPromoCodeDetails.promo_id == promo_id, UserPromoCodeDetails.status == 1).first()

            if user_promo_code:
                logger.info("User promo code details retrieved from database")
                #To add x days to the users current subscription
                user_subscription_order = db.query(UserSubscriptionOrder).filter(
                    UserSubscriptionOrder.user_id == user_id, UserSubscriptionOrder.is_valid == 1
                ).first()

                if user_subscription_order:
                    logger.info("User subscription order details retrieved from database")
                    # Calculate the new validity date
                    new_validity_date = user_subscription_order.ordervalidity_date + timedelta(days=days_to_add)

                    # Update user subscription order with the new validity date
                    db.query(UserSubscriptionOrder).filter(
                        UserSubscriptionOrder.user_id == user_id, UserSubscriptionOrder.is_valid == 1
                    ).update(
                        {"ordervalidity_date": new_validity_date}
                    )
                    
                    db.query(UserPromoCodeDetails).filter(
                    UserPromoCodeDetails.user_id == user_id,
                    UserPromoCodeDetails.promo_id == promo_id).update(
                        {
                            "status" : 0,
                            "consumed_by" : user_id,
                            "consumed_date" : func.now()
                        }
                    )
                    db.commit()
                    logger.info("User subscription order and user promo code details records updated successfully")
                    logger.info(f"promo code applied successfully for user_id = {user_id}")
                    
                    return{"message" : f"Promo code applied. {days_to_add} days added to your current subscription successfully"}
                else :
                    logger.error("User does not have subscription")
                    raise UserPromoCodeException()
            else:
                logger.error("User has already used this promo code")
                raise  PromoCodeUsedException()
        else:
            logger.error("Used entered invalid promo code")
            raise InvalidPromoCodeException()
    except PromoCodeUsedException as error:
        raise PromoCodeUsedException()
    except UserPromoCodeException as error:
        raise UserPromoCodeException()
    except InvalidPromoCodeException as error:
        raise InvalidPromoCodeException()
    except Exception as error:
        logger.error(f"Error while applying user promo code : {error}")
        raise UserPromoCodeApplyException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

@router.get('/get_subscribed_users_list', dependencies= [Depends(JWTBearer())])
async def get_subscribed_users_list():
    try:
        logger.info("Initiating '/get_subscribed_users_list' API")
        db=SessionLocal()
        response = []

        results = db.query(User.email, User.user_id, SubscriptionDetails.subscription_name) \
            .join(UserCredit, User.user_id == UserCredit.user_id) \
            .join(UserSubscriptionOrder, UserCredit.order_id == UserSubscriptionOrder.unique_orderid) \
            .join(SubscriptionDetails, UserSubscriptionOrder.subscription_id == SubscriptionDetails.subdetails_id) \
            .filter(UserCredit.user_id.isnot(None)).all()

        if results:
            for email, user_id, subscription_name in results:
                user_details = {
                    "user_id": user_id,
                    "email": email,
                    "subscription_name": subscription_name
                }
                response.append(user_details)
        
        else:
            details = {"message": "No users have subscribed yet!"}
            response.append(details)

        logger.info("Subscribed users list received successfully!")
        return response

    except Exception as error:
        logger.error(f"Error while getting subscribed users list: {error}")
        raise SubscribedUsersException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)       


@router.post('/save_testimonial', dependencies= [Depends(JWTBearer())])
async def save_testimonial(
    author_image: UploadFile = File(...), 
    author_name: str = Form(...), 
    author_company: str = Form(...), 
    testimonial_content: str = Form(...), 
    rating: int = Form(...),
    user_id: int = Form(...)
):
    try:
        logger.info("Initiating '/save_testimonial' API")

        current_timestamp = int(datetime.timestamp(datetime.now()))
        file_extension = author_image.filename.split(".")[-1]
        author_image_filename = f"author_{current_timestamp}.{file_extension}"
        prefix = f"author/{author_image_filename}"
        
        upload_media_to_s3(author_image, prefix)
        update_testimonial_details(user_id, author_image_filename, author_name, author_company, testimonial_content, rating)
        logger.info("Testimonial saved successfully!")

        return {"message": "Testimonial saved successfully!"}  

    except MediaUploadException:
        raise MediaUploadException()

    except Exception as error:
        logger.error(f"Error while saving testimonial: {error}")
        raise SaveTestimonialException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)  


async def get_video_resolution(video_file: UploadFile):
    try:
        contents = await video_file.read()
        nparr = np.frombuffer(contents, np.uint8)

        with imageio.get_reader(io.BytesIO(nparr), format='mp4') as video_reader:
            # Get the resolution from the first frame
            first_frame = video_reader.get_data(0)
            height, width, _ = first_frame.shape

        if width < 1280 or height < 720:
            logger.error(f"Expected video with minimum resolution of 720p but received {height}p*{width}p")
            raise VideoQualityException()
        else:
            return True
        
    except VideoQualityException:
        raise VideoQualityException()

    except Exception as error:
        logger.error(f"Error while getting the resolution of the video: {error}")
        raise VideoResolutionException()
    

@router.post("/upload_product_video", dependencies= [Depends(JWTBearer())])
async def upload_product_video(
    product_video: UploadFile, 
    product_thumbnail: UploadFile,
    product_title: str = Form(...), 
    product_content: str = Form(...), 
    user_id: int = Form(...)
):
    try:
        logger.info("Initiating '/save_product_video' API")
        if not product_video.filename.lower().endswith(('.mp4', '.avi', '.mov')):
            logger.error("Received invalid video format for product video")
            raise InvalidVideoFormatException()
        
        if not product_thumbnail.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            logger.error("Received invalid thumbnail format for product video")
            raise InvalidThumbnailFormatException()
        
        result = await get_video_resolution(product_video)
        if result:
            current_timestamp = int(datetime.timestamp(datetime.now()))
            file_extension = product_video.filename.split(".")[-1]
            thumbnail_file_extension = product_thumbnail.filename.split(".")[-1]
            product_video_filename = f"product_{current_timestamp}.{file_extension}"
            product_video_thumbnail_filename = f"product_thumbnail_{current_timestamp}.{thumbnail_file_extension}"
            
            video_prefix = f"product/{product_video_filename}"
            video_thumbnail_prefix = f"product/{product_video_thumbnail_filename}"

            await product_video.seek(0)
            await product_thumbnail.seek(0)
            upload_media_to_s3(product_video, video_prefix)
            logger.info("Product video uploaded successfully!")
            upload_media_to_s3(product_thumbnail, video_thumbnail_prefix)
            logger.info("Product video thumbnail uploaded successfully!")
            update_product_details(user_id, product_video_filename, product_video_thumbnail_filename, product_title, product_content)
            logger.info("Product video information updated to database successfully!")

        return {"message": "Product video uploaded successfully!"}

    except InvalidVideoFormatException:
        raise InvalidVideoFormatException()
    
    except InvalidThumbnailFormatException:
        raise InvalidThumbnailFormatException()

    except MediaUploadException:
        raise MediaUploadException()
    
    except VideoQualityException:
        raise VideoQualityException()
    
    except VideoResolutionException:
        raise VideoResolutionException()

    except Exception as error:
        logger.error(f"Error while saving product video: {error}")
        raise SaveProductException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.get("/get_order_details",  response_model=Page[OrderDetails], dependencies = [Depends(JWTBearer())])
async def get_order_details(page_no: int = Query(1, gt=0), page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating API call for /get_order_details")  
        user_order_list, counts = get_all_order_details(page_no, page_size)
        if counts > 0 :
            required_pages = math.ceil(counts/page_size)
            logger.info("Order details obtained for all users successfully!")
        else:
            logger.info("Users are yet to subscribe")
            required_pages = 0 
        return Page(items=user_order_list, total=counts, page=page_no, size=page_size, pages=required_pages)
    
    except Exception as error:
        logger.error(f"Error while retrieving order details: {error}")
        raise OrdersDetailException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)     
        
        
@router.get('/get_users_list_and_current_credit', dependencies = [Depends(JWTBearer())])
async def get_users_list():
    try:
        logger.info("Initiating '/get_users_list_and_current_credit' API")
        db = SessionLocal()
        users_list = []
        users = db.query(User).all()
        for user in users:
            user_credit = db.query(UserCredit).filter(UserCredit.user_id == user.user_id).first()
            if user_credit:
                current_credit = user_credit.current_credit if user_credit.current_credit else 0
                free_credit = user_credit.free_credit if user_credit.free_credit else 0
                old_credit = user_credit.old_credit if user_credit.old_credit else 0
                credit_availability = current_credit + free_credit + old_credit
                users_list.append({"email": user.email,
                                "user_id": user.user_id,
                                "current_credit": credit_availability})  
            else:
                users_list.append({"email": user.email,
                                "user_id": user.user_id,
                                "current_credit": 0})  
                
        logger.info("User details retrieved successfully")   
        return users_list
    except Exception as error:
        logger.error(f"Error while getting users list: {error}")
        raise GetUsersListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)  
        
        
        
@router.post('/add_free_credit_to_user', dependencies = [Depends(JWTBearer())])
async def add_credit_to_user(user_id: int = Form(...) ,
                             new_credit: int = Form(...) ):
    try:
        logger.info("Initiating '/add_free_credit_to_user' API")
        db = SessionLocal()
        user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
        if user_credit:
            free_credit = user_credit.free_credit + new_credit  
            db.query(UserCredit).filter(UserCredit.user_id == user_id).update({"free_credit": free_credit})
            db.commit()
            logger.info(f"{new_credit} Credits updated to user successfully")
            return{"message": f"{new_credit} Credits updated to user successfully"}
        else:
            logger.info("User does not have record in user credit table")
            raise AddFreeCreditException()
            
    except Exception as error:
        logger.error(f"Error while updating credits: {error}")
        raise AddFreeCreditException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        

@router.post("/get_campaign_name_list", dependencies = [Depends(JWTBearer())])
async def retrieve_campaign_name_list(user_id: int = Form(...)):
    try:
        logger.info("Initiating 'get_campaign_name_list' API")
        db = SessionLocal()
        campaign_list =[]
        campaigns = db.query(Campaign).filter(Campaign.created_by == user_id,
                                            Campaign.is_deleted == 0).all()
        
        for campaign in campaigns:
            campaign_list.append({
                "campaign_id": campaign.campaign_id,
                "name": campaign.name
            })
        logger.info("Campaign name list retrieved successfully")
        return {"campaign_name_list": campaign_list}
    
    except Exception as error:
        logger.error(f"Error while retrieving campaign name list: {error}")
        raise GetCampaignListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)




@router.post("/new_referral_code", dependencies= [Depends(JWTBearer())])
async def referral_code_creation(
                                    user_id: int = Form(...),
                                    email: EmailStr = Form(...),
                                    referral_code: str = Form(...),
                                    expiration_date : str = Form(...),
                                    credits_to_be_awarded: int = Form(...)
                                ):
    try:
        logger.info("Initiated '/new_referral_code' API")
        db = SessionLocal()
        
        # Define the referral code pattern
        pattern =  r'^(?=.*[A-Z])[A-Z0-9]{4,}$'
        
        # Validate the referral code
        if not re.match(pattern, referral_code):
            logger.error("Invalid referral code pattern")
            raise ReferralCodePatternException()
        
        user = db.query(User).filter(User.email == email).first()
        if user:
            existing_referral_code = db.query(ReferralCodes).filter(ReferralCodes.referral_code == referral_code).first()
            if existing_referral_code:
                logger.error("Referral code already exists")
                raise ReferralCodeExistsException()
            
            expiration_date_utc = datetime.strptime(expiration_date, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            print(expiration_date_utc)
            current_utc_time = datetime.now().replace(tzinfo=timezone.utc)
            if expiration_date_utc <= current_utc_time:
                logger.error("expiration date set to past date")
                raise ExpirationDateException()
            
            autofill_referral_code_url = f"{url_scheme}://{application_hostname}/signUp?code={referral_code}"
            
            new_referral_code = ReferralCodes(
                                                    referral_user_id = user.user_id,
                                                    referral_code = referral_code,
                                                    issued_date = func.now(),
                                                    expiration_date = expiration_date_utc,
                                                    active_status = 1,
                                                    credits_awarded = credits_to_be_awarded,
                                                    autofill_code_url = autofill_referral_code_url,
                                                    created_by = user_id,
                                                    created_on = func.now()
                                                    )
            db.add(new_referral_code)
            db.commit()
            logger.info(f"New referral code created for user: {email}")
            return {"message": "Referral code created successfully!"}
        else:
            logger.error("User not found")
            raise UserDoesNotFoundException()
    except ReferralCodePatternException:
        raise ReferralCodePatternException()
    
    except ExpirationDateException:
        raise ExpirationDateException()
    
    except UserDoesNotFoundException:
        raise UserDoesNotFoundException()
    
    except ReferralCodeExistsException:
        raise ReferralCodeExistsException()
    
    except Exception as error:
        logger.error(f"Error while creating referral code: {error}")
        raise ReferralCodeCreateException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/referral_code_user", dependencies= [Depends(JWTBearer())])
async def referral_code_users(referral_code: str = Form(...)):
    try:
        logger.info("Initiating '/referral_code_user' API")
        db = SessionLocal()
        users_list = []
        existing_referral_code = db.query(ReferralCodes).filter(ReferralCodes.referral_code == referral_code).first()
        if existing_referral_code:
            referral_code_id = existing_referral_code.referral_code_id
            referral_code_users = db.query(ReferralCodeUsersMapping).filter(ReferralCodeUsersMapping.referral_code_id == referral_code_id).all()
            for referral_code_user in referral_code_users:
                user_id = referral_code_user.user_id
                user = db.query(User).filter(User.user_id == user_id).first()
                users_list.append(user.email)
            return {"referral_code_users_list": users_list}
        else:
            logger.error(referral_not_found)
            raise ReferralCodeNotFoundException()
    
    
    except Exception as error:
        logger.error(f"Error while getting the referral code users: {error}")
        raise GetReferralCodeUsersException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/track_revenue_from_referral_code", dependencies= [Depends(JWTBearer())])
async def track_revenue(referral_code : str = Form(...)):
    try:
        logger.info("Initiating '/track_revenue_from_referral_code' API")
        db = SessionLocal()
        existing_referral_code = db.query(ReferralCodes).filter(ReferralCodes.referral_code == referral_code).first()
        if existing_referral_code:
            revenue = 0
            referral_code_id = existing_referral_code.referral_code_id
            referral_code_users_mapping = db.query(ReferralCodeUsersMapping).filter(ReferralCodeUsersMapping.referral_code_id == referral_code_id).all()
            for referral_code_user_mapping in referral_code_users_mapping:
                user_id = referral_code_user_mapping.user_id
                orders = db.query(Orders).filter(Orders.user_id == user_id,
                                                         Orders.order_status_id == 3).all()

                if orders:
                    for order in orders:
                        plan_type_id = order.plan_type_id
                        plan_type = db.query(PlanType).filter(PlanType.plan_type_id == plan_type_id).first()
                        amount = plan_type.amount
                        if plan_type.subscription_duration_id == 1:
                            revenue += amount
                        else:
                            amount *= 12
                            revenue += amount  
            return {"revenue": f"${int(revenue)}"}
        else:
            logger.error(referral_not_found)
            raise ReferralCodeNotFoundException()
    
    except Exception as error:
        print(error)
        logger.error(f"Error while tracking revenue from referral code: {error}")
        raise ReferralCodeTrackRevenueException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/get_referral_code_list", dependencies= [Depends(JWTBearer())])
async def retrieve_referral_code_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    try:
        logger.info("Initiating '/get_referral_code_list' API")
        db = SessionLocal()
        referral_code_list = []
        current_time = datetime.now()  # Get the current time in UTC
        
        # Calculate offset
        offset = (page - 1) * page_size
        
        # Query total count
        total_count = db.query(ReferralCodes).count()
        
        # Query referral codes with limit and offset
        referral_codes = db.query(ReferralCodes).order_by(desc(ReferralCodes.referral_code_id)).offset(offset).limit(page_size).all()
        

        for single_referral_code in referral_codes:
            
            referral_code_id = single_referral_code.referral_code_id
            revenue = 0
            referral_code_users_mapping = db.query(ReferralCodeUsersMapping).filter(ReferralCodeUsersMapping.referral_code_id == referral_code_id).all()
            for referral_code_user_mapping in referral_code_users_mapping:
                user_id = referral_code_user_mapping.user_id
                orders = db.query(Orders).filter(Orders.user_id == user_id,
                                                        Orders.order_status_id == 3).all()

                if orders:
                    for order in orders:
                        plan_type_id = order.plan_type_id
                        plan_type = db.query(PlanType).filter(PlanType.plan_type_id == plan_type_id).first()
                        amount = plan_type.amount
                        if plan_type.subscription_duration_id == 1:
                            revenue += amount
                        else:
                            amount *= 12
                            revenue += amount
            no_of_users_on_boarded = db.query(ReferralCodeUsersMapping).filter(ReferralCodeUsersMapping.referral_code_id == referral_code_id).count()
            # Get the user IDs associated with the referral code
            user_ids_data = db.query(ReferralCodeUsersMapping.user_id).filter(
                ReferralCodeUsersMapping.referral_code_id == referral_code_id).all()

            # Extract user IDs from the query result
            user_ids = [user_id for (user_id,) in user_ids_data]

            # Get the email addresses for the extracted user IDs
            users_list_data = db.query(User.email).filter(User.user_id.in_(user_ids)).all()

            # Extract email addresses from the query result
            users_list = [email for (email,) in users_list_data]
            is_active = 1 if single_referral_code.expiration_date > current_time else 0
            
            referral_user = db.query(User).filter(User.user_id == single_referral_code.referral_user_id).first()
            referral_email = referral_user.email if referral_user else None
            referral_code_list.append({
                "referral_code_id" : single_referral_code.referral_code_id,
                "referral_email": referral_email,
                "referral_code": single_referral_code.referral_code,
                "issued_date": single_referral_code.issued_date,
                "expiration_date": single_referral_code.expiration_date,
                "credits_awarded_on_sign_up": single_referral_code.credits_awarded,
                "is_active": is_active,
                "no_of_users_on_boarded": no_of_users_on_boarded,
                "users_list": users_list,
                "revenue_from_referral_code_signed_up_users": revenue
            })
            users_list = []
        
        logger.info("Referral code list retrieved successfully")
        return {
            "referral_code_list": referral_code_list,
            "total_count": total_count,
            "page": page,
            "page_size": page_size
        }
    except Exception as error:
        print(error)
        logger.error(f"Error while retrieving referral code list: {error}")
        raise GetReferralCodeListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/cancel_referral_code", dependencies= [Depends(JWTBearer())])
async def referral_code_expiration(referral_code_id:int = Form(...)):
    try:
        logger.info("Initiating 'cancel_referral_code' API")
        db = SessionLocal()
        referral_code = db.query(ReferralCodes).filter(ReferralCodes.referral_code_id == referral_code_id).first()
        if referral_code:
            new_expiration_date = datetime.now(timezone.utc) - timedelta(minutes=1)
            
            db.query(ReferralCodes).filter(ReferralCodes.referral_code_id == referral_code_id).update({
                                                                                                        "expiration_date": new_expiration_date
                                                                                                    })
            db.commit()
            logger.info(f"Referral code id - {referral_code_id} cancelled successfully")
            return {"message": "Cancelled the code successfully"}           
        else:
            logger.info(referral_not_found)
            raise ReferralCodeNotFoundException()                                                                     
        
    except ReferralCodeNotFoundException:
        raise ReferralCodeNotFoundException()
    except Exception as error:
        print(error)
        logger.error(f"Error while canceling referral code: {error}")
        raise CancelReferralCodeListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)





@router.post("/transfer_campaign", dependencies=[Depends(JWTBearer())])
async def move_campaign(
                        background_tasks: BackgroundTasks,
                        super_admin_user_id: int = Form(...),
                        super_admin_campaign_id: int = Form(...),
                        user_ids: str = Form(...),
                        ):
    try:
        logger.info("Initiating 'transfer_campaign' API")
        db = SessionLocal()
        user_ids_list = ast.literal_eval(user_ids)
        
        super_admin_campaign = db.query(Campaign).filter(Campaign.campaign_id == super_admin_campaign_id).first()
        if super_admin_campaign is None:
            logger.error(f"campaign with campaign id - {super_admin_campaign_id} not found")
            raise CampaignNotFoundException()

        for i, new_user_id in enumerate(user_ids_list):
            is_last = (i == len(user_ids_list) - 1)
            background_tasks.add_task(transfer_campaign_task, super_admin_user_id, super_admin_campaign_id, new_user_id, is_last)

        db.query(Campaign).filter(Campaign.campaign_id == super_admin_campaign_id).update({"is_deleted": 1})
        db.commit()
        logger.info("Super admin campaign deleted from database")

        return {"message": "Campaign transfer initiated. An email will be sent to you once it's completed."}
    
    except CampaignNotFoundException:
        raise CampaignNotFoundException()
    
    except Exception as error:
        logger.error(f"Error while transferring campaign: {error}")
        raise TransferCampaignException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
from src.routers.super_admin.exceptions import PromoCodeEmailException, PromoCodeListException, MediaUploadException, \
    ProductUpdateException, TestimonialUpdateException, OrdersDetailException, CampaignNotFoundException
from src.routers.auth.authexceptions import SignUpException
from src.read_secrets import config
from src.database import SessionLocal
from src.schemas import PromoCode, Product, Testimonials, User, Orders, Campaign, Post
from sqlalchemy import desc
from sqlalchemy.sql import func
from src.functions import transfer_s3_images, send_complete_transfer_email
import json
import subprocess
import requests
import boto3
from datetime import datetime
import json
from src import logger_setup
import io

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()



AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']
bucket_name = config['aws_bucket_name']
smtp_server = config['smtp_server']
smtp_port = config['smtp_port']
smtp_user = config['smtp_user']
smtp_password = config['smtp_password']
from_email =  config['from_email']
promo_code_html_template_url = config["promo_code_html_template_url"]
from_display_name = config["from_display_name"]



def upload_edited_image_s3(template, key):

    try:
        s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY)
        
        s3.upload_fileobj(template.file, bucket_name, key)
        logger.info("Templates are uploaded to S3 successfully.")                     

        return True
    
    except Exception as error:
        logger.error(f"Error while uploading images to s3: {error}")        
        raise error
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
    
def send_welcome_email(template_url,to_email):
    try:
        key=f"email_template/template_type_id+%3D+1/{template_url}"
        welcome_email_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
        subject = "Welcome to Raver!"
        # Fetch the content of the HTML file
        response = requests.get(welcome_email_url)
        if response.status_code == 200:
            email_content = response.text
        else:         
            raise SignUpException()
        
        # Define the swaks command as a list of arguments
        swaks_command = [
            'swaks',
            '--to', to_email,
            # '--from', from_email,
            '--server', f'{smtp_server}:{smtp_port}',
            '--tls',
            '--tls-protocol=TLSv1_2',
            '--auth',
            f'--auth-user={smtp_user}',
            f'--auth-password={smtp_password}',
            '--header', f'From: "{from_display_name}" <{from_email}>',
            '--header', f'Subject: {subject}',
            '--add-header', 'MIME-Version: 1.0',
            '--add-header', 'Content-Type: text/html; charset=utf-8',
            '--body', email_content 
        ]

        # Execute the swaks command
        subprocess.run(swaks_command, check=True)
    except SignUpException:
        logger.error("Error while getting welcome email template url from S3")
        raise SignUpException()
    except Exception as error:
        logger.error(f"Error while sending welcome email: {error}")
        raise SignUpException()    
    
   

def send_user_promo_code_email(user_promo_code, days, to_email, template_url):
    try:   
        key=f"email_template/template_type_id+%3D+2/{template_url}"
        promotional_email_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
        # Fetch the content of the HTML file
        response = requests.get(promotional_email_url)
        if response.status_code == 200:
            promo_content = response.text
        else:
            raise error
        subject = "Promo code"
        # Define the swaks command as a list of arguments
        swaks_command = [
            'swaks',
            '--to', to_email,
            # '--from', from_email,
            '--server', f'{smtp_server}:{smtp_port}',
            '--tls',
            '--tls-protocol=TLSv1_2',
            '--auth',
            f'--auth-user={smtp_user}',
            f'--auth-password={smtp_password}',
            '--header', f'From: "{from_display_name}" <{from_email}>',
            '--header', f'Subject: {subject}',
            '--add-header', 'MIME-Version: 1.0',
            '--add-header', 'Content-Type: text/html',
            '--body', promo_content.replace("{PROMO CODE}", user_promo_code)\
                .replace("{days}", days)
        ]

        # Execute the swaks command
        subprocess.run(swaks_command, check=True)
    
    except Exception as error:
        raise PromoCodeEmailException()
    

def get_promo_code_list_by_id(user_id):
    try:
        db = SessionLocal()
        promo_codes = db.query(PromoCode).filter(PromoCode.created_by == user_id).all()
        if promo_codes:
            promo_code_list = []
            for promo_code in promo_codes:
                promo_code_list.append({
                    "promo_id" : promo_code.promo_id ,
                    "promo_name" : promo_code.promo_name,
                    "promo_code" : promo_code.promo_code,
                    "days" : promo_code.days ,
                    "created_date" : promo_code.created_date  
                })
            return promo_code_list     
        else:
            return {"message" : "No promo code created yet"}
    except Exception as error:
        logger.error(f"Error while fetching promo code list: {error}") 
        raise PromoCodeListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def upload_media_to_s3(media, key):
    try:
        s3 = boto3.client('s3', aws_access_key_id = AWS_ACCESS_KEY_ID, aws_secret_access_key = AWS_SECRET_ACCESS_KEY) 
        s3.upload_fileobj(media.file, bucket_name, key)
        s3_obj_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
        logger.info("Media uploaded to S3 successfully!")
        return s3_obj_url
    
    except Exception as error:
        logger.error(f"Error while uploading media to s3: {error}")        
        raise MediaUploadException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def update_product_details(user_id, product_video_url, product_thumbnail_url, product_title, product_content):
    try:
        db = SessionLocal()

        new_product = Product(
            product_title = product_title,
            product_content = product_content,
            product_video = product_video_url,
            product_thumbnail = product_thumbnail_url,
            created_by = user_id,
            created_date = func.now()
        )
 
        db.add(new_product)
        db.commit()
        logger.info("Product details saved successfully !")

    except Exception as error:
        logger.error(f"Error while saving product details to database: {error}")        
        raise ProductUpdateException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def update_testimonial_details(user_id, author_image_filename, author_name, author_company, testimonial_content, rating):
    try:
        db = SessionLocal()

        new_testimonial = Testimonials(
            author_image = author_image_filename,
            author_name = author_name,
            author_company = author_company,
            testimonial_content = testimonial_content,
            rating =  rating,
            created_by = user_id,
            created_date = func.now()
        )
 
        db.add(new_testimonial)
        db.commit()
        logger.info("Testimonial details saved successfully !")

    except Exception as error:
        logger.error(f"Error while saving testimonial to database: {error}")        
        raise TestimonialUpdateException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def get_all_order_details(page, page_size):
    try:
        logger.info("Getting order details for all users")
        db = SessionLocal()
        user_order_details = []
        total_count = 0
        order_list = db.query(Orders, User.email).join(User, User.user_id == Orders.user_id).filter(Orders.order_status_id == 3).order_by(desc(Orders.order_id)).limit(page_size).offset((page - 1) * page_size).all()
        
        total_count = db.query(Orders, User.email).join(User, User.user_id == Orders.user_id).filter(Orders.order_status_id == 3).count()
        
        if order_list:
            for orders, email in order_list:
                user_order_details.append({
                    "Email" : email,
                    "OrderID" : orders.order_id,
                    "Date" : orders.created_date,
                    "Plan" : orders.plan_type_id,
                    "Billing" : orders.plan_duration,
                    "Payment" : orders.amount,
                    "Status" : orders.order_status_id
                })
        logger.info("Order details obtained successfully !")
        return  user_order_details, total_count
    
    except Exception as error:
        logger.error(f"Error occurred while fetching order details: {error}")
        raise OrdersDetailException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
        

def transfer_campaign_task(super_admin_user_id: int, super_admin_campaign_id: int, new_user_id: int, is_last: bool):
    try:
        db = SessionLocal()
        print(new_user_id)
        logger.info("Initiating 'transfer_campaign' task for user_id: %s", new_user_id)

        super_admin = db.query(User).filter(User.user_id == super_admin_user_id).first()
        super_admin_company_id = super_admin.company_id
        super_admin_campaign = db.query(Campaign).filter(Campaign.campaign_id == super_admin_campaign_id).first()

        if super_admin_campaign is None:
            logger.error(f"Campaign with campaign id - {super_admin_campaign_id} not found")
            raise CampaignNotFoundException()

        user = db.query(User).filter(User.user_id == new_user_id).first()
        company_id = user.company_id

        new_campaign_data = {
            "company_id": company_id,
            "name": f"{super_admin_campaign.name} (RAVER Created)",
            "product_info": super_admin_campaign.product_info,
            "optional_info": super_admin_campaign.optional_info,
            "status": 2,
            "is_deleted": False,
            "is_downloaded": False,
            "created_date": func.now(),
            "created_by": new_user_id,
        }
        new_campaign = Campaign(**new_campaign_data)
        db.add(new_campaign)
        db.flush()  # Flush to get the auto-generated campaign_id

        original_posts = db.query(Post).filter(Post.campaign_id == super_admin_campaign_id, Post.is_deleted == False).all()
        for original_post in original_posts:
            new_post_data = {
                "campaign_id": new_campaign.campaign_id,
                "social_media_id": original_post.social_media_id,
                "caption": original_post.caption,
                "image_filename": original_post.image_filename,
                "status": 1,
                "is_deleted": False,
                "is_downloaded": False,
                "created_date": func.now(),
                "created_by": new_user_id,
            }
            new_post = Post(**new_post_data)
            db.add(new_post)
        db.commit()
        logger.info("Campaign and post records transferred in database for user_id: %s", new_user_id)

        transfer_s3_images(super_admin_campaign_id, super_admin_company_id, new_campaign.campaign_id, company_id)
        logger.info("Campaign images transferred successfully in S3 for user_id: %s", new_user_id)

        if is_last:
            super_admin_user = db.query(User).filter(User.user_id == super_admin_user_id).first()
            logger.info("Completed all transfers")
            send_complete_transfer_email(super_admin_user.email,super_admin_campaign.name)
    except Exception as error:
        logger.error(f"Error while transferring campaign for user_id: %s, error: {error}", new_user_id)
        db.rollback()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

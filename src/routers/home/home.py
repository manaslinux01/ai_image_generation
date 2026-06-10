from fastapi import APIRouter
from src.database import SessionLocal
from sqlalchemy import and_
from src import logger_setup
from src.schemas import Product, Testimonials
from src.routers.home.home_exceptions import ProductDetailsException, TestimonialDetailsException
from src.read_secrets import config
from datetime import datetime
import json
import io


logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

router = APIRouter()

bucket_name = config['aws_bucket_name']


@router.get('/get_product_videos')
async def get_product_videos():
    try:
        logger.info("Initiating '/get_product_videos' API")
        db = SessionLocal()
        response = []

        results = db.query(Product).filter(and_(Product.is_active == 1, Product.is_deleted == 0)).all()

        if results:
            for result in results:
                product_video_url = f"https://{bucket_name}.s3.amazonaws.com/product/{result.product_video}"
                product_video_thumbnail_url = f"https://{bucket_name}.s3.amazonaws.com/product/{result.product_thumbnail}"
                product_details = {
                    "product_id": result.product_id,
                    "product_title": result.product_title,
                    "product_content": result.product_content,
                    "product_video": product_video_url,
                    "product_thumbnail": product_video_thumbnail_url
                 }
                response.append(product_details)
        
        else:
            details = {"message": "There are no product videos"}
            response.append(details)

        logger.info("Product details retrieved successfully!")
        return response

    except Exception as error:
        logger.error(f"Error while getting product details: {error}")
        raise ProductDetailsException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)    


@router.get('/get_testimonials')
async def get_testimonials():
    try:
        logger.info("Initiating '/get_testimonials' API")
        db = SessionLocal()
        response = []

        results = db.query(Testimonials).filter(Testimonials.is_deleted == 0).all()

        if results:
            for result in results:
                author_image_url = f"https://{bucket_name}.s3.amazonaws.com/author/{result.author_image}"
                testimonial_details = {
                    "author_name": result.author_name,
                    "author_company": result.author_company,
                    "author_image_url": author_image_url,
                    "testimonial_content": result.testimonial_content,
                    "rating": result.rating
                 }
                response.append(testimonial_details)
        
        else:
            details = {"message": "There are no testimonials"}
            response.append(details)

        logger.info("Testimonials retrieved successfully!")
        return response

    except Exception as error:
        logger.error(f"Error while getting testimonial details: {error}")
        raise TestimonialDetailsException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)    
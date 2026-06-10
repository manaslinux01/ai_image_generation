from fastapi import APIRouter, Form, Depends, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from src.routers.auth.auth_bearer import JWTBearer
from src.routers.video.functions import upload_thumbnail_to_s3, upload_video_to_s3,\
generate_thumbnail_with_moviepy, download_video_from_s3, convert_image_format,\
publish_video_to_facebook, publish_video_to_instagram, create_cover_image_for_instagram
from src.database import SessionLocal
from src.functions import chatgpt_conversation
from src.routers.video.exceptions import UploadVideoException, GetUploadVideoListException,\
VideoNotFoundException, DeleteUploadVideoListException, EditUploadVideoListException, GetUploadVideoException,\
GenerateVideoCaptionException, FacebookNotLinkedException, InstagramNotLinkedException, VideoPublishException,\
FBVideoPublishException, InvalidUsernameException
from src.read_secrets import config
from src.schemas import UploadVideo, Company, CompanySocialMediaMapping, UserTags
from src.cryptography import decrypt_string
from sqlalchemy import func, desc
from src import logger_setup
from datetime import datetime
import tempfile
import json
import re
import io


router = APIRouter()

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()
    
bucket_name = config['aws_bucket_name']
AWS_ACCESS_KEY_ID = config['S3_Access_Key']
AWS_SECRET_ACCESS_KEY = config['S3_Secret_Key']


@router.get("/upload_video_list", dependencies=[Depends(JWTBearer())])
async def upload_video_list_details(user_id: int,
                                    page: int = Query(1, gt=0),
                                    page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating '/upload_video_list' API")
        db = SessionLocal()
        
        # Calculate offset for pagination
        offset = (page - 1) * page_size

        # Get total count of videos
        total_count = db.query(UploadVideo).filter(
            UploadVideo.created_by == user_id,
            UploadVideo.is_deleted == 0
        ).count()

        # Calculate total pages
        total_pages = (total_count + page_size - 1) // page_size  # Ceiling division

        # Retrieve the paginated list of videos
        upload_video_lists = db.query(UploadVideo).filter(
            UploadVideo.created_by == user_id,
            UploadVideo.is_deleted == 0
        ).order_by(desc(UploadVideo.created_on)).offset(offset).limit(page_size).all()


        video_list = []
        for upload_video_list in upload_video_lists:
            image_path = f"https://{bucket_name}.s3.amazonaws.com/video/{user_id}/{upload_video_list.upload_video_id}/{upload_video_list.thumbnail_filename}"
            base64_img = convert_image_format(image_path)
            
            media_selected = []
            if upload_video_list.facebook == "1":
                media_selected.append(1)
            
            if upload_video_list.instagram == "1":
                media_selected.append(2)

            user_tags = []
            upload_video_id = upload_video_list.upload_video_id
            user_tags_list = db.query(UserTags).filter(UserTags.tagged_video_id == upload_video_id, UserTags.is_deleted == 0).all()
            if user_tags_list:
                for user_tag in user_tags_list:
                    username = user_tag.username
                    user_tags.append(username)

            logger.info("Video URL retrieved successfully")
            video_list.append({
                "upload_video_id": upload_video_id,
                "title": upload_video_list.title,
                "description": upload_video_list.description,
                "created_on": upload_video_list.created_on,
                "status": upload_video_list.status,
                "media_selected": media_selected,
                "fb_caption": upload_video_list.fb_caption,
                "insta_caption": upload_video_list.insta_caption,
                "user_tags": user_tags,
                "image_overlay_text": upload_video_list.image_overlay_text,
                "thumbnail_image": base64_img,
            })

        logger.info("Upload video list retrieved successfully")
        return {
            "video_list": video_list,
            "total_count": total_count,
            "total_pages": total_pages,
            "page": page,
            "page_size": page_size
        }

    except Exception as error:
        logger.error(f"Error while retrieving upload video list for user_id {user_id} : {error}")
        raise GetUploadVideoListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.post("/create_upload_video", dependencies=[Depends(JWTBearer())])
async def create_upload_video(video_file: UploadFile = File(...),
                       title: str = Form(...),
                       description: str = Form(...),
                       user_id: int = Form(...),
                       ):
    try:
        logger.info("Initiating '/create_upload_video' API")
        db = SessionLocal()
        new_upload_video = UploadVideo(
            title=title,
            description=description,
            created_by=user_id,
            created_on=func.now(),
            status = 1,
            is_deleted=0,
            facebook = 0,
            instagram = 0
        )
        db.add(new_upload_video)
        db.commit()
        logger.info("Upload video new record created in database")
        db.refresh(new_upload_video)
        upload_video_id = new_upload_video.upload_video_id

        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))

        # Step 1: Upload the video to S3
        video_filename, s3_url = upload_video_to_s3(video_file, user_id, upload_video_id)

        # Step 2: Download the video from S3 to generate a thumbnail
        video_path = download_video_from_s3(s3_url)

        # Step 3: Generate and upload the thumbnail
        thumbnail_path = generate_thumbnail_with_moviepy(video_path, f"/tmp/thumbnail_{timestamp}")
        original_thumbnail_filename, resized_thumbnail_filename = upload_thumbnail_to_s3(thumbnail_path, user_id, upload_video_id, timestamp)

        # Update the database with the video and thumbnail filenames
        new_upload_video.video_filename = video_filename
        new_upload_video.thumbnail_filename = resized_thumbnail_filename
        new_upload_video.original_thumbnail_filename = original_thumbnail_filename
        db.commit()
        db.refresh(new_upload_video)
        upload_video_id = new_upload_video.upload_video_id
        logger.info("Video and thumbnail filename updated to the database")

        return {"message": "Video uploaded successfully",
                "upload_video_id": upload_video_id,
                "title": title,
                "description": description
                }

    except Exception as error:
        logger.error(f"Error while creating the upload video: {error}")
        raise UploadVideoException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



@router.get("/get_video", dependencies=[Depends(JWTBearer())])
async def retrieve_video(upload_video_id: int = Query(...), user_id: int = Query(...)):
    try:
        logger.info("Initiating '/get_video' API")
        db = SessionLocal()

        # Retrieve video from the database
        upload_video = db.query(UploadVideo).filter(
            UploadVideo.upload_video_id == upload_video_id,
            UploadVideo.created_by == user_id,
            UploadVideo.is_deleted == 0
        ).first()

        if not upload_video:
            logger.error(f"Video not found for upload_video_id: {upload_video_id}")
            raise VideoNotFoundException()

        # S3 video path
        video_key = f"video/{user_id}/{upload_video.upload_video_id}/{upload_video.video_filename}"

        # Get video from S3 as a stream
        video_obj = s3.get_object(Bucket=bucket_name, Key=video_key)
        video_stream = video_obj['Body']  # This is a StreamingBody
        content_length = video_obj['ContentLength']
        logger.info(f"Streaming started for upload video id - {upload_video_id}")
        # Stream the video to the client
        return StreamingResponse(video_stream, media_type="video/mp4", headers={"Content-Length": str(content_length)})
    
    except VideoNotFoundException:
        raise VideoNotFoundException()
    
    except Exception as error:
        logger.error(f"Error retrieving video for upload_video_id {upload_video_id}: {error}")
        raise GetUploadVideoException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.put("/edit_upload_video", dependencies=[Depends(JWTBearer())])
async def edit_upload_video(title: str = Form(...),
                            description: str = Form(...),
                            fb_caption: str = Form(None),
                            insta_caption: str = Form(None),
                            upload_video_id: int = Form(...),
                            media_selected: str = Form(...),
                            user_tags_str: str = Form(None),
                            image_overlay_text: str = Form(None),
                            user_id: int = Form(...)):
    try:
        logger.info("Initiating '/edit_upload_video' API")
        db = SessionLocal()
         # Initialize default values for facebook and instagram
        facebook = "0"
        instagram = "0"

        # Convert media_selected to a list for better comparison
        media_selected_list = media_selected.strip('[]').split(',')
        

        if "1" in media_selected_list and "2" in media_selected_list:
            facebook = "1"
            instagram = "1"
        elif "1" in media_selected_list:
            facebook = "1"
            instagram = "0"
        elif "2" in media_selected_list:
            facebook = "0"
            instagram = "1"

        upload_video = db.query(UploadVideo).filter(UploadVideo.upload_video_id == upload_video_id, UploadVideo.is_deleted == 0).first()

        if upload_video:
            insta_cover_url = None
            upload_video_id = upload_video.upload_video_id
            if image_overlay_text != upload_video.image_overlay_text:
                s3_key = f"video/{user_id}/{upload_video_id}/{upload_video.original_thumbnail_filename}"
                thumbnail_s3_url = f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"
                insta_cover_url = create_cover_image_for_instagram(upload_video_id, thumbnail_s3_url, user_id, image_overlay_text)
            
            if user_tags_str:
                existing_user_tags = db.query(UserTags).filter(UserTags.tagged_video_id == upload_video_id).all()
                for tag in existing_user_tags:
                    db.query(UserTags).filter(UserTags.tag_id == tag.tag_id).update({"is_deleted": 1})
                
                db.commit()

                user_tags = [id.strip() for id in user_tags_str.split(',') if id.strip()]

                for user_tag in user_tags:
                    new_user_tag = UserTags(
                        tagged_video_id = upload_video_id,
                        username = user_tag,
                        created_date = func.now(),
                        created_by = user_id,
                        is_deleted = 0
                    )
                    db.add(new_user_tag)
                    db.commit()
                    
            db.query(UploadVideo).filter(UploadVideo.upload_video_id == upload_video_id).update(
                {
                "title": title,
                "description": description,
                "fb_caption": fb_caption,
                "insta_caption": insta_caption,
                "modified_by": user_id,
                "modified_on": func.now(),
                "facebook": facebook,
                "instagram": instagram,
                "image_overlay_text": image_overlay_text,
                "insta_cover_url": insta_cover_url
                })
            db.commit()
            logger.info("Upload video edited successfully")

            return {"message": "Saved successfully"}
        else:
            logger.error(f"Video not found for upload_video_id: {upload_video_id}")
            raise VideoNotFoundException()
        
    except VideoNotFoundException:
        raise VideoNotFoundException()
    
    except Exception as error:
        logger.error(f"Error while editing the upload video for upload_video_id {upload_video_id} : {error}")
        raise EditUploadVideoListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.delete("/delete_upload_video", dependencies=[Depends(JWTBearer())])
async def delete_upload_video(upload_video_id: int = Form(...)):
    try:
        logger.info("Initiating '/delete_upload_video' API")
        db = SessionLocal()
        upload_video = db.query(UploadVideo).filter(UploadVideo.upload_video_id == upload_video_id).first()

        if upload_video:
            db.query(UploadVideo).filter(UploadVideo.upload_video_id == upload_video_id).update({"is_deleted": 1})
            db.commit()
            logger.info("Upload video deleted successfully")
            return {"message": "Video deleted successfully"}
        else:
            logger.error(f"Video not found for upload_video_id: {upload_video_id}")
            raise VideoNotFoundException()
        
    except VideoNotFoundException:
        raise VideoNotFoundException()
    
    except Exception as error:
        logger.error(f"Error while deleting the upload video for upload_video_id {upload_video_id} : {error}")
        raise DeleteUploadVideoListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()




@router.post("/generate_video_caption", dependencies=[Depends(JWTBearer())])
async def generate_video_caption(product_description: str = Form(...),
                                 company_id: int = Form(...)):
    try:
        logger.info("Initiating '/generate_video_caption' API")
        conversations = []
        response = {}

        db = SessionLocal()
        company = db.query(Company).filter(Company.company_id == company_id).first()    
        company_name = company.name
        company_description = company.description
        phone_number = company.phone_number

        if company_name and phone_number:
            insta_text_to_append = f"\n🌟 {company_name} | 📞 Reach us at {phone_number}!"
        elif company_name:
            insta_text_to_append = f"\n🌟 {company_name}"
        elif phone_number:
            insta_text_to_append = f"\n📞 Contact us at {phone_number}!"
        else:
            insta_text_to_append = ""



        if company_name == None:
            company_name = ""

        if company_description == None:
            company_description = ""
        
        try:
            # Read the prompt template and replace with user input values
            with open("src/routers/video/prompt_template.txt", 'r') as file: #
                file_content = file.read()
                prompt = file_content.replace("{company_name}", company_name)\
                                .replace("{company_description}", company_description)\
                                .replace("{product_description}", product_description)
            logger.info("Prompt template read successfully !")

        except Exception as error:
            logger.error(f"Error while reading the prompt template: {error}")
            raise error
        
        try:
            # Send prompt to chatgpt to get caption    
            conversations.append({'role': 'system', 'content': 'How may I help you?'})
            conversations.append({'role': 'user', 'content': prompt})
            logger.info("Sending prompt to chatgpt...")

            conversations = chatgpt_conversation(conversations)
            
            assistant_response = conversations[-1]['content']
            
            match = re.search(r'{(.*?)}', assistant_response, re.DOTALL)
            if match:
                json_content = "{" + match.group(1)+ "}"
                logger.info(f"json_content:{json_content}")
                
                assistant_response_dict = json.loads(json_content)

                facebook_post_text = assistant_response_dict["fb_caption"]
                instagram_post_text = assistant_response_dict["insta_caption"]

                instagram_post_text += insta_text_to_append

                response["facebook_caption"], response["instagram_caption"] = facebook_post_text, instagram_post_text
                logger.info("captions received successfully !")
                return response
            else:
                logger.error("No JSON content found.")
                raise GenerateVideoCaptionException()
        except Exception as error:
            logger.error(f"Error while getting chatgpt response: {error}")
            raise GenerateVideoCaptionException() 

    except Exception as error:
        logger.error(f"Error while generating video caption: {error}")
        raise GenerateVideoCaptionException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



@router.post("/publish_video", dependencies=[Depends(JWTBearer())])
async def publish_video(upload_video_id: int = Form(...),
                        user_id: int = Form(...)):
    try:
        logger.info("Initiating '/publish_video' API")
        db = SessionLocal()
        upload_video = db.query(UploadVideo).filter(UploadVideo.upload_video_id == upload_video_id, UploadVideo.is_deleted == 0).first()

        if not upload_video:
            logger.error(f"Video not found for the upload_video_id - {upload_video_id}")
            raise VideoNotFoundException()
        
        if upload_video.instagram == "1":
                company_social_media_mapping = db.query(CompanySocialMediaMapping).filter(CompanySocialMediaMapping.created_by == user_id, CompanySocialMediaMapping.social_media_id == 3, CompanySocialMediaMapping.islinked == 1).first()
                if not company_social_media_mapping:
                    logger.error("User not linked to instagram")
                    raise InstagramNotLinkedException()
                
                insta_account_id = company_social_media_mapping.insta_page_id
                insta_encrypted_user_access_token = company_social_media_mapping.user_access_token
                insta_user_access_token = decrypt_string(insta_encrypted_user_access_token)

        if upload_video.facebook == "1":
                company_social_media_mapping = db.query(CompanySocialMediaMapping).filter(CompanySocialMediaMapping.created_by == user_id, CompanySocialMediaMapping.social_media_id == 1, CompanySocialMediaMapping.islinked == 1).first()
                if not company_social_media_mapping:
                    logger.error("User not linked to facebook")
                    raise FacebookNotLinkedException()
                
                fb_page_id = company_social_media_mapping.fb_page_id
                fb_encrypted_page_access_token = company_social_media_mapping.page_access_token
                fb_page_access_token = decrypt_string(fb_encrypted_page_access_token)

        video_filename = upload_video.video_filename
        s3_key = f"video/{user_id}/{upload_video_id}/{video_filename}"
        s3_url = f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"

        if upload_video.instagram == "1":      
            logger.info("Instagram video upload started...")
            insta_caption = upload_video.insta_caption 

            user_tags = []

            user_tags_list = db.query(UserTags).filter(UserTags.tagged_video_id == upload_video_id, UserTags.is_deleted == 0).all()
            if user_tags_list:
                for user_tag in user_tags_list:
                    username = user_tag.username
                    user_tags.append({"username":username})

            insta_cover_url = upload_video.insta_cover_url
            cover_url = None
            if insta_cover_url:
                s3_key = f"video/{user_id}/{upload_video_id}/{insta_cover_url}"
                cover_url = f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"

            media_id = publish_video_to_instagram(insta_account_id, insta_user_access_token, s3_url, insta_caption, user_tags, cover_url)
            upload_video.instagram_video_id = media_id
            upload_video.status = 2
            db.commit()
            logger.info("Instagram video id updated to database")

        if upload_video.facebook == "1":
            logger.info("Facebook video upload started...")
            fb_caption = upload_video.fb_caption
            title = upload_video.title

            fb_video_id = publish_video_to_facebook(fb_caption, fb_page_access_token, fb_page_id, s3_url, title)

            upload_video.fb_video_id = fb_video_id
            upload_video.status = 2
            db.commit()
            logger.info("Facebook video id updated to database")

        logger.info("Video published successfully, Video status changed to done in database")
        return {"message": "Video published successfully"}
    
    except InvalidUsernameException as e:
        raise InvalidUsernameException(e.detail)
    
    except VideoNotFoundException:
        raise VideoNotFoundException()
    
    except FacebookNotLinkedException:
        raise FacebookNotLinkedException()
    
    except InstagramNotLinkedException:
        raise InstagramNotLinkedException()
    
    except FBVideoPublishException:
        raise FBVideoPublishException()

    except Exception as error:
        logger.error(f"Error while publishing to social media: {error}")
        raise VideoPublishException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


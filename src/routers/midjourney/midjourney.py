from fastapi import  Form, Depends, APIRouter
from fastapi.responses import StreamingResponse
from ... import functions
from ...database import SessionLocal
from ...schemas import Company, ImageGenerationMethod, ImageCount
from ... import logger_setup
from ..auth.auth_bearer import JWTBearer
from .mj_exceptions import CampaignExistsException, ChatgptException, MidjourneyException, \
    DiscordException, DiscordVersionException, CampaignGenerationException, CaptionGenerationException
from datetime import datetime
from sqlalchemy import func, or_
import json
import io
import time
import asyncio
import base64
import os
import re

router=APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


@router.post("/generate_campaign_contents_v2", dependencies= [Depends(JWTBearer())])
async def send_prompt_v2(
    company_id: int = Form(...), 
    campaign_id: int= Form(...),
    campaign_name: str = Form(...), 
    product_info: str = Form(...),
    optional_info: str = Form(None),
    ):
    
    try:
        logger.info("Initiating API call for /generate_campaign_contents_v2")
        logger.info(f"Generating campaign contents for company_id: {company_id}")
       
        conversations = []
        response = {}
        response["campaign_id"],response["campaign_name"], response["product_info"], response["optional_info"] = campaign_id,campaign_name, product_info, optional_info 

        # Get company name and description from database 
        logger.info("Reading company details from database")
        db = SessionLocal()
        company = db.query(Company).filter(Company.company_id == company_id).first() 
        user_id = company.created_by   
        company_name = company.name
        company_description = company.description

        if company_description == None:
            company_description = ""
        if optional_info == None:
            optional_info = ""
        if company_name == None:
            company_name = ""

        logger.info("Company details read successfully!")

        try:
            # Read the prompt template and replace with user input values
            logger.info("Reading prompt template!")
            with open("src/routers/midjourney/prompt_template.txt", 'r') as file: #
                file_content = file.read()
                prompt = file_content.replace("{company_name}", company_name)\
                                .replace("{company_description}", company_description)\
                                .replace("{product_info}", product_info)\
                                .replace("{optional_info}", optional_info)
            logger.info("Prompt template read successfully !")

        except Exception as error:
            logger.error(f"Error while reading the prompt template: {error}")
            raise error

        try:
            # Send prompt to chatgpt to get caption    
            conversations.append({'role': 'system', 'content': 'How may I help you?'})
            conversations.append({'role': 'user', 'content': prompt})
            logger.info("Sending prompt to chatgpt...")

            conversations = functions.chatgpt_conversation(conversations)
            logger.info("Received response from chatgpt.")
            assistant_response = conversations[-1]['content']

            match = re.search(r'{(.*?)}', assistant_response, re.DOTALL)
            if match:
                json_content = "{" + match.group(1)+ "}"
                logger.info(f"json_content:{json_content}")
                
                assistant_response_dict = json.loads(json_content)

                image_prompt = assistant_response_dict.get("image_prompt", "")
                tweet_text = assistant_response_dict.get("tweet_text", "")
                facebook_post_text = assistant_response_dict.get("facebook_post_text", "")
                instagram_post_text = assistant_response_dict.get("instagram_post_text", "")
                
                # Assigning values to response dictionary or any further processing
                response["midjourney_prompt"], response["tweet_caption"] = image_prompt, tweet_text
                response["facebook_caption"], response["instagram_caption"] = facebook_post_text, instagram_post_text
                logger.info("Prompts and captions received successfully !")
            else:
                logger.error("No JSON content found.")
                raise ChatgptException()

        except Exception as error:
            print(error)
            logger.error(f"Error while getting chatgpt response: {error}")
            raise ChatgptException()        
    
        try:
            # Fetch the method_flag value
            logger.info("Fetching image generation method from database")
            record = db.query(ImageGenerationMethod).filter(ImageGenerationMethod.method_flag == 1).first()
            
            if int(record.id) == 2:
                logger.info("Generating images using Midjourney...")
                # Send prompt to the midjourney to receive images
                image_prompt = image_prompt + " --turbo"
                functions.send_discord_prompt(image_prompt)
                new_image_count = ImageCount(
                    user_id = user_id,
                    mj_image_count = 4,
                    created_by = user_id,
                    created_on = func.now(),
                )
                db.add(new_image_count)
                db.commit()
                logger.info("MJ Image count added to database")
                logger.info('Prompt sent successfully!')    
                return response
            
            else:
                logger.info("Generating images using Dall-E...")
                prefix = f"{company_id}/{campaign_id}/"
                s3_obj_url = functions.dalle_image_generation(image_prompt, prefix)
                response["images"] = s3_obj_url
                logger.info(f"Image received from dalle successfully with url : {s3_obj_url}")
                
                return response
                
        except DiscordException:
            raise DiscordException()
        
        except DiscordVersionException:
            raise DiscordVersionException()
        
        except Exception as error:
            logger.error(f"Error while retrieving images from midjourney: {error}")
            raise MidjourneyException()

    except DiscordException:
        raise DiscordException()
    
    except DiscordVersionException:
        raise DiscordVersionException()
    
    except CampaignExistsException:
        raise CampaignExistsException()
    
    except ChatgptException:
        raise ChatgptException()
    
    except MidjourneyException:
        raise MidjourneyException()

    except Exception as error:
        logger.error(f"Error while generating contents for campaign: {error}")
        raise CampaignGenerationException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_completion_status", dependencies= [Depends(JWTBearer())])
async def get_completion_status(user_prompt, company_id, campaign_id):
    try:
        response = {}
        logger.info("Initiating API call for /get_completion_status")
        logger.info(f"Obtaining completion status for the prompt: {user_prompt}")
        prefix = f"{company_id}/{campaign_id}/"
        user_folder = f"{company_id}"
        folder_path = os.path.join("cache", user_folder)
        os.makedirs(folder_path, exist_ok=True)


        image_status = functions.get_image_status(user_prompt)
        response["image_status"] = image_status[0]

        if image_status[0] == '99.9%':
            # store images in s3                                              
            response["image_status"] = "99.9%"   
                                                   
            img_str = await functions.receive_discord_message(user_prompt)
            
            details=[]
            current_time_utc = datetime.now()
            timestamp = str(int(current_time_utc.timestamp()))
            
            saved_image_filenames = []  # List to store the filenames of the saved images

            for i, img in enumerate(img_str):
                # Resize image to 500x500
                img_resized = img.resize((1080, 1080))
                # Convert PIL image to base64-encoded string
                buffered = io.BytesIO()
                img_resized.save(buffered, format="JPEG")
                img_data = buffered.getvalue()
                img_str_encoded = base64.b64encode(buffered.getvalue()).decode("utf-8")
                sub_image_filename = f'sub_image_{i + 1}_{timestamp}.png'
                image_path = os.path.join(folder_path, sub_image_filename)

                # write images in cache
                with open(image_path, "wb") as f:
                    f.write(img_data)
                logger.info(f"File: {sub_image_filename} uploaded to cache successfully!")
                details.append({"name":sub_image_filename,"path":img_str_encoded})
                saved_image_filenames.append(sub_image_filename)
            
            response["image_url"]=details
            
            logger.info("Images received successfully!")
            logger.info("Initiating image upload process in S3...") 
           
            asyncio.create_task (functions.call_s3_image_upload(img_str, prefix,timestamp,company_id))            
            return response 
        
        else:
            return response

    
    except Exception as error:
        response = {}
        logger.error(f"Error while getting image completion status: {error}")
        response["image_status"] = "Error while receiving images from midjourney"
        return response
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
@router.post("/generate_caption", dependencies= [Depends(JWTBearer())])
async def caption_generation(
                            company_id: int = Form(...), 
                            campaign_id: int = Form(...),
                            campaign_name: str = Form(...), 
                            product_info: str = Form(...),
                            optional_info: str = Form(None)
                            ):
    try:
        logger.info("Initiating '/generate_caption' API")
        conversations = []
        response = {}
        if optional_info == None:
            optional_info = ""
        response["campaign_id"],response["campaign_name"], response["product_info"], response["optional_info"] = campaign_id,campaign_name, product_info, optional_info 
        # Get company name and description from database 
        db = SessionLocal()
        company = db.query(Company).filter(Company.company_id == company_id).first()    
        company_name = company.name
        company_description = company.description

        if company_description == None:
            company_description = ""
        if optional_info == None:
            optional_info = ""
        if company_name == None:
            company_name = ""

        try:
            # Read the prompt template and replace with user input values
            with open("src/routers/midjourney/prompt_template.txt", 'r') as file: #
                file_content = file.read()
                prompt = file_content.replace("{company_name}", company_name)\
                                .replace("{company_description}", company_description)\
                                .replace("{product_info}", product_info)\
                                .replace("{optional_info}", optional_info)
            logger.info("Prompt template read successfully !")

        except Exception as error:
            logger.error(f"Error while reading the prompt template: {error}")
            raise error

        try:
            # Send prompt to chatgpt to get caption    
            conversations.append({'role': 'system', 'content': 'How may I help you?'})
            conversations.append({'role': 'user', 'content': prompt})
            logger.info("Sending prompt to chatgpt...")

            conversations = functions.chatgpt_conversation(conversations)
            
            assistant_response = conversations[-1]['content']
            
            match = re.search(r'{(.*?)}', assistant_response, re.DOTALL)
            if match:
                json_content = "{" + match.group(1)+ "}"
                logger.info(f"json_content:{json_content}")
                
                assistant_response_dict = json.loads(json_content)

                tweet_text = assistant_response_dict["tweet_text"]
                facebook_post_text = assistant_response_dict["facebook_post_text"]
                instagram_post_text = assistant_response_dict["instagram_post_text"]

                response["tweet_caption"], response["facebook_caption"], response["instagram_caption"] = tweet_text, facebook_post_text, instagram_post_text
                logger.info("captions received successfully !")
                return response
            else:
                logger.error("No JSON content found.")
                raise ChatgptException()

        except Exception as error:
            print(error)
            logger.error(f"Error while getting chatgpt response: {error}")
            raise ChatgptException() 
    except ChatgptException:
        raise ChatgptException()
    except Exception as error:
        logger.error(f"Error while generating caption: {error}")
        raise CaptionGenerationException()

    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

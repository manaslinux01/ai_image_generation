from src.database import SessionLocal
from src.schemas import UserCredit, UserCreditTransaction, CreditTransactions, Campaign, Post, CreditUsed
from sqlalchemy import func, extract
from src.routers.campaign.campaign_exceptions import NoSubscriptionException, LowCreditAvailabilityException, \
    AvailableCreditsException, CaptureCreditException, CloneCampaignException, PostingException
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from src.routers.twitter.functions import post_tweet
from src.routers.instagram.functions import post_insta_image
from src.routers.facebook.functions import post_fb_image
from src.read_secrets import config
from datetime import timezone
from src import logger_setup
from datetime import datetime
import io

scheduler = AsyncIOScheduler()

bucket_name = config['aws_bucket_name']

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

def check_available_credits(user_id, credits_to_be_deducted):
    try:
        db = SessionLocal()
        credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
        if credit:
            current_credit = credit.current_credit if credit.current_credit else 0
            free_credit = credit.free_credit if credit.free_credit else 0
            old_credit = credit.old_credit if credit.old_credit else 0
            available_credits = current_credit + free_credit + old_credit
            if available_credits < credits_to_be_deducted:
                logger.error(f"User {user_id} does not have enough credits to perform the desired action")
                raise LowCreditAvailabilityException()           
        else:
            logger.error("User has not purchased any subscription")
            raise NoSubscriptionException()
        return True
        
    except NoSubscriptionException:        
        raise NoSubscriptionException()
    
    except LowCreditAvailabilityException:        
        raise LowCreditAvailabilityException()
    
    except Exception as error:
        logger.error(f"Error occurred while checking the available credits : {error}")
        raise AvailableCreditsException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def update_credit_transaction(user_id, free_credits_deduction, credit_transaction_deduction ):
    try:
        db = SessionLocal()
        today = datetime.now()
        current_date = today.date()
        current_month = today.month
        current_year = today.year
        # Update credit spent value in credit transactions table
        credit_transactions = db.query(CreditTransactions) \
                .filter(CreditTransactions.user_id == user_id, 
                        CreditTransactions.credit_is_valid == True,
                        ((extract('year', CreditTransactions.issued_date) == current_year) &
                        (extract('month', CreditTransactions.issued_date) == current_month)) | \
                        
                        ((extract('year', CreditTransactions.expiry_date) == current_year) &
                        (extract('month', CreditTransactions.expiry_date) == current_month)) & \

                        (CreditTransactions.expiry_date >= current_date))\
                .all()
        
        credit_transaction_deduction -= free_credits_deduction
        for transaction in credit_transactions:
            if credit_transaction_deduction <= 0:
                break
            remaining_credit = transaction.credit_value - transaction.credit_spent 
            if remaining_credit >= credit_transaction_deduction: 
                transaction.credit_spent += credit_transaction_deduction 
                credit_transaction_deduction = 0  
            else:
                transaction.credit_spent = transaction.credit_value  
                credit_transaction_deduction -= remaining_credit 

        # Commit changes after all credit transactions have been processed
        db.commit()

        logger.info("Credit spent is updated successfully in credit transaction table")

    except Exception as error:
        logger.error(f"Error while updating credits and transactions in database: {error}")
        raise CaptureCreditException()
    
    finally:
        db.close() 
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
def add_new_credit_transaction(user_id, credit_id, campaign_id):
    try:
        db = SessionLocal()
        new_credit = UserCreditTransaction(
                    user_id = user_id,
                    credit_id = credit_id,
                    campaign_id = campaign_id,
                    creditused_date = func.now()
                ) 
        db.add(new_credit)
        db.commit() 
        logger.info("User Credit transaction updated successfully in database")
    
    except Exception as error:
        logger.error(f"Error while updating credits and transactions in database: {error}")
        raise CaptureCreditException()
    
    finally:
        db.close() 
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def add_credit_used(user_id, credit_used):
    try:
        logger.info("Initiating add_credit_used function")
        db = SessionLocal()
        credit_used_record = db.query(CreditUsed).filter(CreditUsed.user_id == user_id).first()
        if credit_used_record:
            credit_used +=  credit_used_record.credit_used
            db.query(CreditUsed).filter(CreditUsed.user_id == user_id).update({
                "credit_used": credit_used,
                "modified_by": user_id,
                "modified_date": func.now()
                })
            db.commit()
            logger.info("credit used record updated successfully")
        else:
            new_credit_used = CreditUsed(
                user_id = user_id,
                credit_used = credit_used,
                created_by = user_id,
                created_date = func.now()
            )
            db.add(new_credit_used)
            db.commit()
            logger.info("credit used record created successfully")
    except Exception as error:
        logger.error(f"Error while updating credit used in database: {error}")
        raise CaptureCreditException()
    
    finally:
        db.close() 
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
    

def capture_credit_transaction(user_id, campaign_id, credits_to_be_deducted):
    try:
        logger.info("Initiating credit value deduction...")
        db = SessionLocal()
        user_credit_deduction = credits_to_be_deducted
        credit_transaction_deduction = credits_to_be_deducted
        free_credit_flag = False
        free_credits_deduction = 0


        credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
        if credit:
            free_credits = credit.free_credit
            current_credits =  credit.current_credit
            old_credits = credit.old_credit
            if free_credits < user_credit_deduction:  #4<=5 okay,5<=5 not okay
                user_credit_deduction = user_credit_deduction - free_credits
                free_credits_deduction = free_credits
                free_credits = 0
                logger.info("Deducting from free credits...")
                if old_credits < user_credit_deduction:
                    user_credit_deduction = user_credit_deduction - old_credits
                    old_credits = 0
                    current_credits = current_credits - user_credit_deduction
                    logger.info("Deducting from old and current credits...")
                else:
                    old_credits = old_credits - user_credit_deduction
                    logger.info("Deducting from old credits...")
            else:
                free_credit_flag = True
                free_credits = free_credits - user_credit_deduction
                logger.info("Deducting from free credits alone...")
                
            db.query(UserCredit).filter(UserCredit.user_id == user_id).update({
                "current_credit" : current_credits,
                "free_credit": free_credits,
                "old_credit": old_credits 
            })
            logger.info("Current, Free and Old credits are updated successfully!")
            db.commit()
            if free_credit_flag == False:
                update_credit_transaction(user_id, free_credits_deduction, credit_transaction_deduction)
            
            add_new_credit_transaction(user_id, credit.credit_id, campaign_id)
            add_credit_used(user_id, credits_to_be_deducted)
    except Exception as error:
        logger.error(f"Error while updating credits and transactions in database: {error}")
        raise CaptureCreditException()
    
    finally:
        db.close() 
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
def generate_unique_name(original_name, company_id): 
    try:
        db = SessionLocal()
        
        # Find the maximum copy number for the original name
        max_copy_number = db.query(func.max(Campaign.name)) \
                            .filter(Campaign.name.like(f"{original_name}-copy%"),
                                    Campaign.company_id == company_id,
                                    Campaign.is_deleted == False) \
                            .first()[0]

        # If no similar names found, start with copy (1)
        if not max_copy_number:
            return f"{original_name}-copy(1)"

        # Extract the copy number and increment it for the new name
        copy_number = int(max_copy_number.split("-copy(")[-1].rstrip(")")) + 1
        logger.info("Generated new campaign name for cloned campaign")
        return f"{original_name}-copy({copy_number})"

    except Exception as error:
        logger.error(f"Error while generating campaign name: {error}")
        raise CloneCampaignException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



def update_campaign_status(user_id, campaign_id):
    try:
        db = SessionLocal()
        
        posts = db.query(Post).filter(Post.campaign_id == campaign_id,
                                      Post.is_deleted == False).all()
        
        any_post_with_status_2_scheduled = any(int(post.status) == 2 for post in posts)
        all_posts_successful = all(int(post.status) == 3 for post in posts)
        any_post_with_status_4 = any(int(post.status) == 4 for post in posts)
        any_post_with_status_6 = any(int(post.status) == 6 for post in posts)
          
        campaign = db.query(Campaign).filter(Campaign.campaign_id == campaign_id).first()

        if any_post_with_status_2_scheduled:
            campaign.status = 4
            campaign.modified_by = user_id
            campaign.modified_date = func.now()
            logger.info("Updating campaign status to 'ongoing'...")
        elif any_post_with_status_4 or all_posts_successful or any_post_with_status_6:
            campaign.status = 5
            campaign.modified_by = user_id
            campaign.modified_date = func.now()
            logger.info("Updating campaign status to 'done'...")

        db.commit()
        logger.info(f"Campaign status updated successfully for campaign id: {campaign_id}")
    
    except Exception as error:
        logger.error(f"Error while updating campaign status for campaign id-{campaign_id}: {error}")
        raise PostingException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



def post_scheduled_job(company_id, post_id, social_media_id, user_id, campaign_id, caption, image_url):
    try:
        db = SessionLocal()
        logger.info(f"Scheduled job started for post_id: {post_id}")
        try:
            if social_media_id == 1:
                # Call the post_fb_image function with the required parameters
                post_fb_image(company_id,post_id,social_media_id, user_id,campaign_id, caption, image_url)
            elif social_media_id == 2:
                # Call the post_tweet function with the required parameters
                post_tweet(company_id, post_id, social_media_id, user_id, campaign_id, caption, image_url)
            elif social_media_id == 3:
                post_insta_image(company_id,post_id,social_media_id, user_id,campaign_id, caption, image_url)

        except Exception as error:
            logger.error(f"Error while posting the scheduled job for post_id {post_id}: {error}")
            post = db.query(Post).filter(Post.post_id == post_id).first()
            post.status = 4
            logger.info(f"Post status updated in database for post_id: {post.post_id}")
            
            credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
            if credit:
                if credit.current_credit is None:
                    # Add to free credit
                    credit.free_credit += 1
                else:
                    # Add to current credit
                    credit.current_credit += 1
            db.commit()
            logger.info("Credit added to user for failed scheduled posts")
            
            credit_used = db.query(CreditUsed).filter(CreditUsed.user_id == user_id).first()
            if credit_used:
                credit_used.credit_used -= 1
            db.commit() 
            logger.info("Refunded credits deducted from credit used table")
        update_campaign_status(user_id, campaign_id)
        logger.info(f"Scheduled job completed for post_id: {post_id}")
        
    except Exception as error:
        logger.error(f"Error in posting scheduled job for post_id {post_id}: {error}")
        raise PostingException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        



def schedule_post_for_social_media(post_id, company_id, campaign_id, user_id):
    try:
        db = SessionLocal()
        post = db.query(Post).filter(Post.post_id == post_id, Post.is_deleted == False, Post.status == 1).first()
        scheduled_time_utc = datetime.strptime(post.scheduled_time, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        job_id = f"post_{post.post_id}_job"
        image_url = f"https://{bucket_name}.s3.amazonaws.com/{company_id}/{campaign_id}/{post.image_filename}"
        scheduler.add_job(
            post_scheduled_job,
            trigger='date',
            run_date=scheduled_time_utc,
            args=[company_id, post.post_id, post.social_media_id, user_id, campaign_id, post.caption, image_url],
            id=job_id,
            misfire_grace_time=60
        )
        post.job_id = job_id
        post.status = 2
        db.commit()
    except Exception as error:
        logger.error(f"Error while scheduling post for post_id - {post_id} : {error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


     
def process_facebook_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count):
    try:
        db = SessionLocal()
        post = db.query(Post).filter(Post.post_id == post_id, Post.is_deleted == False, Post.status == 1).first()
        
        facebook_caption = post.caption
        facebook_image_filename = post.image_filename
        social_media_id = post.social_media_id
        facebook_image_url = f"https://{bucket_name}.s3.amazonaws.com/{company_id}/{campaign_id}/{facebook_image_filename}"
        try:
            post_fb_image(company_id,post_id,social_media_id, user_id,campaign_id, facebook_caption, facebook_image_url)
            successfully_posted_count += 1
        except Exception as error:
            logger.error(f"Error while posting in facebook for post_id {post.post_id}: {error}")
            failed_post_count += 1
            # Update the Post object with the error information
            post.status = 4
            db.commit()
            logger.info(f"status updated to database for post_id: {post.post_id}")
        return successfully_posted_count, failed_post_count
    except Exception as error:
        logger.error(f"Error while posting in facebook:{error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()



def process_twitter_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count):
    try:
        db = SessionLocal()
        post = db.query(Post).filter(Post.post_id == post_id, Post.is_deleted == False, Post.status == 1).first()
        
        tweet_caption = post.caption
        tweet_image_filename = post.image_filename
        social_media_id = post.social_media_id
        tweet_image_url = f"https://{bucket_name}.s3.amazonaws.com/{company_id}/{campaign_id}/{tweet_image_filename}"
        try:
            post_tweet(company_id, post.post_id, social_media_id, user_id, campaign_id, tweet_caption, tweet_image_url)
            successfully_posted_count += 1
        except Exception as error:
            logger.error(f"Error while posting tweet for post_id {post.post_id}: {error}")
            failed_post_count += 1
            # Update the Post object with the error information
            post.status = 4
            db.commit()
            logger.info(f"status updated to database for post_id: {post.post_id}")
        return successfully_posted_count, failed_post_count
    except Exception as error:
        logger.error(f"Error while posting tweet in twitter:{error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

def process_instagram_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count):
    try:
        db = SessionLocal()
        post = db.query(Post).filter(Post.post_id == post_id, Post.is_deleted == False, Post.status == 1).first()
        
        instagram_caption = post.caption
        instagram_image_filename = post.image_filename
        social_media_id = post.social_media_id
        instagram_image_url = f"https://{bucket_name}.s3.amazonaws.com/{company_id}/{campaign_id}/{instagram_image_filename}"
        try:
            post_insta_image(company_id,post_id,social_media_id, user_id,campaign_id, instagram_caption, instagram_image_url)
            successfully_posted_count += 1
        except Exception as error:
            logger.error(f"Error while posting in instagram for post_id {post.post_id}: {error}")
            failed_post_count += 1
            # Update the Post object with the error information
            post.status = 4
            db.commit()
            logger.info(f"status updated to database for post_id: {post.post_id}")
        return successfully_posted_count, failed_post_count
    except Exception as error:
        logger.error(f"Error while posting in instagram:{error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


def process_posts(
                user_id,
                company_id, 
                campaign_id,
                post_list, 
                successfully_posted_count,
                failed_post_count,
                fb_and_insta_count):
    try:
        db = SessionLocal()
        for post in post_list:
            post_id = post.post_id
            logger.info(f"processing post for post_id : {post_id}")
            post = db.query(Post).filter(Post.post_id == post_id, Post.is_deleted == False, Post.status == 1).first()
            if post:
                if post.scheduled_time:
                    logger.info("Scheduled post")
                    schedule_post_for_social_media(post_id, company_id, campaign_id, user_id)
                    logger.info(f"Post id - {post_id} scheduled successfully")
                else:
                    if post.social_media_id == 1:
                        logger.info("Facebook immediate post")
                        successfully_posted_count, failed_post_count = process_facebook_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count)
                    elif post.social_media_id == 2:
                        logger.info("Twitter immediate post")
                        successfully_posted_count, failed_post_count = process_twitter_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count)
                    elif post.social_media_id == 3:
                        logger.info("Instagram immediate post")
                        successfully_posted_count, failed_post_count = process_instagram_post(post_id, company_id, campaign_id, user_id, successfully_posted_count, failed_post_count)
            else:
                logger.error(f" Could not fetch details for post id - {post_id} from database")
                failed_post_count += 1
        logger.info("successfully returned the counts")
        return successfully_posted_count, failed_post_count, fb_and_insta_count
    except Exception as error:
        print(error)
        logger.error(f"Error while processing posts in twitter: {error}")
        raise PostingException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
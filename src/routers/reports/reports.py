from fastapi import APIRouter, Depends, Query, Form
from fastapi_pagination import Page, add_pagination
from src.schemas import User, Company, Campaign, CreditUsed, ImageCount, ReferralCodes,\
    ReferralCodeUsersMapping, Orders, PlanType
from src.routers.auth.auth_bearer import JWTBearer
from src.database import SessionLocal
from sqlalchemy import func, cast, Date, extract, desc
from src.routers.reports.report_exceptions import TotalUserCountException, TotalCampaignCountException, RecentUsersException, \
    TodayUsersException, AllUsersException, MonthWiseUserCountException, UserWiseCampaignCountException, \
    DateWiseCampaignCountException, DateWiseUserCountException, TotalCreditUsedCountException, GetTotalMJCountException,\
    GetTotalUploadCountException, GetDateWiseImageCountException,  GetUserWiseImageCountException, GetInfluencerReferralCodeListException
from src import logger_setup
from datetime import datetime,timedelta, timezone
import io
import math


logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

router=APIRouter()
add_pagination(router)

no_data_message = "There was no data found for the visual"
three_months_ago = datetime.now() - timedelta(days=3*30)


@router.get("/get_total_user_count", dependencies = [Depends(JWTBearer())])
def get_total_user_count():
    try:
        logger.info("Initiating API call for /get_total_user_count")
        db=SessionLocal()
        total_user_count = db.query(User).filter(User.is_deleted == 0).count()
        logger.info("Total user count retrieved successfully!")
        return {"total_user_count": total_user_count}
    
    except Exception as error:
        logger.error(f"Error while retrieving total users count:{error}")    
        raise TotalUserCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()  


@router.get("/get_total_campaign_count", dependencies = [Depends(JWTBearer())])
def get_total_campaign_count():
    try:
        logger.info("Initiating API call for /get_total_campaign_count")
        db=SessionLocal()
        total_campaign_count = db.query(Campaign).filter(Campaign.is_deleted == 0).count()
        logger.info("Total campaign count retrieved successfully!")
        return {"total_campaign_count": total_campaign_count}
    
    except Exception as error:
        logger.error(f"Error while retrieving total campaign count:{error}")    
        raise TotalCampaignCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()  


@router.get("/get_total_credit_used_count", dependencies = [Depends(JWTBearer())])
def get_total_credit_used_count():
    try:
        logger.info("Initiating API call for '/get_total_credit_used_count'")
        db = SessionLocal()
        # Calculating the sum of the credit_used field
        total_credit_used_count = db.query(func.sum(CreditUsed.credit_used)).scalar()
        logger.info("Total credit used count retrieved successfully!")
        return{"total_credit_user_count": total_credit_used_count}
    
    except Exception as error:
        logger.error(f"Error while retrieving total credit used count:{error}")    
        raise TotalCreditUsedCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close() 

@router.get("/get_recent_registered_user_details", dependencies = [Depends(JWTBearer())])
def get_recent_registered_user_details(page_no: int = Query(1, gt=0), page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating API call for /get_recent_registered_user_details")
        db=SessionLocal()
        
        recent_user_details = []
        current_date = datetime.now()
        week_before = current_date - timedelta(days=6)
        user_details = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(User.created_date >= week_before).order_by(desc(User.created_date)) \
                        .limit(page_size).offset((page_no - 1) * page_size) \
                        .all()
        
        total_count = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(User.created_date >= week_before).count()
        
        if total_count > 0 :
            required_pages = math.ceil(total_count/page_size)
            if user_details:
                for user in user_details:
                    user_details = {
                        "company_name": user.name,
                        "email": user.email,
                        "registered_date": user.created_date.date().strftime('%d-%m-%Y')
                    }
                    recent_user_details.append(user_details)
                logger.info("Details of users registered in last 7 days retrieved successfully!")
            
        else:
            required_pages = 0
            logger.info("No users registered in last 7 days!")   
        
        return Page(items = recent_user_details, total = total_count, page = page_no, size = page_size, pages = required_pages)
    
    except Exception as error:
        logger.error(f"Error while retrieving recent user details:{error}")    
        raise RecentUsersException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_today_registered_user_details", dependencies = [Depends(JWTBearer())])
def get_today_registered_user_details(page_no: int = Query(1, gt=0), page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating API call for /get_today_registered_user_details")
        db=SessionLocal()
        
        today_user_details = []
        current_date = datetime.now().date()
        user_details = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(cast(User.created_date, Date) == current_date).order_by(desc(User.created_date)) \
                        .limit(page_size).offset((page_no - 1) * page_size) \
                        .all()
        
        total_count = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(cast(User.created_date, Date) == current_date).count()
        
        if total_count > 0 :
            required_pages = math.ceil(total_count/page_size)
            if user_details:
                for user in user_details:
                    user_details = {
                        "company_name": user.name,
                        "email": user.email,
                        "registered_date": user.created_date.date().strftime('%d-%m-%Y')
                    }
                    today_user_details.append(user_details)

                logger.info("Details of users registered today retrieved successfully!")
        
        else:
            required_pages = 0
            logger.info("No users registered today!")   
        
        return Page(items = today_user_details, total = total_count, page = page_no, size = page_size, pages = required_pages)
    
    except Exception as error:
        logger.error(f"Error while retrieving today's user details:{error}")    
        raise TodayUsersException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_all_user_details", dependencies = [Depends(JWTBearer())])
def get_all_user_details(page_no: int = Query(1, gt=0), page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating API call for /get_all_user_details")
        db=SessionLocal()
        
        all_user_details = []
        total_count = 0
        user_details = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(User.is_deleted == 0) \
                        .order_by(desc(User.user_id)).limit(page_size).offset((page_no - 1) * page_size).all()
        
        total_count = db.query(Company.name, User.email, User.created_date) \
                        .join(Company, User.company_id == Company.company_id) \
                        .filter(User.is_deleted == 0).count()
        
        if total_count > 0 :
            required_pages = math.ceil(total_count/page_size)
            if user_details:
                for user in user_details:
                    user_details = {
                        "company_name": user.name,
                        "email": user.email,
                        "registered_month": f"{user.created_date.strftime('%b')}-{user.created_date.year}",
                        "registered_date": user.created_date.date().strftime('%d-%m-%Y')
                    }
                    all_user_details.append(user_details)

                logger.info("Details of all registered users retrieved successfully!")
        else:
            required_pages = 0
            logger.info("No users registered so far!")    
        
        return Page(items= all_user_details, total=total_count, page=page_no, size=page_size, pages=required_pages)
    
    except Exception as error:
        logger.error(f"Error while retrieving details of all registered users:{error}")    
        raise AllUsersException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_month_wise_user_count", dependencies = [Depends(JWTBearer())])
def get_month_wise_user_count():
    try:
        logger.info("Initiating API call for /get_month_wise_user_count")
        db=SessionLocal()
        
        user_results = (db.query(
                                extract('year', User.created_date).label('year'),
                                extract('month', User.created_date).label('month'),
                                func.count(User.user_id).label('user_count')
                            )
                            .filter(User.is_deleted == 0)
                            .group_by(extract('year', User.created_date), extract('month', User.created_date))
                            .order_by(User.created_date)
                            .all()
                        )
        
        if user_results:
            month_wise_user_count = {}

            for result in user_results:
                month_wise_user_count[f"{result.year}-{result.month}"] = result.user_count

            logger.info("Month wise user count retrieved successfully!")
            return month_wise_user_count

        else:
            logger.info("No data found for month-wise users calculation!")
            return {"message": no_data_message}
    
    except Exception as error:
        logger.error(f"Error while retrieving current month user details:{error}")    
        raise MonthWiseUserCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_user_wise_campaign_count", dependencies = [Depends(JWTBearer())])
def get_user_wise_campaign_count():
    try:
        logger.info("Initiating API call for /get_user_wise_campaign_count")
        db=SessionLocal()

        campaign_result = (db.query(
                                User.email,
                                func.count(Campaign.campaign_id).label('campaign_count')
                                ) 
                                .join(Campaign, User.user_id == Campaign.created_by) 
                                .filter(User.is_deleted == 0, Campaign.is_deleted == 0)
                                .group_by(User.user_id)
                                .order_by(desc(func.count(Campaign.campaign_id)))
                                .all()
                            )
        
        if campaign_result:
            user_wise_campaign_count = {}
            for result in campaign_result:
                user_wise_campaign_count[result.email] = result.campaign_count

            logger.info("User wise campaign count retrieved successfully!")
            return user_wise_campaign_count

        else:
            logger.info("No data found for user-wise campaign calculation!")
            return {"message": no_data_message}
    
    except Exception as error:
        logger.error(f"Error while retrieving user wise campaign count:{error}")    
        raise UserWiseCampaignCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_date_wise_campaign_count", dependencies = [Depends(JWTBearer())])
def get_date_wise_campaign_count():
    try:
        logger.info("Initiating API call for /get_date_wise_campaign_count")
        db=SessionLocal()

        campaign_results = (db.query(
                                func.date(Campaign.created_date).label('campaign_date'),
                                func.count(Campaign.campaign_id).label('campaign_count')
                                )
                                .filter(
                                    Campaign.is_deleted == 0,
                                    Campaign.created_date >= three_months_ago
                                )
                                .group_by(func.date(Campaign.created_date))
                                .order_by(Campaign.created_date)
                                .all()
                            )
        
        if campaign_results:
            date_wise_campaign_count = {}
            for result in campaign_results:
                campaign_date = result.campaign_date.strftime('%d-%m-%Y')
                date_wise_campaign_count[campaign_date] = result.campaign_count

            logger.info("Date wise campaign count retrieved successfully!")
            return date_wise_campaign_count

        else:
            logger.info("No data found for date-wise campaign calculation!")
            return {"message": no_data_message}
    
    except Exception as error:
        logger.error(f"Error while retrieving date wise campaign count:{error}")    
        raise DateWiseCampaignCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.get("/get_date_wise_user_count", dependencies = [Depends(JWTBearer())])
def get_date_wise_user_count():
    try:
        logger.info("Initiating API call for /get_date_wise_user_count")
        db=SessionLocal()

        user_results = (db.query(
                                func.date(User.created_date).label('registered_date'),
                                func.count(User.user_id).label('user_count')
                                )
                                .filter(
                                    User.is_deleted == 0,
                                    User.created_date >= three_months_ago
                                )
                                .group_by(func.date(User.created_date))
                                .order_by(User.created_date)
                                .all()
                            )
        
        if user_results:
            date_wise_user_count = {}
            for result in user_results:
                registered_date = result.registered_date.strftime('%d-%m-%Y')
                date_wise_user_count[registered_date] = result.user_count

            logger.info("Date wise user count retrieved successfully!")
            return date_wise_user_count

        else:
            logger.info("No data found for date-wise user calculation!")
            return {"message": no_data_message}
    
    except Exception as error:
        logger.error(f"Error while retrieving date wise user count:{error}")    
        raise DateWiseUserCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        


@router.get("/get_total_mj_image_count", dependencies = [Depends(JWTBearer())])
async def total_mj_image_count():
    try:
        logger.info("Initiating 'get_total_mj_image_count' API")
        db = SessionLocal()
        total_mj_image_count = db.query(func.sum(ImageCount.mj_image_count)).scalar()
        logger.info("Retrieved total mj image generation count from database")
        return {"total_mj_image_count": total_mj_image_count}
    
    except Exception as error:
        logger.error(f"Error while getting mj total image count: {error}")
        raise GetTotalMJCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        

@router.get("/get_total_upload_image_count", dependencies = [Depends(JWTBearer())])
async def total_upload_image_count():
    try:
        logger.info("Initiating '/get_total_upload_image_count' API")
        db = SessionLocal()
        total_user_upload_image_count = db.query(func.sum(ImageCount.upload_image_count)).scalar()
        logger.info("Retrieved total upload image count from database")
        return {"total_user_upload_image_count": total_user_upload_image_count}
    
    except Exception as error:
        logger.error(f"Error while getting total upload image count: {error}")
        raise GetTotalUploadCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
        
@router.get("/get_date_wise_image_count", dependencies = [Depends(JWTBearer())])
async def date_wise_image_count():
    try:
        db = SessionLocal()
        # Query to get date-wise mj_image_count and upload_image_count
        result = db.query(
            func.date(ImageCount.created_on).label('date'),
            func.ifnull(func.sum(ImageCount.mj_image_count), 0).label('total_mj_image_count'),
            func.ifnull(func.sum(ImageCount.upload_image_count), 0).label('total_upload_image_count'),
        ).group_by(
            func.date(ImageCount.created_on)
        ).all()
        
        # Format result as a list of dictionaries
        response = [
            {
                "date": record.date,
                "total_mj_image_count": record.total_mj_image_count,
                "total_upload_image_count": record.total_upload_image_count
            }
            for record in result
        ]
        
        return {"date_wise_image_count": response}
    
    except Exception as error:
        logger.error(f"Error while getting date wise image count: {error}")
        raise GetDateWiseImageCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

@router.get("/get_user_wise_image_count", dependencies = [Depends(JWTBearer())])
async def user_wise_image_count():
    try:
        db = SessionLocal()
        # Query to get user-wise mj_image_count, upload_image_count, and email

        result = db.query(
            ImageCount.user_id,
            func.ifnull(func.sum(ImageCount.mj_image_count), 0).label('total_mj_image_count'),
            func.ifnull(func.sum(ImageCount.upload_image_count), 0).label('total_upload_image_count'),
            User.email
        ).join(
            User, User.user_id == ImageCount.user_id
        ).group_by(
            ImageCount.user_id, User.email
        ).all()
        
        # Format result as a list of dictionaries
        response = [
            {
                "email": record.email,
                "total_mj_image_count": record.total_mj_image_count,
                "total_upload_image_count": record.total_upload_image_count
            }
            for record in result
        ]
        return {"user_wise_image_count": response}
    
    except Exception as error:
        logger.error(f"Error while getting user wise image count: {error}")
        raise GetUserWiseImageCountException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        

@router.post("/get_influencer_referral_code_list", dependencies = [Depends(JWTBearer())])
async def influencer_referral_code_list(user_id: int = Form(...),
                                        page: int = Query(1, ge=1),
                                        page_size: int = Query(10, ge=1, le=100)):
    try:
        logger.info("Initiating '/get_influencer_referral_code_list' API")
        db = SessionLocal()
        referral_code_list = []
        current_time = datetime.now() 
        # Calculate offset
        offset = (page - 1) * page_size
        
        # Query total count
        total_count = db.query(ReferralCodes).filter(ReferralCodes.referral_user_id == user_id).count()
        from sqlalchemy import desc

        referral_codes = db.query(ReferralCodes).filter(ReferralCodes.referral_user_id == user_id).order_by(desc(ReferralCodes.referral_code_id)).offset(offset).limit(page_size).all()

        if referral_codes:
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
                referral_code_list.append({
                    "referral_code_id" : referral_code_id,
                    "referral_code": single_referral_code.referral_code,
                    "issued_date": single_referral_code.issued_date,
                    "expiration_date": single_referral_code.expiration_date,
                    "credits_awarded_on_sign_up": single_referral_code.credits_awarded,
                    "is_active": is_active,
                    "no_of_users_on_boarded": no_of_users_on_boarded,
                    "users_list": users_list,
                    "revenue_for_referral_code_users": revenue
                })
        
        logger.info("Influencer referral code list retrieved successfully")
        return {
            "referral_code_list": referral_code_list,
            "total_count": total_count,
            "page": page,
            "page_size": page_size
        }
    except Exception as error:
        logger.error(f"Error while getting influencer referral code list: {error}")
        raise GetInfluencerReferralCodeListException()
    
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
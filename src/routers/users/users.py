from src.schemas import User
from fastapi import APIRouter, Form, Depends
from src.routers.auth.auth_bearer import JWTBearer
from src.database import SessionLocal
from sqlalchemy import func
from src. routers.users.usersexceptions import UserCountException
from src import logger_setup
from datetime import datetime,timedelta
import io


date_format = '%Y-%m-%d'

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

router=APIRouter()

def parse_date(date_str):
    try:
        # Try parsing with the first format
        return datetime.strptime(date_str, '%Y-%m-%d')
    except ValueError:
        try:
            # Try parsing with the second format
            return datetime.strptime(date_str, '%d-%m-%Y')
        except ValueError:
            # If both formats fail, raise an exception or handle the error accordingly
            raise ValueError("Invalid date format")
        

@router.get("/user_count", dependencies= [Depends(JWTBearer())])
async def count_of_user():
    try:
        db=SessionLocal()
        user_sign_up_count=db.query(User).count()    
        return {
                "total_sign_up_users":user_sign_up_count,
            }
    except Exception as error:
        logger.error(f"Error while retrieving count of users from database:{error}")    
        raise UserCountException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()  

    
@router.post("/user_count_on_time_range", dependencies= [Depends(JWTBearer())])
async def time_range_user_count(
    start_date:str =Form(...),
    end_date:str = Form(...)
    ):
    try:        
        start_date = parse_date(start_date)
        end_date = parse_date(end_date) + timedelta(days=1)  # Include end date
        
        # Initialize dictionary to store date-wise counts
        datewise_counts = {}
        db = SessionLocal()
        
        # Get the total user count for the given time range
        users_count = db.query(User).filter(User.created_date >= start_date, User.created_date <= end_date).count()
        
        # Get date-wise user counts
        sign_ups_datewise = db.query(func.date(User.created_date).label('date'), func.count().label('count')) \
            .filter(User.created_date >= start_date, User.created_date <= end_date) \
            .group_by(func.date(User.created_date)).all()
            
        # Populate datewise_counts dictionary
        for date_obj, count in sign_ups_datewise:
            date_str = date_obj.strftime(date_format)
            datewise_counts[date_str] = {"sign_up_user_count": count}
            
        # Fill in missing dates with zero sign-ups
        for single_date in (start_date + timedelta(n) for n in range(int((end_date - start_date).days))):
            date_str = single_date.strftime(date_format)
            if date_str not in datewise_counts:
                datewise_counts[date_str] = {"sign_up_user_count": 0}
        datewise_counts["total_sign_up_user_count"]=users_count     
        return datewise_counts
    except Exception as error:
        logger.error(f"Error in retrieving count of users from database: {error}")        
        raise UserCountException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
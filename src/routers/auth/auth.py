from fastapi import  Form, APIRouter, Depends,  Response, Request, HTTPException
from sqlalchemy.sql import func
from ... import schemas
from ... import database
from ... import functions
from ... import logger_setup
from .auth_bearer import JWTBearer
from .authexceptions import LoginException, UserTakenException, SignUpException, EmailIncorrectException, \
PasswordIncorrectException, PasswordInvalidException, PasswordResetException, InvalidUserException, \
PasswordInvalidException, SendPasswordResetLinkException, GetRemainingCreditException, CreditRenewalSchedulerException,\
CreditUpdateSchedulerException, SendOTPException,  OTPExpiredException, ReferralCodeExpiredException, OldPasswordIncorrectException,\
ReferralCodeExpiredException, ReferralCodeInvalidException
from src.routers.auth.auth_functions import user_credit_availability, update_old_and_current_credit_value, \
    credit_renewal_for_next_month_yearly_plan, send_otp_mail, sign_up_process
from src.routers.campaign.campaign_functions import scheduler
import bcrypt
from datetime import timedelta, timezone
from pydantic import EmailStr
from src.cryptography import encrypt_string
from src.read_secrets import config
from datetime import datetime
import io
import re
from random import randint
import pytz

router=APIRouter()
logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


url_scheme =  config["url_scheme"]
application_hostname = config["application_hostname"]

def is_valid_password(password):
    # Check for at least one uppercase letter, one special character, one number,
    # length greater than or equal to 8, and length less than 64
    regex = r"^(?=.*[A-Z])(?=.*\d)(?=.*[^a-zA-Z0-9]).{8,63}$"
    
    return re.match(regex, password) is not None



@router.post("/signup/")
async def signup(
    id:int = Form(...),
    otp:int = Form(...)
):
    try:
        logger.info("Initiating API call for /signup/")
        db = database.SessionLocal()
        email_validation = db.query(schemas.EmailValidation).filter_by(email_validation_id = id).first()
        if email_validation.otp == otp:
            current_time = datetime.now(pytz.utc)
            creation_time_plus_30_minutes = email_validation.created_date + timedelta(minutes=30)
            creation_time_plus_30_minutes = creation_time_plus_30_minutes.replace(tzinfo=pytz.utc)
            if current_time <= creation_time_plus_30_minutes:
                sign_up_process(email_validation.email, email_validation.password, email_validation.company_name, email_validation.username, email_validation.referral_code)
                logger.info("Sign up process completed successfully!")
                return {"message": "User signed up successfully"}
            else:
                logger.error("Link Expired")
                raise OTPExpiredException()
        else:
            logger.error("Link Expired")
            raise OTPExpiredException()
            
    except UserTakenException:
        raise UserTakenException()
    except OTPExpiredException:
        raise OTPExpiredException()
    except Exception as error:
        print(error)
        logger.error(f"Error while trying to Signup: {error}")        
        raise SignUpException()
    finally:        
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()

    
    
@router.post("/login/")
async def login_for_access_token(
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
):
    try:
        logger.info("Initiating API call for /login/")
        db = database.SessionLocal()
        logger.info(f"Logging in the user: {email}")

        user = db.query(schemas.User).filter(schemas.User.email == email).first()
        
        if not user:
            logger.error("Error: There is no account associated with this email!")
            raise EmailIncorrectException() 
        password_byte_enc = password.encode('utf-8')
        
        hashed_password_str = user.password
        hashed_password_bytes = hashed_password_str.encode('utf-8')
        
        if not bcrypt.checkpw(password = password_byte_enc , hashed_password = hashed_password_bytes):
            logger.error("Error: User entered an incorrect password!")
            raise PasswordIncorrectException()
        
        user_id = user.user_id
        user_role_mapping = db.query(schemas.UserRoleMapping).filter(schemas.UserRoleMapping.user_id == user_id).first()
        role_id = user_role_mapping.role_id
        logger.info("Role Id retrieved successfully")
              
        access_token_expires = timedelta(minutes=functions.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = functions.create_access_token({"sub": user.email}, expires_delta=access_token_expires)
        credit_availability = user_credit_availability(user_id)

        logger.info("User logged in successfully!")
        return {
                "message": "Login Successful", 
                "access_token": access_token, 
                "token_type": "bearer",
                "user id":user.user_id,
                "company_id":user.company_id,
                "role_id":role_id,
                "credits_available":credit_availability
            }
    
    except EmailIncorrectException:
        raise EmailIncorrectException()
    except PasswordIncorrectException:
        raise PasswordIncorrectException()
    except Exception as error:
        print(error)
        logger.error(f"Error while trying to login: {error}")
        raise LoginException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.post("/change_password", dependencies= [Depends(JWTBearer())])
async def change_password(email: str = Form(...),  
                          old_password: str = Form(...),
                          new_password: str = Form(...)
                          ):
    try:
        logger.info("Initiating API call for /change_password")
        db = database.SessionLocal()
        
        password_is_valid = is_valid_password(new_password)
        logger.info("Checking the password criteria...")

        if password_is_valid:
            logger.info("User has entered a valid password")
            try:
                user = db.query(schemas.User).filter(schemas.User.email == email).first()
                if user:         
                    old_password_byte_enc = old_password.encode('utf-8')
        
                    hashed_password_str = user.password
                    hashed_password_bytes = hashed_password_str.encode('utf-8')
                    
                    if not bcrypt.checkpw(password = old_password_byte_enc , hashed_password = hashed_password_bytes):
                        logger.error("Error: User entered an incorrect old password!")
                        raise OldPasswordIncorrectException()   
                            
                    # Hash the password
                    pwd_bytes = new_password.encode('utf-8')
                    salt = bcrypt.gensalt()
                    hashed_password = bcrypt.hashpw(password=pwd_bytes, salt=salt)
                    logger.info("Password has been encrypted successfully")
                    user_id = user.user_id

                    # Update the is_deleted field in the Campaign table
                    logger.info("Updating the new password in database...")
                    db.query(schemas.User).filter(schemas.User.email == email).update(
                            {
                                "password": hashed_password,
                                "modified_by": user_id,
                                "modified_date": func.now()
                            }
                        )
                    db.commit()
                    logger.info("Password changed successfully using change_password API!")

                    return {"message": "Password changed successfully"}
                
                else:
                    logger.error("Error: There is no account associated with this email!")
                    raise EmailIncorrectException() 
                
            except EmailIncorrectException:
                raise EmailIncorrectException()
            except Exception as error:
                logger.error(f"Error while changing the password: {error}")
                raise error
        else:
            logger.error("The password does not meet the criteria.")
            raise PasswordInvalidException()
    except OldPasswordIncorrectException:
        raise OldPasswordIncorrectException()
    except PasswordInvalidException:
        raise PasswordInvalidException()        
    except EmailIncorrectException:
        raise EmailIncorrectException()
    except Exception as error:
        logger.error(f"Error while trying to change password: {error}")
        raise PasswordResetException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()


@router.post("/forgot_password")
async def forgot_password(url: str = Form(...), new_password: str = Form(...)):
    
    try:
        logger.info("Initiating API call for /forgot_password")
        db = database.SessionLocal()

        result =  functions.check_url_validity(url)
        userid = functions.get_user_id(url)
        logger.info(f"Changing the password for the user: {userid}")
        
        if result: 
            logger.info("Checking the password criteria...")
            password_is_valid = is_valid_password(new_password)
            
            if password_is_valid:
                logger.info("User has entered a valid password")
                functions.update_password(userid, new_password)
                return {"message": "Password changed successfully!"}

            else:
                logger.error("The password does not meet the criteria.")
                raise PasswordInvalidException()

    except PasswordInvalidException:
        raise PasswordInvalidException() 
    except Exception as error:
        logger.error(f"Error while trying to change password: {error}")        
        raise PasswordResetException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
@router.post("/send_resetlink")
async def send_password_reset_link(email: str = Form(...)):
    try:
        logger.info("Initiating API call for /send_resetlink")
        db = database.SessionLocal()
        logger.info(f"Sending password reset link for user: {email}")
        
        user = db.query(schemas.User).filter(schemas.User.email == email).first()

        if user:          
            # Your data to be encrypted
            userid = user.user_id
            userid_encrypt = str(userid)

            # Encrypt the data
            encrypted_data = encrypt_string(userid_encrypt)  
            logger.info("User data encrypted successfully")

            result = functions.send_reset_mail(email, encrypted_data)

            logger.info("Updating the reset link details to the database...")
            db.query(schemas.User).filter(schemas.User.user_id == userid).update(
            {
                    "reset_link" : result[0],
                    "expiry_time" : result[1],
                    "flags" : 0
            }
            )
            db.commit()
            logger.info("Reset link sent successfully!")

            return{"message": "Reset link sent successfully"}
        
        else:
            logger.error("Error: No user associated with this user id")
            raise InvalidUserException()
        
    except InvalidUserException as error:
        raise InvalidUserException()            
    except Exception as error:
        logger.error(f"Error while sending password reset link: {error}")        
        raise SendPasswordResetLinkException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
    
        
@router.get("/get_available_credits", dependencies= [Depends(JWTBearer())])
async def get_available_credits(user_id : int ):
    try:
        logger.info(" Initiating '/get_available_credits' API")
        logger.info(f"Getting available credits for user_id : {user_id}")
        available_credits = user_credit_availability(user_id)
        logger.info("Available credit received successfully !")
        return {"user_available_credits": available_credits}
    except Exception as error:
        logger.error(f"Error while getting available credits : {error}")
        raise GetRemainingCreditException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/daily_scheduler_to_update_credit_value", dependencies= [Depends(JWTBearer())])
async def scheduler_to_update_credit_value():
    try:
        # Schedule the function to run daily at 12:00 AM UTC
        scheduler.add_job(
            update_old_and_current_credit_value,
            trigger='cron',
            hour=0,  # UTC hour for 12:00 AM
            minute=15,
            second=0,
            misfire_grace_time=120
        )
        
    except Exception as error:
        logger.error(f"Error while adding job for credit renewal : {error}")
        raise CreditUpdateSchedulerException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/daily_scheduler_for_credit_renewal", dependencies= [Depends(JWTBearer())])
async def scheduler_for_credit_renewal():
    try:
        # Schedule the function to run daily at 12:30 AM UTC
        scheduler.add_job(
            credit_renewal_for_next_month_yearly_plan,
            trigger='cron',
            hour=0,  # UTC hour for 12:30 AM
            minute=30,
            second=0,
            misfire_grace_time=120
        )
        
    except Exception as error:
        logger.error(f"Error while adding job for credit renewal : {error}")
        raise CreditRenewalSchedulerException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/send_otp_for_email_validation")
async def send_otp(
                    email: EmailStr = Form(...),
                    password: str = Form(...),
                    company_name: str = Form(None),
                    username: str = Form(...),
                    referral_code: str = Form(None)
                ):
    try:
        logger.info("Initiating '/send_otp_for_email_validation' API")
        db = database.SessionLocal()
        # Check if the user with the provided email already exists
        existing_user = db.query(schemas.User).filter(schemas.User.email == email).first()
        if existing_user:
            logger.error('Error: There is an existing account associated with this email!')
            raise UserTakenException()
        
        if referral_code:
            existing_referral_code = db.query(schemas.ReferralCodes).filter(schemas.ReferralCodes.referral_code == referral_code).first()
            if existing_referral_code:
                expiration_date_naive = existing_referral_code.expiration_date
                # Convert expiration_date to an offset-aware datetime object with UTC timezone
                expiration_date = expiration_date_naive.replace(tzinfo=timezone.utc)
                current_utc_time = datetime.now().replace(tzinfo=timezone.utc)
                print(expiration_date)
                print(current_utc_time)
                if expiration_date <= current_utc_time:
                    logger.error("Referral code Expired")
                    raise ReferralCodeExpiredException()
            else:
                logger.error("Referral code Invalid")
                raise ReferralCodeInvalidException()
        # Generate a 6-digit OTP
        otp = ''.join([str(randint(0, 9)) for _ in range(6)])
        # Hash the password
        pwd_bytes = password.encode('utf-8')
        salt = bcrypt.gensalt()
        hashed_password = bcrypt.hashpw(password=pwd_bytes, salt=salt)
        logger.info("Password has been encrypted successfully")
    
        existing_email_validation = db.query(schemas.EmailValidation).filter(schemas.EmailValidation.email == email).first()
        if existing_email_validation:
            db.query(schemas.EmailValidation).filter(schemas.EmailValidation.email == email).update({
                "password" : hashed_password,
                "otp": otp,
                "company_name": company_name,
                "username": username,
                "referral_code": referral_code,
                "created_date": func.now()
            })
        else:
            new_email_validation = schemas.EmailValidation(
                email = email,
                otp = otp,
                password = hashed_password,
                company_name = company_name,
                username = username,
                referral_code = referral_code,
                created_date = func.now()
            )
            db.add(new_email_validation)
        db.commit()
        email_validation = db.query(schemas.EmailValidation).filter_by(email = email).first()
        send_otp_mail(email, otp, email_validation.email_validation_id )
        logger.info("mail sent successfully")
        
        
        logger.info("new email validation record created in database")
        return {"message": "Email verification link sent"}
    except ReferralCodeInvalidException:
        raise ReferralCodeInvalidException()
    except ReferralCodeExpiredException:
        raise ReferralCodeExpiredException()
    except UserTakenException:
        raise UserTakenException()
    except Exception as error:
        print(error)
        logger.error(f"Error while sending otp: {error}")
        raise SendOTPException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



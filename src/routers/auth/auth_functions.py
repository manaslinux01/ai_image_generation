from src.database import SessionLocal
from src.schemas import UserCredit, CreditTransactions, Orders, CreditRenewalSchedulerCheck, CreditUpdateSchedulerCheck,\
    EmailTemplate, User, Company, CompanySocialMediaMapping, UserRoleMapping, ReferralCodeUsersMapping, ReferralCodes
from src.routers.auth.authexceptions import LoginException, CreditRenewalException, CreditUpdateSchedulerException,\
    SignUpException, UserTakenException
from src.routers.super_admin.functions import send_welcome_email
from src import logger_setup
from datetime import datetime
from sqlalchemy import and_
from sqlalchemy.sql import func
from src.read_secrets import config
import io
from sqlalchemy import distinct
import subprocess
import bcrypt

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

smtp_server = config['smtp_server']
smtp_port = config['smtp_port']
smtp_user = config['smtp_user']
smtp_password = config['smtp_password']
from_email = config['from_email']
initial_credit = config['initial_credit']
url_scheme =  config["url_scheme"]
application_hostname = config["application_hostname"]
from_display_name = config["from_display_name"]


def user_credit_availability(user_id):
    try:
        db = SessionLocal()
        user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
        if user_credit:
            current_credit = user_credit.current_credit if user_credit.current_credit else 0
            free_credit = user_credit.free_credit if user_credit.free_credit else 0
            old_credit = user_credit.old_credit if user_credit.old_credit else 0
            credit_availability = current_credit + free_credit + old_credit
            logger.info("credit availability returned successfully")
            return credit_availability
        else:
            # Handle the case where no UserCredit object is found for the user_id
            logger.info(f"No user credit found for user_id: {user_id}")
            return 0 
    except Exception as error:
        logger.error(f"Error while returning credit availability: {error}")
        raise LoginException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
def credit_update_scheduler_check():
    try:
        db = SessionLocal()
        new_credit_update_scheduler_check = CreditUpdateSchedulerCheck(
                date = datetime.now().date(),
                daily_check = 1
        )       
        db.add(new_credit_update_scheduler_check) 
        db.commit()    
        logger.info(f"Credit update scheduler check updated successfully for date: {datetime.now().date()}")
    except Exception as error:
        logger.error(f"Error while updating credit value : {error}")
        raise CreditUpdateSchedulerException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)




def process_user_credit_transactions(user_id):
    try:
        db = SessionLocal()
        # Fetch all credit transactions for the current user
        user_credit_transactions  = db.query(CreditTransactions).filter(
            and_ (CreditTransactions.user_id == user_id,
                    CreditTransactions.expiry_date <= datetime.now().date(),
                    CreditTransactions.credit_is_valid == True
                    )).all()
        
        if user_credit_transactions :
            for credit_transaction in user_credit_transactions [:-1]:  # Skip the last credit
                credit_transaction.credit_is_valid = False
                credit_to_be_deducted = credit_transaction.credit_value - credit_transaction.credit_spent

                user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
                if user_credit:
                    user_credit.old_credit -= credit_to_be_deducted
            db.commit()
            
            last_credit = user_credit_transactions[-1]
            
            print(last_credit)
            last_credit.credit_is_valid = False
            print(last_credit.credit_is_valid)
            order_id = last_credit.order_id
            orders = db.query(Orders).filter(and_(Orders.order_id == order_id, Orders.is_valid == 1)).first()
            if orders:
                credit_to_be_deducted = last_credit.credit_value - last_credit.credit_spent
                user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
                if user_credit:
                    user_credit.current_credit = 0
            else:
                credit_to_be_deducted = last_credit.credit_value - last_credit.credit_spent
                user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
                if user_credit:
                    user_credit.old_credit -= credit_to_be_deducted
                
            db.commit()
            logger.info(f"Credit values updated for user {user_id}")
        
        else:
            logger.info(f"No expired credits found for user {user_id}")
    except Exception as error:
        logger.error(f"Error while processing user credit value : {error}")
        raise CreditUpdateSchedulerException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def update_old_and_current_credit_value():
    try:
        logger.info("Update credit value")
        db = SessionLocal()
        
        # Get all unique user_ids with expired credits
        user_ids = db.query(distinct(CreditTransactions.user_id)).filter(
            and_ (CreditTransactions.expiry_date <= datetime.now().date(),
                  CreditTransactions.credit_is_valid == True
                  )).all()
        
        if user_ids:
            for user_id in user_ids:
                user_id = user_id[0]  # Extract user_id from the result tuple
                print(user_id)
                process_user_credit_transactions(user_id)
        else:
            logger.info("Today no records found to update credit")
            
        credit_update_scheduler_check()

    except Exception as error:
        logger.error(f"Error while updating credit value : {error}")
        raise CreditUpdateSchedulerException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def credit_renewal_for_next_month_yearly_plan():
    try:
        logger.info(f"Initiating credit_renewal_for_next_month_yearly_plan for date: {datetime.now().date()}")
        db = SessionLocal()
        credit_transactions = db.query(CreditTransactions).filter(
            and_ (CreditTransactions.issued_date == datetime.now().date(), 
                  CreditTransactions.credit_is_valid == True
                  )).all()
        if credit_transactions:
            for credit_transaction in credit_transactions:
                order_id = credit_transaction.order_id
                orders = db.query(Orders).filter(Orders.order_id == order_id).first()
                if orders.plan_type_id in [2, 4, 6]:
                    order_credit_transactions = db.query(CreditTransactions).filter(CreditTransactions.order_id == order_id).all()
                    if credit_transaction != order_credit_transactions[0]:
                        credit_value = credit_transaction.credit_value
                        user_id = credit_transaction.user_id
                        
                        user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
                        current_credit = user_credit.current_credit 
                        current_credit_to_be_updated = current_credit + credit_value
                        db.query(UserCredit).filter(UserCredit.user_id == user_id).update({"current_credit" : current_credit_to_be_updated})
                    
            db.commit()
            logger.info(f"Credit renewals updated successfully for date: {datetime.now().date()}")
        else:
            logger.info("Today no credit renewal records found") 
        
        new_credit_renewal_scheduler_check = CreditRenewalSchedulerCheck(
                date = datetime.now().date(),
                daily_check = 1
        )       
        db.add(new_credit_renewal_scheduler_check) 
        db.commit()    
        logger.info(f"Credit renewals scheduler check updated successfully for date: {datetime.now().date()}")
    except Exception as error:
        logger.error(f"Error while renewing credits for yearly plan subscribed users : {error}")
        raise CreditRenewalException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)






def send_otp_mail(to_email, otp, id):
    try:
        subject = "Verify your email"
        body = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <style>
                    .email-table-wrap {{
                        max-width: 700px;
                        font-family: Arial, sans-serif;
                        line-height: 1.6;
                    }}
                    .email-table-wrap p {{
                        font-size: 15px;
                        line-height: 25px;
                        color: #000;
                        margin: 0;
                    }}
                    .btn-link {{
                        display: inline-block;
                        padding: 7px 20px;
                        margin-top: 12px;
                        color: #fff !important;
                        background-color: rgb(26, 25, 25);
                        border-radius: 5px;
                        text-decoration: none;
                        font-size: 15px;
                        line-height: 26px;
                        text-transform: capitalize;
                    }}
                    .btn-link:hover {{
                        background-color: #000;
                    }}
                    </style>
                </head>
                <body>
                    <div class="email-table-wrap">
                    <p>
                        Hi, thanks for joining RAVER. Verify your email and start creating
                        amazing campaigns.
                    </p>
                    <a
                        href="{url_scheme}://{application_hostname}/register-status?otp={otp}&id={id}"
                        target="_blank"
                        class="btn-link"
                        style="color: #fff !important;"  /* Inline style with !important */
                        >Verify email</a>
                    </div>
                </body>
                </html>
                """
        # Define the swaks command as a list of arguments
        swaks_command = [
            'swaks',
            # '--from', f'"{from_display_name}" <{from_email}>',
            '--to', to_email,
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
            '--body', body  # Include the body of the email with the solution
        ]
        
        print(" ".join(swaks_command))

        # Execute the swaks command
        subprocess.run(swaks_command, check=True)
    except Exception as error:
        logger.error("Error while sending registration otp mail")
        raise error



def sign_up_process(email, password, company_name, username, referral_code):
    try:
        db = SessionLocal()
        logger.info(f"Creating a new profile for the user: {email}")

        # Check if the user with the provided email already exists
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            logger.error('Error: There is an existing account associated with this email!')
            raise UserTakenException()
        
        # Create a new company record
        new_company = Company(
            name = company_name,
            created_date = func.now()
        )

        # Add the new company record to the session
        db.add(new_company)

        # Commit the changes to the database to obtain the company_id
        db.commit()
        db.refresh(new_company)
        logger.info(f"New company has been created with ID: {new_company.company_id}")

        # Assign the new company's company_id to the user
        company_id = new_company.company_id

        # Create a new user record and assign the company_id
        new_user = User(
            email = email,
            password = password,
            company_id = company_id,
            username = username,
            created_date = func.now()
        )

        # Add the new user record to the session
        db.add(new_user)
        db.commit()
        logger.info(f"New user profile has been created with ID: {new_user.user_id}")

        # Add user_id as created_by in the new user and new company
        user_id = new_user.user_id
        new_user.created_by = user_id
        new_company.created_by = user_id

        # Commit the changes to the database
        db.commit()
        logger.info("Updated created_by information in User and Company table")
        
        # Create default entries in company_social_media_mapping table
        social_media_mapping_list = []
        for social_media in range(1, 4):
            social_media_mapping = CompanySocialMediaMapping(
                company_id = company_id,
                social_media_id = social_media,
                created_by = user_id,
                created_date = func.now(),
                islinked = 0
            )
            social_media_mapping_list.append(social_media_mapping)

        db.add_all(social_media_mapping_list)

        # Commit the changes to the database
        db.commit()
        logger.info("Created default entries in company_social_media_mapping table")
        
        user_role_mapping = UserRoleMapping(
            role_id = 2,
            user_id = user_id,
            created_date = func.now(),
            created_by = user_id
        )
        
        db.add(user_role_mapping)
        
        db.commit()
        logger.info("Created default entries in user_role_mapping")
        
        # Add user credit to new user
        
        new_user_credit = UserCredit(
            user_id = new_user.user_id,
            updated_by = new_user.user_id,
            free_credit = initial_credit,
            lastupdated_date = datetime.now()
        )
        db.add(new_user_credit)
        db.commit()
        logger.info("Credits assigned to new user successfully !")
        
        if referral_code:
            existing_referral_code = db.query(ReferralCodes).filter(ReferralCodes.referral_code == referral_code).first()
            if existing_referral_code:
                credits_awarded = existing_referral_code.credits_awarded
                new_referral_code_users_mapping = ReferralCodeUsersMapping(
                    user_id = user_id,
                    referral_code_id = existing_referral_code.referral_code_id,
                    created_by = user_id,
                    created_on = func.now()
                )
                db.add(new_referral_code_users_mapping)
                db.commit()
                logger.info("Created user referral entries")
                
                user_credit = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
                free_credit = user_credit.free_credit
                free_credit += credits_awarded
                db.query(UserCredit).filter(UserCredit.user_id == user_id).update({"free_credit":free_credit})
                db.commit()
                logger.info(f"{credits_awarded} Credit awarded to the user id")
                

        email_template=db.query(EmailTemplate).filter(
            EmailTemplate.email_template_type_id == 1, EmailTemplate.is_active == 1
            ).first()     
        if email_template:
            template_url = email_template.template_url
            send_welcome_email(template_url,email)
            logger.info("Welcome email sent successfully")
        else:
            logger.info("No active welcome email template found.")

    except UserTakenException:
        raise UserTakenException()
    except Exception as error:
        logger.error(f"Error while sign up process: {error}")
        raise SignUpException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

        

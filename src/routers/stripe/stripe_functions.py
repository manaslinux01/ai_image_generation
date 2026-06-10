from src.database import SessionLocal
from sqlalchemy import and_, desc, extract
from src.schemas import Orders, OrderStatus, PlanType, SubscriptionType, OrderPaymentDetails, UserCredit, CreditTransactions,\
                     RecurringPaymentSchedulerCheck, User
from src import logger_setup
from src.routers.stripe.stripe_exception import UserNotFoundException, PlanDetailsException, GenerateOrderIdException,\
    OrderStatusException, PaymentDetailsListException, CreateSubscriptionException, ProductDetailException,\
    ExistingSubscriptionException, AddSubscriptionException, DateConversionException, ProductIdException,\
    UpdatePlanValidityException, CurrentPlanException, InvalidEmailException, UpdatePaymentDetailsException,\
    AssignCreditException, InvoiceUrlException, InsertCreditDatabaseException, EmailInvoiceException, \
    RetrieveReceiptException, RetrieveInvoiceException, UpgradePlanException, OrdersAndCreditAddException
from src.read_secrets import config
from datetime import datetime, timedelta
import calendar
import requests
import subprocess
import stripe
import io
import re
import os


secret_key = config['stripe_secret_key']
smtp_server = config['smtp_server']
smtp_port = config['smtp_port']
smtp_user = config['smtp_user']
smtp_password = config['smtp_password']
from_email = config['from_email']
from_display_name = config["from_display_name"]


logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

def get_plan_details(subscription_plan_name, duration_type):
    try:
        logger.info("Get plan type id based on plan name")
        db = SessionLocal()
        get_plan_duration = db.query(SubscriptionType).filter(SubscriptionType.subscription_name == duration_type).first()
        if get_plan_duration:
            get_plan_id = db.query(PlanType).filter(
                and_(PlanType.plan_name == subscription_plan_name, PlanType.subscription_duration_id == get_plan_duration.subscription_duration_id)).first()
            if get_plan_id:
                logger.info("Plan details retrieved successfully !")
                return get_plan_id
            else:
                raise PlanDetailsException()
    except Exception as error:
        logger.error(f"Error while obtaining plan type id for the required plan {subscription_plan_name} : {error}") 
        raise PlanDetailsException() 
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

def create_unique_order_id(user_id, serial_no):
    try:
        logger.info("Generate unique order id")
        prefix = 'Order'
        if not user_id:
            raise UserNotFoundException()
        else:
            return f"{prefix}{user_id}{serial_no}"
    except UserNotFoundException as error:
        logger.error(f"User does not exists : {error}")
        raise UserNotFoundException()
    except GenerateOrderIdException as error:
        logger.error(f"Error occurred while generating order id : {error}")
        raise GenerateOrderIdException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def get_order_status(status):
    try:
        logger.info("Obtaining order status")
        db = SessionLocal()
        get_status = db.query(OrderStatus).filter(OrderStatus.status_name == status).first()
        if get_status:
            return get_status.order_status_id
        else:
            OrderStatusException()
    except Exception as error:
        logger.error(f"Error while obtaining order status : {error}")
        raise OrderStatusException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def get_payment_details(user_id, page, page_size):
    try:
        logger.info("Getting payment list details for user")
        db = SessionLocal()
        user_order_details = []
        total_count = 0
        order_list = db.query(Orders).filter(
            and_(Orders.user_id == user_id, Orders.order_status_id == 3)
        ).order_by(desc(Orders.order_id)).limit(page_size).offset((page - 1) * page_size).all()
        
        total_count = db.query(Orders).filter(
            and_(Orders.user_id == user_id, Orders.order_status_id == 3)
        ).count()
        
        if order_list:
             for order in order_list:
                user_order_details.append({
                    "OrderID" : order.order_id,
                    "Date" : order.created_date,
                    "Plan" : order.plan_type_id,
                    "Billing" : order.plan_duration,
                    "Payment" : order.amount,
                    "Status" : order.order_status_id
                })
        logger.info(f"Order details obtained for user {user_id} successfully !")
        return  user_order_details, total_count
    except Exception as error:
        logger.error(f"Error occurred while fetching payment details for user {user_id} : {error}")
        raise PaymentDetailsListException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def get_product_details(product_name):
    try:
        logger.info("Get product details")
        product_list = stripe.Product.list(limit=100)
        for product in product_list:
            if product.name == product_name:
                product_price = stripe.Price.list(product=product.id, limit=100)
                for price in product_price:
                    if price.product == product.id:
                        return True, product.id, price.id
        return False, None, None
    except Exception as error:
        logger.error(f"Error while fetching product details: {error}")
        raise ProductDetailException()
    finally:
      current_time_utc = datetime.now()
      log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
      s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name) 
      
def check_existing_subscription(customer_id, product_id):
    try:
        logger.info(f"Check existing subscription for customer id: {customer_id}")
        subscriptions = stripe.Subscription.list()

        for subscription in subscriptions.auto_paging_iter():
            if subscription.customer == customer_id:
                if subscription['items']['data'][0]['plan']['product'] == product_id:
                    logger.info(f"Subscription id exists : {subscription.id}")
                    return True

    except Exception as error:
        logger.error(f"Error while checking existing subscription for user: {error}")
        raise ExistingSubscriptionException()
    finally:
      current_time_utc = datetime.now()
      log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
      s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name) 
    
def create_subscription(customer_id, price_id, plan_duration):
    try:
        logger.info("Create subscription for a product")
        # Get the current date and time
        subscription_creation_date = datetime.now()

        if plan_duration == "month":
            billing_cycle_anchor_config = {
                "day_of_month": subscription_creation_date.day,
            }
        else:
            billing_cycle_anchor_config = {
                "month": subscription_creation_date.month, 
                "day_of_month": subscription_creation_date.day,
            }
            
        # Create a subscription without specifying a customer
        subscription = stripe.Subscription.create(
            customer=customer_id,
            items=[{"price": price_id}], 
            payment_behavior="default_incomplete",# Use "default_incomplete" to create a Payment Intent for the first invoice
            collection_method="charge_automatically",
            expand=["latest_invoice.payment_intent"],
            billing_cycle_anchor_config=billing_cycle_anchor_config,  # Set the billing cycle anchor to the calculated timestamp
        )
        
        logger.info("Subscription created successfully!")
        return subscription
    except Exception as error:
        logger.error(f"Error while creating subscription: {error}")
        raise CreateSubscriptionException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        

     
def get_latest_invoice_and_receipt_url(subscription_id):
    try:
        # Retrieve subscription details
            subscription = stripe.Subscription.retrieve(subscription_id)

            # Get the invoice ID from PaymentIntent
            invoice_id = subscription.get("latest_invoice")
            if invoice_id:
                # Retrieve the invoice PDF URL
                invoice_response = stripe.Invoice.retrieve(invoice_id)
                invoice_pdf_url = invoice_response["invoice_pdf"]
                latest_charge_id = invoice_response["charge"]
                # Retrieve the latest charge details
                latest_charge = stripe.Charge.retrieve(latest_charge_id)
                receipt_url = latest_charge.get("receipt_url")
                # Append '/pdf' before ?s=ap in the receipt URL to download the PDF
                receipt_pdf_url = receipt_url.replace("?s=ap", "/pdf?s=ap")
                return  invoice_id, invoice_pdf_url, latest_charge_id, receipt_pdf_url
    except Exception as error:
        logger.error(f"Error while obtaining invoice and receipt url : {error}")
        raise OrdersAndCreditAddException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
            


        
def get_product_id(product_name):
    try:
        logger.info("Get product id")
        
        product_list = stripe.Product.list(limit=100)
        for product in product_list:
            if product.name == product_name:
                return product.id
    except Exception as error:
        logger.error(f"Error while getting product id : {error}")
        raise ProductIdException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def add_subscription_details(plan_name, plan_duration, customer_email, subscription, user_id, amount):
    try:
        logger.info("Adding new subscription details to user")
        db = SessionLocal()
        plan_detail = get_plan_details(plan_name, plan_duration)
        new_subscription =  Orders(
            user_id = user_id,
            email = customer_email,
            plan_type_id =  plan_detail.plan_type_id,
            subscription_id = subscription["id"],
            amount = amount,
            payment_intent_id = subscription['latest_invoice']['payment_intent']['id'],
            plan_duration = plan_detail.subscription_duration_id,
            created_date = datetime.now(), 
            next_billing_date = get_next_billing_date(subscription.current_period_end),
            post_count = plan_detail.post_count,
            order_status_id = get_order_status(subscription.status),
        )
        db.add(new_subscription)
        db.commit()
        logger.info("Subscription added successfully !")
        
        gen_unique_id = create_unique_order_id(user_id, new_subscription.serial_no)
        db.query(Orders).filter(Orders.serial_no == new_subscription.serial_no).update({
            "order_id" : gen_unique_id
        })
        db.commit()
        logger.info("Unique order id generated successfully !")
    except Exception as error:
        logger.error(f"Error while adding new subscription to database: { error}")
        raise AddSubscriptionException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def get_next_billing_date(end_timestamp):
    try:
        logger.info("Get next billing date from timestamp")
        converted_time = datetime.fromtimestamp(end_timestamp)
        converted_date_format = converted_time.strftime('%Y-%m-%d')
        return converted_date_format
    except Exception as error:
        logger.info(f"Error while converting timestamp to date: {error}")
        raise DateConversionException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def modify_plan_validity(user_id):
    try:
        logger.info("Modify plan validity")
        db = SessionLocal()
        stripe.api_key = secret_key
        find_plan = db.query(Orders).filter(
            and_(Orders.user_id == user_id, Orders.is_valid == True, Orders.order_status_id == 3)).first()
        
        if find_plan:
            stripe.Subscription.cancel(find_plan.subscription_id)
            logger.info("Current subscription plan cancelled in stripe")
            db.query(Orders).filter(
                 and_(Orders.user_id == user_id, Orders.is_valid == True, Orders.order_status_id == 3)).update({
                     "is_valid" : False,
                     "next_billing_date": None
                 })
            db.commit()
            logger.info("Plan validity updated successfully !")
        else:
            logger.info(f"No  existing plan found for user_id: {user_id}")
    except Exception as error:
        logger.error(f"Error while updating plan validity  : {error}")
        raise UpdatePlanValidityException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def get_user_current_plan(user_id):
    try:
        logger.info("Get current user plan")
        db = SessionLocal()
        
        current_plan = db.query(Orders).filter(
            and_(Orders.user_id == user_id, Orders.is_valid == True, Orders.order_status_id == 3)
        ).first()
        
        if current_plan:
            return current_plan
    except Exception as error:
        logger.error(f"Error while retrieving current plan : {error}")
        raise CurrentPlanException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def is_valid_email(email):
    try:
        logger.info("/check the email is valid")
        # Regular expression pattern for a valid email address
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        # Match the email against the pattern
        match = re.match(pattern, email)
        return bool(match)
    except Exception as error:
        logger.error(f"Provided email is not valid :{error}")
        raise InvalidEmailException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def update_order_payment_details(user_id, payment_intent_id, payment_method_response, order_id):
    try:
        logger.info("Update order payment details")
        db = SessionLocal()
        find_details = db.query(OrderPaymentDetails).filter(OrderPaymentDetails.user_id == user_id).first()
        if not find_details:
            new_payment_details = OrderPaymentDetails(
                order_id = order_id,
                user_id = user_id,
                payment_intent_id = payment_intent_id,
                payment_method_id = payment_method_response.id,
                address_line1 = payment_method_response['billing_details']['address']['line1'],
                address_line2 = payment_method_response['billing_details']['address']['line2'],
                city = payment_method_response['billing_details']['address']['city'],
                state = payment_method_response['billing_details']['address']['state'],
                country = payment_method_response['billing_details']['address']['country'],
                postalcode = payment_method_response['billing_details']['address']['postal_code'],
                owner = payment_method_response['billing_details']['name'],
                last_modified_date = datetime.now()
            )
            db.add(new_payment_details)
            db.commit()
            logger.info(f"Order payment details for user {user_id} updated successfully !")
        else:
            db.query(OrderPaymentDetails).filter(OrderPaymentDetails.user_id == user_id).update({
                "payment_intent_id" : payment_intent_id,
                "payment_method_id" : payment_method_response.id,
                "last_modified_date" : datetime.now(),
                "order_id" : order_id,
                "address_line1" : payment_method_response['billing_details']['address']['line1'],
                "address_line2" : payment_method_response['billing_details']['address']['line2'],
                "city" : payment_method_response['billing_details']['address']['city'],
                "state" : payment_method_response['billing_details']['address']['state'],
                "country" : payment_method_response['billing_details']['address']['country'],
                "postalcode" : payment_method_response['billing_details']['address']['postal_code'],
                "owner" : payment_method_response['billing_details']['name'],
            })
            db.commit()
    except Exception as error:
        logger.error(f"Error while updating payment details : {error}")
        raise UpdatePaymentDetailsException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def assign_credit_value(user_id, order_id, credit_value):
    try:
        logger.info("Assigning credit value for user")
        db = SessionLocal()
        
        find_user = db.query(CreditTransactions).filter(CreditTransactions.user_id == user_id).first()
        if find_user:
            db.query(UserCredit).filter(UserCredit.user_id == user_id).update({
                "current_credit" : credit_value,
                "order_id" : order_id,
                "updated_by" : user_id,
                "lastupdated_date" : datetime.now(),
                "issued_date" : datetime.now()
            })
            db.commit()
            logger.info(f"User credit updated to user {user_id} successfully !")

    except Exception as error:
        logger.error(f"Error while assigning user credit : {error}")
        raise AssignCreditException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def assign_old_credit_value(user_id):
    try:
        logger.info("Assigning old credit value for user")
        db = SessionLocal()

        today = datetime.now()
        current_date = today.date()
        current_month = today.month
        current_year = today.year

        
        credit_transactions = db.query(CreditTransactions) \
                     .filter(CreditTransactions.user_id == user_id, 
                             CreditTransactions.credit_is_valid == True,
                             ((extract('year', CreditTransactions.issued_date) == current_year) &
                             (extract('month', CreditTransactions.issued_date) == current_month)) | \
                             
                             ((extract('year', CreditTransactions.expiry_date) == current_year) &
                             (extract('month', CreditTransactions.expiry_date) == current_month)) & \

                             (CreditTransactions.expiry_date >= current_date))\
                     .all()
        
        credit_transactions = credit_transactions[:-1]
                           
        if credit_transactions:
            old_credit_value = 0
            for transaction in credit_transactions:
                old_credit_value = old_credit_value + (int(transaction.credit_value) - int(transaction.credit_spent))

            logger.info(f"User {user_id} has {old_credit_value} old credits")
            db.query(UserCredit).filter(UserCredit.user_id == user_id).update({"old_credit": old_credit_value})
            db.commit()
            logger.info(f"Old credit updated to user {user_id} successfully !")

    except Exception as error:
        logger.error(f"Error while assigning user credit : {error}")
        raise AssignCreditException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
def get_invoice_url(payment_intent_id):
    try:
        # Retrieve PaymentIntent details
            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)

            # Get the invoice ID from PaymentIntent
            invoice_id = payment_intent.get("invoice")
            if invoice_id:
                # Retrieve the invoice PDF URL
                invoice_response = stripe.Invoice.retrieve(invoice_id)
                invoice_pdf_url = invoice_response["invoice_pdf"]
                return  invoice_id, invoice_pdf_url
    except Exception as error:
        logger.error(f"Error while obtaining invoice url : {error}")
        raise RetrieveInvoiceException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
def get_receipt_url(payment_intent_id):
    try:
        # Retrieve PaymentIntent details
        payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
        
        # Get the latest charge ID from PaymentIntent
        latest_charge_id = payment_intent.get("latest_charge")
        if latest_charge_id:
            # Retrieve the latest charge details
            latest_charge = stripe.Charge.retrieve(latest_charge_id)
            receipt_url = latest_charge.get("receipt_url")
            # Append '/pdf' before ?s=ap in the receipt URL to download the PDF
            receipt_pdf_url = receipt_url.replace("?s=ap", "/pdf?s=ap")
            return latest_charge_id, receipt_pdf_url
    
    except Exception as error:
        logger.error(f"Error while getting the receipt url from stripe: {error}")
        raise RetrieveReceiptException()
        
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
    

def insert_duration_credit_value(order_id, user_id, plan_duration, credit_count):
    try:
        logger.info("Assign credit value based on subscription plan duration")
        current_date = datetime.now().date()
        db = SessionLocal()
        
        if plan_duration == 1:
            add_credit_transaction = CreditTransactions(
                user_id = user_id,
                order_id = order_id,
                credit_value = credit_count,
                issued_date = datetime.now().date(),
                expiry_date = datetime.now().date() + timedelta(days=30),
                credit_is_valid = True
            )
            db.add(add_credit_transaction)
            db.commit()
            logger.info(f"Credits value inserted for user {user_id} successfully")
        else:
            for month in range(1, 13):
                expiry_date = current_date + timedelta(days=calendar.monthrange(current_date.year, current_date.month)[1])

                add_credit_transaction = CreditTransactions(
                user_id = user_id,
                order_id = order_id,
                credit_value = credit_count,
                issued_date = current_date,
                expiry_date = expiry_date,
                credit_is_valid = True
            )
                db.add(add_credit_transaction)
                logger.info(f"Credit value is added for user {user_id} for month : {month}")
                # Move to the next month
                current_date = expiry_date 
            db.commit()
    except Exception as error:
        logger.error(f"Error while adding credit value to database : {error}")
        raise InsertCreditDatabaseException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


def send_invoice_email(email, invoice_pdf_url, receipt_pdf_url):
    try:
        logger.info("Sending invoice and receipt via email...")
        current_time_utc = datetime.now()
        timestamp = str(int(current_time_utc.timestamp()))
        # Send a GET request to the invoice PDF URL
        invoice_response = requests.get(invoice_pdf_url)
        receipt_response = requests.get(receipt_pdf_url)
        invoice_filename = f"invoice-{timestamp}.pdf"
        receipt_filename = f"receipt-{timestamp}.pdf"

        # Check if the request was successful
        if invoice_response.status_code == 200 and receipt_response.status_code == 200:
            # Create temporary files to store the PDF content
            with open(invoice_filename, "wb") as invoice_file:
                invoice_file.write(invoice_response.content)
            with open(receipt_filename, "wb") as receipt_file:
                receipt_file.write(receipt_response.content)

            # Define the email body and subject
            subject = "Your Invoice and Receipt"
            body = "Thanks for your payment. Please find your invoice and receipt attachments for the purchased subscription."

            # Define the Swaks command to send the email with attachments
            swaks_command = [
                'swaks',
                '--to', email,
                # '--from', from_email,
                '--server', f'{smtp_server}:{smtp_port}',
                '--tls',
                '--auth',
                f'--auth-user={smtp_user}',
                f'--auth-password={smtp_password}',
                '--attach', invoice_filename,
                '--attach', receipt_filename,
                '--header', f'From: "{from_display_name}" <{from_email}>',
                '--header', f'Subject: {subject}',
                '--body', body
            ]

            # Run the Swaks command
            subprocess.run(swaks_command)

            # Remove the temporary PDF files
            os.remove(invoice_filename)
            os.remove(receipt_filename)

            logger.info("Invoice and receipt sent via email successfully")
            
    except Exception as error:
        logger.error(f"Error while sending invoice as email : {error}")
        raise EmailInvoiceException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        


def get_current_plan_order_id(user_id):
    try:
        db = SessionLocal() 
        credit_transactions = db.query(CreditTransactions).filter(CreditTransactions.user_id == user_id).all()
        
        if credit_transactions:
            valid_transactions = db.query(CreditTransactions).filter(CreditTransactions.user_id == user_id,
                                                                  CreditTransactions.credit_is_valid == True).all()
            if valid_transactions:
                # Find the maximum expiry date among valid transactions
                max_expiry_date = max(valid_transactions, key=lambda x: x.expiry_date).expiry_date
                
                # Filter transactions with the maximum expiry date
                max_expiry_transactions = [transaction for transaction in valid_transactions if transaction.expiry_date == max_expiry_date]

                order_id = max_expiry_transactions[-1].order_id
                return order_id
    except Exception as error:
        logger.info(f"Error in getting current plan order id: {error}")
        raise UpgradePlanException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
        
def create_new_order(order_id, next_billing_date_timestamp):
    try:
        db = SessionLocal()
        next_billing_date = datetime.fromtimestamp(next_billing_date_timestamp).date()
        order = db.query(Orders).filter(Orders.order_id == order_id).first()
        new_order = Orders(
                        user_id = order.user_id,
                        plan_type_id =  order.plan_type_id,
                        amount = order.amount,
                        payment_intent_id = order.payment_intent_id,
                        payment_type = order.payment_type,
                        plan_duration = order.plan_duration,
                        created_date = datetime.now(), 
                        next_billing_date = next_billing_date,
                        post_count = order.post_count,
                        subscription_id = order.subscription_id,
                        payment_method_id = order.payment_method_id,
                        billing_address = order.billing_address,
                        email = order.email,
                        is_valid = True,
                        order_status_id = 3
                    )
        db.add(new_order)
        db.commit()
        unique_order_id = create_unique_order_id(new_order.user_id, new_order.serial_no)
        db.query(Orders).filter(Orders.serial_no == new_order.serial_no).update({
            "order_id" : unique_order_id
        })
        db.commit()
        new_order_id = new_order.order_id
        logger.info(f"Order created successfully for order id: {new_order_id}")
        return new_order_id
    except Exception as error:
        logger.error(f"Error while creating new order : {error}")
        raise OrdersAndCreditAddException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
def new_credit_transaction(order_id):
    try:
        db = SessionLocal()
        current_date = datetime.now().date()
        order = db.query(Orders).filter(Orders.order_id == order_id).first()
        if order.plan_duration == 1:
            new_credit_transaction = CreditTransactions(
                user_id = order.user_id,
                order_id = order.order_id,
                credit_value = order.post_count,
                issued_date = datetime.now().date(),
                expiry_date = datetime.now().date() + timedelta(days=30),
                credit_is_valid = True
            )
            db.add(new_credit_transaction)
            db.commit()
            logger.info(f"Credits value inserted for user {order.user_id} successfully")
        else:
            for month in range(1, 13):
                expiry_date = current_date + timedelta(days=calendar.monthrange(current_date.year, current_date.month)[1])

                new_credit_transaction = CreditTransactions(
                    user_id = order.user_id,
                    order_id = order.order_id,
                    credit_value = order.post_count,
                    issued_date = current_date,
                    expiry_date = expiry_date,
                    credit_is_valid = True
                )
                db.add(new_credit_transaction)
                logger.info(f"Credit value is added for user {order.user_id} for month : {month}")
                # Move to the next month
                current_date = expiry_date 
            db.commit()
        
    except Exception as error:
        logger.error(f"Error while creating new credit transactions : {error}")
        raise OrdersAndCreditAddException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        

def cancel_unpaid_orders():
    try:
        logger.info("Initiating the process for cancel unpaid orders")
        db = SessionLocal()
        today = datetime.now().date()
        day_before_yesterday = today - timedelta(days=2)
        orders = db.query(Orders).filter((Orders.next_billing_date == day_before_yesterday),
                                         Orders.order_status_id == 3, 
                                         Orders.next_recurring_paid_status == 0).all()
        if orders:
            for order in orders:
                subscription_id = order.subscription_id
                stripe.Subscription.cancel(subscription_id)
                logger.info(f"subscription id: {subscription_id} plan cancelled in stripe")
                db.query(Orders).filter(Orders.order_id == order.order_id).update({"next_billing_date": None, "is_valid" : False})
                db.commit()
        else:
            logger.info("unpaid orders not found")
    except Exception as error:
        logger.error(f"Error while cancelling unpaid orders : {error}")
        raise OrdersAndCreditAddException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        db.close()
        
        
def credit_addition_for_recurring_payment():
    try:
        logger.info("Initiating 'credit_addition_for_recurring_payment'")
        db = SessionLocal()
        stripe.api_key = secret_key
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)

        orders = db.query(Orders).filter(
                    (Orders.next_billing_date == today) |
                    (Orders.next_billing_date == yesterday),
                    Orders.order_status_id == 3,
                    Orders.next_recurring_paid_status == 0
                ).all()
        if orders:
            for order in orders:
                order.is_valid = False
                db.commit()
                user_id = order.user_id
                order_id = order.order_id
                subscription_id = order.subscription_id
                subscription = stripe.Subscription.retrieve(subscription_id)
                current_period_start = subscription["current_period_start"]
                # Convert Unix timestamp to datetime object
                current_period_timestamp_date = datetime.fromtimestamp(current_period_start).date()
                current_date_utc = datetime.now().date()
                previous_date_utc = datetime.now().date() - timedelta(days=1)

                if current_period_timestamp_date == current_date_utc or current_period_timestamp_date == previous_date_utc:
                    invoice_id = subscription["latest_invoice"]
                    invoice = stripe.Invoice.retrieve(invoice_id)
                    invoice_paid_status = invoice["paid"]
                    
                    if invoice_paid_status == True:         
                        new_order_id = create_new_order(order_id, subscription.current_period_end)
                        new_credit_transaction(new_order_id)
                        user_credit = db.query(UserCredit).filter(UserCredit.user_id == order.user_id).first()
                        old_credit = user_credit.current_credit + user_credit.old_credit 
                        db.query(UserCredit).filter(UserCredit.user_id == order.user_id).update({"current_credit": order.post_count, "old_credit": old_credit ,"order_id": new_order_id, "issued_date": datetime.now().date()})
                        db.query(Orders).filter(Orders.order_id == order_id).update({"next_recurring_paid_status": 1 })
                        db.commit()
                        # Send invoice via email
                        invoice_id, invoice_pdf_url, receipt_id, receipt_pdf_url = get_latest_invoice_and_receipt_url(subscription_id)
                        db.query(Orders).filter(Orders.order_id == new_order_id).update({"invoice_id": invoice_id, "receipt_id": receipt_id })
                        db.commit()
                        logger.info("User credit, Old order, New order details changed successfully")
                        user = db.query(User.email).filter(User.user_id == user_id).first()
                        email_address = user.email
                        send_invoice_email(email_address, invoice_pdf_url, receipt_pdf_url)
        else:
            logger.info("Today no records found for recurring payments")
            
        cancel_unpaid_orders()

        new_recurring_payment_scheduler_check = RecurringPaymentSchedulerCheck(
                date = datetime.now().date(),
                daily_check = 1
        )       
        db.add(new_recurring_payment_scheduler_check) 
        db.commit()    
        logger.info(f"Credit update scheduler check updated successfully for date: {datetime.now().date()}")
                
    except Exception as error:
        logger.error(f"Error while adding orders, credits for subscription recurring payment : {error}")
        raise OrdersAndCreditAddException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

from fastapi import FastAPI, APIRouter, HTTPException, Form, Depends, Query, Response
from fastapi_pagination import Page, add_pagination
from fastapi.responses import FileResponse
from src.routers.auth.auth_bearer import JWTBearer
from src.database import SessionLocal
from src.routers.campaign.campaign_functions import scheduler
from sqlalchemy import and_, desc
from src.schemas import Orders, PaymentDetails, OrderPaymentDetails, CreditTransactions, User
from src import logger_setup
from src.routers.stripe.stripe_exception import ClientSecretException, OrderRetrieveException, PaymentCaptureException,\
    ProductSubscriptionException, UpgradePlanException, ViewCurrentPlanException, BillingAddressException, \
    ChangeBillingAddressException, DownloadInvoiceException, CancelPlanException, EmailInvoiceException, CancelFreeTireException, \
    NoCurrentPlanException, DownloadReceiptException, OrdersAndCreditAddException, RecurringPaymentSchedulerException
from src.read_secrets import config
from .stripe_functions import get_plan_details, create_unique_order_id, get_order_status, get_payment_details, get_product_details, \
    create_subscription, add_subscription_details, modify_plan_validity, get_user_current_plan, is_valid_email, update_order_payment_details, \
    assign_credit_value, assign_old_credit_value, get_invoice_url, insert_duration_credit_value, send_invoice_email, get_receipt_url,\
    get_current_plan_order_id, credit_addition_for_recurring_payment
import stripe
from datetime import datetime, timedelta
import io
import math
import calendar
import tempfile
import requests
from datetime import datetime, timedelta
    
secret_key = config['stripe_secret_key']
publishable_key = config['stripe_publishable_key']

router = APIRouter()
add_pagination(router)

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()


@router.post("/create_payment_intent", dependencies = [Depends(JWTBearer())])
async def create_payment_intent(plan_amount: int = Form(...), user_id: int = Form(...), plan_name: str  = Form(...), plan_duration: str = Form(...)):
    try:
        logger.info("Initiating API call for  /create_payment_intent")
        db = SessionLocal()
        stripe.api_key = secret_key
        if plan_duration == "Yearly":
            actual_amount = plan_amount * 12
        else:
            actual_amount = plan_amount 
        
        amount_in_cents = actual_amount * 100
            
        currency = "USD"
        payment_intent = stripe.PaymentIntent.create(
            amount=amount_in_cents,
            currency=currency,
            payment_method_types=["card"]
        ) 
        
        logger.info("Client secret obtained successfully !")
        
        plan_details = get_plan_details(plan_name, plan_duration)
        
        new_order = Orders(
            user_id = user_id,
            plan_type_id =  plan_details.plan_type_id,
            amount = amount_in_cents/100,
            payment_intent_id = payment_intent.id,
            payment_type = payment_intent.payment_method_types,
            plan_duration = plan_details.subscription_duration_id,
            created_date = datetime.now(), 
            next_billing_date = datetime.now() + timedelta(days=30),
            post_count = plan_details.post_count,
            is_valid = True,
            order_status_id = get_order_status(payment_intent.status)
        )
        db.add(new_order)
        db.commit()
        logger.info(f"New subscription added for user : {user_id}")
        
        gen_unique_id = create_unique_order_id(user_id, new_order.serial_no)
        db.query(Orders).filter(Orders.serial_no == new_order.serial_no).update({
            "order_id" : gen_unique_id
        })
        db.commit()
        logger.info("Unique order id generated successfully !")
        
        return {"clientSecret": payment_intent.client_secret, "stripe_key" : publishable_key, "amount": actual_amount}

    except Exception as error:
        logger.error(f"Error while obtaining client secret : {error}")
        raise ClientSecretException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
       
        
@router.post("/capture_payment_intent", dependencies = [Depends(JWTBearer())])
async def capture_payment_intent(payment_intent_id: str = Form(...), status: str = Form(...), user_id: int =  Form(...)):
    try:
        logger.info("Initiating API call for /capture_payment_intent")
        db = SessionLocal()
        stripe.api_key = secret_key
        payment_intent_response = stripe.PaymentIntent.retrieve(payment_intent_id)
        payment_capture_response = stripe.PaymentMethod.retrieve(payment_intent_response.payment_method)
        if payment_capture_response :
            find_intent =  db.query(Orders).filter(Orders.payment_intent_id == payment_intent_id).first()
            if find_intent:
                modify_plan_validity(user_id)
                payment_method_id = payment_capture_response.id
                db.query(Orders).filter(Orders.payment_intent_id == payment_intent_id).update({
                    "billing_address" : payment_capture_response['billing_details']['address'],
                    "payment_method_id" : payment_capture_response.id,
                    "order_status_id" : get_order_status(status),
                    "is_valid": True
                })
                db.commit()
                
                user = db.query(User).filter(User.user_id == user_id).first()
                email = user.email
                customer = stripe.Customer.list(email=email)
                
                if customer.data:
                    stripe_customer_id = customer.data[0].id
                    stripe.Customer.modify(
                    stripe_customer_id,
                    address=payment_capture_response['billing_details']['address'],
                    invoice_settings={
                        "default_payment_method": payment_method_id
                    }
                )
                update_order_payment_details(user_id, payment_intent_id, payment_capture_response, find_intent.order_id)
                insert_duration_credit_value(find_intent.order_id, find_intent.user_id, find_intent.plan_duration, find_intent.post_count)
                assign_old_credit_value(user_id)
                assign_credit_value(user_id, find_intent.order_id, find_intent.post_count)
                logger.info("Payment captured successfully!")

                # Send invoice via email
                invoice_id, invoice_pdf_url = get_invoice_url(find_intent.payment_intent_id)
                receipt_id, receipt_pdf_url = get_receipt_url(find_intent.payment_intent_id)
                db.query(Orders).filter(Orders.order_id == find_intent.order_id).update({"invoice_id": invoice_id, "receipt_id": receipt_id})
                db.commit()
                
                user = db.query(User.email).filter(User.user_id == user_id).first()
                email_address = user.email
                send_invoice_email(email_address, invoice_pdf_url, receipt_pdf_url)
                logger.info("Payment completed successfully!")
                
                return {"message": "Payment completed successfully!"}

        else:
           raise PaymentCaptureException()
    except Exception as error:
        logger.error(f"Error while capturing payment : {error}")
        raise PaymentCaptureException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.get("/list_payment_details",  response_model=Page[PaymentDetails], dependencies = [Depends(JWTBearer())])
async def list_payment_details(user_id: int, page_no: int = Query(1, gt=0), page_size: int = Query(10, gt=0, le=100)):
    try:
        logger.info("Initiating API call for /list_payment_details")  
        user_order_list, counts = get_payment_details(user_id, page_no, page_size)
        if counts > 0 :
            required_pages = math.ceil(counts/page_size)
            logger.info(f"Order details obtained for user {user_id} successfully !")
        else:
            logger.info(f"Order details does not exists for user : {user_id}")
            required_pages = 0 
        return Page(items=user_order_list, total=counts, page=page_no, size=page_size, pages=required_pages)
    except Exception as error:
        logger.error(f"Order details not retrieved for user {user_id} : {error}")
        raise OrderRetrieveException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/change_plan", dependencies=[Depends(JWTBearer())])
async def change_plan(email: str = Form(...), user_id: int = Form(...), plan_type_id: int = Form(...)):
    try:
        logger.info("Initiating API call for /change_plan")
        db = SessionLocal()
        # Check if email is valid
        valid_email = is_valid_email(email)
        if not valid_email:
            return {"message": "Invalid email address"}
        
        # Initialize Stripe API with secret key
        stripe.api_key = secret_key
        
        # Check if customer already exists
        existing_customer = stripe.Customer.list(email=email)
        if existing_customer.data:
            customer_id = existing_customer.data[0].id
            
            # Fetch valid orders for user
            orders = db.query(Orders).filter(Orders.user_id == user_id, Orders.is_valid == True, Orders.order_status_id == 3).all()
            if orders:
                order_id = get_current_plan_order_id(user_id)
                if order_id:     
                    order = db.query(Orders).filter(Orders.order_id == order_id).first()
                    
                    if order.plan_type_id == plan_type_id:
                        return {"message": "You are already on this plan"}
                    else:
                        return {"message": "Are you sure you want to upgrade or downgrade the plan", "customer_id": customer_id}
                else:
                    logger.info("No valid orders found for this user")
                    return {"customer_id": customer_id}
            else:
                logger.info("No valid orders found for this user")
                return {"customer_id": customer_id}
        else:
            # If customer doesn't exist, create a new one
            new_customer = stripe.Customer.create(email=email)
            customer_id = new_customer.id
            logger.info("New customer created for user")
            return {"customer_id": customer_id}
    except Exception as error:
        logger.error(f"Error while upgrading plan : {error}")
        raise UpgradePlanException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


@router.post("/create_subscription_product", dependencies=[Depends(JWTBearer())])
async def create_subscription_product(plan_amount: int = Form(...), user_id: int = Form(...), plan_name: str = Form(...), plan_duration: str = Form(...), email: str = Form(...), customer_id: str =  Form(...), user_response: bool  = Form(...)):
    try:
        logger.info("Initiating API call for /create_subscription")
        
        stripe.api_key = secret_key
        
        if plan_duration == "year":
            actual_amount = plan_amount * 12
        else:
            actual_amount = plan_amount 
        
        amount_in_cents = actual_amount * 100
        
        product_name = f"{plan_name}_{plan_duration}"
        
        existing_products, product_id, price_id = get_product_details(product_name)
        
        currency = "usd"
        
        if user_response:
            if existing_products:
                # Create a subscription for the customer
                subscription = create_subscription(customer_id, price_id, plan_duration)
                logger.info("Subscription created successfully !")
                
                intent_id = subscription['latest_invoice']['payment_intent']['id']
                secret = subscription['latest_invoice']['payment_intent']['client_secret']
                add_subscription_details(plan_name, plan_duration, email, subscription, user_id, actual_amount)
            else:
                # Create a new product
                product = stripe.Product.create(
                    name=product_name,
                    type='service'
                )

                # Create a price for the product
                price = stripe.Price.create(
                    product=product.id,
                    unit_amount=amount_in_cents,
                    currency=currency,
                    recurring={'interval': plan_duration}
                )

                # Create a subscription for the customer
                subscription = create_subscription(customer_id, price.id, plan_duration)
                logger.info("Subscription created successfully !")
                
                intent_id = subscription['latest_invoice']['payment_intent']['id']
                secret = subscription['latest_invoice']['payment_intent']['client_secret']
                modify_plan_validity(user_id)
                add_subscription_details(plan_name, plan_duration, email, subscription, user_id, actual_amount)
            return {"subscription_id": subscription.id, "client_secret": secret, "stripe_key": publishable_key, "amount": actual_amount}
 
    except Exception as error:
        print(error)
        logger.error(f"Error while creating subscription for product and obtaining client secret: {error}")
        raise ProductSubscriptionException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.get("/view_current_plan_details", dependencies = [Depends(JWTBearer())])
async def view_current_plan_details(user_id : int):
    try:
        logger.info("Initiating API call for /view_current_plan_details")
        db = SessionLocal()
        current_plan_details = {
                "Type" : "No plan purchased",
                "Price" : 0,
                "Next Bill" : "None",
                "Post per Month" : 0
            }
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
                # Fetch order details using order_id (not implemented here)
                order = db.query(Orders).filter(Orders.order_id == order_id).first()
                current_plan_details = {
                                    "Type" : order.plan_type_id,
                                    "Price" : order.amount,
                                    "Next Bill" : order.next_billing_date,
                                    "Post per Month" : order.post_count
                                        }
                logger.info("Current plan details retrieved successfully !")
                return {"current_plan_details": current_plan_details}
            else:
                return {"current_plan_details": current_plan_details}    
        else:
            return {"current_plan_details": current_plan_details}
    except Exception as error:
        logger.error(f"Error while fetching current plan details : {error}")
        raise ViewCurrentPlanException()
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
    
    
@router.get("/get_billing_address", dependencies = [Depends(JWTBearer())])
async def get_billing_address(user_id : int):
    try:
        logger.info("Initiating API call for /get_billing_address")
        db = SessionLocal()
        get_address = db.query(OrderPaymentDetails).filter(OrderPaymentDetails.user_id == user_id).first()
        if get_address :
            logger.info(f"Retrieving billing address for the user ID {user_id}")
            address = {
                        "Address Line 1": get_address.address_line1, 
                        "Address Line 2": get_address.address_line2,
                        "City": get_address.city, 
                        "State": get_address.state, 
                        "Country": get_address.country, 
                        "Postal Code": get_address.postalcode,
                        "Owner": get_address.owner
                      }
            logger.info("Billing address retrieved successfully!")
            return {"address": address}
        
        else:
            logger.error(f"Billing address not found for the user ID {user_id}")
            return {"message": "User had no billing address"}
        
    except Exception as error:
        logger.error(f"Error occurred while obtaining billing address for user {user_id} : {error}")
        raise BillingAddressException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/cancel_current_plan", dependencies = [Depends(JWTBearer())])
async def cancel_current_plan(user_id: int = Form(...)):
    try:
        logger.info("Initiating API call for /cancel_current_plan")
        stripe.api_key = secret_key
        db = SessionLocal()
        credit_transactions = db.query(CreditTransactions).filter(CreditTransactions.user_id == user_id).all()
        
        if credit_transactions:
            valid_transactions = db.query(CreditTransactions).filter(CreditTransactions.user_id == user_id,
                                                                  CreditTransactions.credit_is_valid == True).all()
            if valid_transactions:
                logger.info("User has an active plan")
                # Find the maximum expiry date among valid transactions
                max_expiry_date = max(valid_transactions, key=lambda x: x.expiry_date).expiry_date
                
                # Filter transactions with the maximum expiry date
                max_expiry_transactions = [transaction for transaction in valid_transactions if transaction.expiry_date == max_expiry_date]

                order_id = max_expiry_transactions[-1].order_id  
                order = db.query(Orders).filter(Orders.order_id == order_id).first()
                subscription_id = order.subscription_id  
                stripe.Subscription.cancel(subscription_id)
                logger.info("Current subscription plan cancelled in stripe")
                # Set plan validity to False
                db.query(Orders).filter(Orders.order_id == order_id).update({"is_valid": False, "next_billing_date": None})
                db.commit()
                logger.info("Current plan of the user has been cancelled successfully!")
                return {"message": "Plan cancelled successfully!"}
            else:
                logger.info("There is no current plan for the user")
                raise NoCurrentPlanException()    
        else:
            logger.info("User is on free trial hence plan cannot be cancelled")
            raise CancelFreeTireException()

    except NoCurrentPlanException:
        raise NoCurrentPlanException()
    
    except CancelFreeTireException:
        raise CancelFreeTireException()

    except Exception as error:
        logger.error(f"Error while cancelling current plan : {error}")
        raise CancelPlanException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/change_address", dependencies = [Depends(JWTBearer())])
async def change_address(user_id: int = Form(...),
                         city: str =Form(...), 
                         state: str =Form(...), 
                         country: str = Form(...), 
                         postal_code: int = Form(...),
                         address_line1: str = Form(...),
                         address_line2: str = Form(...),
                         owner: str = Form(...)):
    try:
        logger.info("Initiating API call for /change_address")
        db = SessionLocal()

        modify_address = db.query(OrderPaymentDetails).filter(OrderPaymentDetails.user_id == user_id).first()
        if modify_address:
            logger.info(f"Changing billing address of the user {user_id}")
            db.query(OrderPaymentDetails).filter(OrderPaymentDetails.user_id == user_id).update({
                "address_line1" : address_line1,
                "address_line2" : address_line2,
                "city" : city,
                "state" : state,
                "country" : country,
                "postalcode" : postal_code,
                "last_modified_date" : datetime.now(),
                "owner": owner
            })
            db.commit()
        
        else:
            logger.error(f"Data not found for the user ID {user_id}")
            raise ChangeBillingAddressException()
        
        logger.info("Billing address changed successfully in database.")
        return {"message": "Billing address changed successfully!"}

    except Exception as error:
        logger.error(f"Error while changing billing address : {error}")
        raise ChangeBillingAddressException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)



@router.post("/download_receipt", dependencies=[Depends(JWTBearer())])
async def download_receipt(order_id: str = Form(...)):
    try:
        logger.info("Initiating API call for /download_receipt")
        stripe.api_key = secret_key
        db = SessionLocal()

        orders = db.query(Orders).filter(
            Orders.order_id == order_id,
            Orders.order_status_id == 3
        ).first()

        if orders:
            receipt_id = orders.receipt_id

            if receipt_id:
                # Retrieve the latest charge details
                latest_charge = stripe.Charge.retrieve(receipt_id)
                receipt_url = latest_charge.get("receipt_url")
                # Append '/pdf' before ?s=ap in the receipt URL to download the PDF
                receipt_pdf_url = receipt_url.replace("?s=ap", "/pdf?s=ap")

                # Download the receipt PDF
                receipt_pdf_response = requests.get(receipt_pdf_url)
                if receipt_pdf_response.status_code == 200:
                    current_time_utc = datetime.now()
                    timestamp = str(int(current_time_utc.timestamp()))
                    logger.info("Received receipt from stripe")
                    receipt_pdf_content = receipt_pdf_response.content
                    logger.info("Receipt pdf downloaded successfully")
                    return Response(content=receipt_pdf_content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=receipt-{timestamp}.pdf"})

    except Exception as error:
        logger.error(f"Error while downloading receipt : {error}")
        raise DownloadReceiptException()
        
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/download_invoice", dependencies=[Depends(JWTBearer())])
async def download_invoice(order_id: str = Form(...)):
    try:
        logger.info("Initiating API call for /download_invoice")
        stripe.api_key = secret_key
        db = SessionLocal()

        orders = db.query(Orders).filter(
            Orders.order_id == order_id,
            Orders.order_status_id == 3
        ).first()

        if orders:
            invoice_id = orders.invoice_id
            if invoice_id:
                # Retrieve the invoice PDF URL
                invoice_response = stripe.Invoice.retrieve(invoice_id)
                invoice_pdf_url = invoice_response["invoice_pdf"]
                # Send a GET request to the invoice PDF URL
                invoice_pdf_response = requests.get(invoice_pdf_url)

                # Check if the request was successful
                if invoice_pdf_response.status_code == 200:
                    current_time_utc = datetime.now()
                    timestamp = str(int(current_time_utc.timestamp()))
                    logger.info("Received receipt from stripe")
                    invoice_pdf_content = invoice_pdf_response.content
                    logger.info("Invoice pdf downloaded successfully")
                    return Response(content=invoice_pdf_content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=invoice-{timestamp}.pdf"})
                
    except Exception as error:
        logger.error(f"Error while downloading invoice : {error}")
        raise DownloadInvoiceException()
    
    finally:
        db.close()
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/send_invoice_url", dependencies=[Depends(JWTBearer())])
async def send_invoice_url(email: str = Form(...),
                           invoice_pdf_url:str = Form(...),
                           receipt_pdf_url:str = Form(...),
                           ):
    try:
        logger.info("Initiating API call for /send_invoice_url")
        send_invoice_email(email, invoice_pdf_url, receipt_pdf_url)
        return {"message": "Invoice sent via email successfully"}
    except Exception as error:
        logger.error(f"Error while sending invoice as email : {error}")
        raise EmailInvoiceException()
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
        
        
@router.post("/daily_scheduler_for_recurring_payments")
async def scheduler_for_paid_recurring_payments():
    try:
        # Schedule the function to run every hour
        scheduler.add_job(
            credit_addition_for_recurring_payment,
            trigger='cron',
            minute=0,  # Run at the beginning of every hour
            misfire_grace_time=120
        )
        
    except Exception as error:
        logger.error(f"Error while adding job for credit renewal : {error}")
        raise RecurringPaymentSchedulerException()
        
    finally:
        current_time_utc = datetime.now()
        log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
        s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

        
    
    
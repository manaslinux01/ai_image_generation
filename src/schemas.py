from sqlalchemy import Column, Integer, String, Boolean, DateTime,Text,BIGINT,Float, Date
from sqlalchemy.sql import func
from .database import Base
from sqlalchemy import ForeignKey
from sqlalchemy.orm import relationship
from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional, Dict


user_foreign_key = 'users.user_id'
company_foreign_key = 'company.company_id'
social_media_foreign_key = 'social_media.social_media_id'


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey(company_foreign_key))
    email = Column(String(255), nullable=False)
    password = Column(String(255), nullable=False)
    isactive = Column(Boolean, default=True)
    profile_image_url = Column(String(255))
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default=False)
    reset_link = Column(String(500))
    flags = Column(Boolean)
    expiry_time = Column(DateTime)
    username = Column(String(255))
    # Define the relationship between User and Company
    company = relationship('Company', back_populates='users')
    payment_transactions = relationship('PaymentTransactions', back_populates='users')
    usersubscription_order = relationship('UserSubscriptionOrder', back_populates='users')
    usercredit = relationship('UserCredit', back_populates='users')
    usercredit_transaction = relationship('UserCreditTransaction', back_populates='users')
    usercredit_update = relationship('UserCreditUpdate', back_populates= 'users')
    colors = relationship('Colors', back_populates='users')
    orders = relationship('Orders', back_populates='users')
    order_payment_details = relationship('OrderPaymentDetails', back_populates='users')
    credit_transactions = relationship('CreditTransactions', back_populates='users')
    

class Company(Base):
    __tablename__ = 'company'

    company_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255))
    website = Column(String(255))
    description = Column(Text)
    logo_url = Column(String(255),default="logo url")
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted=Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    subscription=Column(String(255),default="free")
    phone_number = Column(Integer)
    
    # Define the relationship between Company and User
    users = relationship('User', back_populates='company')
    company_social_media_mapping = relationship('CompanySocialMediaMapping', back_populates='company')
   
    
# Define the Campaign model using the base class from the instance
class Campaign(Base):
    __tablename__ = "campaign"

    campaign_id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer)
    name = Column(String(255))
    product_info = Column(Text)
    optional_info = Column(Text)
    banner_text = Column(Text)
    twitter = Column(String(1))
    facebook = Column(String(1))
    instagram = Column(String(1))
    twitter_caption = Column(Text)
    twitter_img_url = Column(String(255))
    fb_caption = Column(Text)
    fb_img_url = Column(String(255))
    insta_caption = Column(Text)
    insta_img_url = Column(String(255))
    status = Column(String(1))
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted=Column(Boolean, default=False)
    is_downloaded = Column(Boolean, default=False)
    scheduled_time = Column(String(30))
    fb_post_id = Column(String(100))
    twitter_post_id = Column(String(100))
    insta_post_id = Column(String(100))

    campaign_social_media_mapping = relationship('CampaignSocialMediaMapping', back_populates='campaign')
    post  = relationship('Post', back_populates = 'campaign')
    

class CompanySocialMediaMapping(Base):
    __tablename__ = 'company_social_media_mapping'

    mapping_id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey(company_foreign_key))
    social_media_id = Column(Integer, ForeignKey(social_media_foreign_key))
    api_key = Column(String(500))
    access_token = Column(String(500))
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default = False)
    api_secret = Column(String(500))
    access_token_secret = Column(String(500))
    islinked = Column(Integer, default = 0)
    user_access_token=Column(String(500))
    page_access_token=Column(String(500))
    fb_page_id=Column(BIGINT)
    fb_page_name=Column(String(500))
    insta_page_id=Column(BIGINT)
    twitter_username = Column(String(255))
    insta_username = Column(String(255))
    oauth_token = Column(String(255))
    # Define the relationship between Company, SocialMedia and CompanySocialMediaMapping
    company = relationship('Company', back_populates='company_social_media_mapping')
    social_media = relationship('SocialMedia', back_populates='company_social_media_mapping')
    campaign_social_media_mapping = relationship('CampaignSocialMediaMapping', back_populates='company_social_media_mapping')

class SocialMedia(Base):
    __tablename__ = "social_media"

    social_media_id = Column(Integer, primary_key=True, autoincrement=True)
    social_media_name = Column(String(255))
    api_endpoint = Column(String(255))
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default=False)

    company_social_media_mapping = relationship('CompanySocialMediaMapping', back_populates='social_media')
    campaign_social_media_mapping = relationship('CampaignSocialMediaMapping', back_populates='social_media')
    post = relationship('Post', back_populates = 'social_media')

class CampaignSocialMediaMapping(Base):
    __tablename__ = 'campaign_social_media_mapping'

    campaign_social_media_id = Column(Integer, primary_key=True, autoincrement=True)
    mapping_id = Column(Integer, ForeignKey('company_social_media_mapping.mapping_id'))
    campaign_id = Column(Integer, ForeignKey('campaign.campaign_id'))
    social_media_id = Column(Integer, ForeignKey(social_media_foreign_key))
    status = Column(String(1),default="posted")
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    post_url = Column(String(255))
    is_deleted = Column(Boolean, default=False)
    post_id = Column(Integer, ForeignKey('post.post_id'))

    company_social_media_mapping = relationship('CompanySocialMediaMapping', back_populates='campaign_social_media_mapping')
    campaign = relationship('Campaign', back_populates='campaign_social_media_mapping') 
    social_media = relationship('SocialMedia', back_populates='campaign_social_media_mapping')  
    post = relationship('Post', back_populates='campaign_social_media_mapping')   
    
    
    
class ImageGenerationMethod(Base):
    __tablename__="image_generation_method"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    method_flag=Column(Boolean)
    method_description =Column(String)
    authorization = Column(String(500))
    channelid = Column(BIGINT)
    application_id = Column(BIGINT)
    guild_id= Column(BIGINT)
    session_id = Column(String(255))
    version= Column(BIGINT)
    midjourney_id= Column(BIGINT)
    flags = Column(String(30))
    interaction_url = Column(String(500))
    



class PaymentTransactions(Base):
    __tablename__="payment_transactions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)    
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    subscription_id = Column(String(25))
    order_amount = Column(Float)
    captured_amount = Column(Float)
    issued_date = Column(DateTime)
    capture_id = Column(String(25))
    transaction_status = Column(Integer)
    currencycode = Column(String(25))
    
    users = relationship('User', back_populates='payment_transactions')
    
class TransactionsStatus(Base):
    __tablename__="transactions_status"    
    
    status_id = Column(Integer, primary_key=True)
    status_value = Column(String(11))    
    

class CampaignOut(BaseModel):
    campaign_id: int
    name: str
    status: str
    created_date: datetime
    post_count: int
    media_previews: List[Dict[str, str]]

    class ConfigDict:
        from_attributes = True

        
class UserSubscriptionOrder(Base):
    __tablename__="usersubscription_order"
    
    serial_no = Column(Integer, primary_key=True, autoincrement=True)
    unique_orderid = Column(Integer)
    order_id = Column(String(25))
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    subscription_id = Column(Integer)
    order_date = Column(DateTime)
    ordervalidity_date = Column(Date)
    is_valid = Column(Boolean)
    order_status = Column(Integer)
    subscription_durationtype = Column(Integer)
    subscription_cost = Column(Float)
    
    users = relationship('User', back_populates='usersubscription_order')
    
class UserCredit(Base):
    __tablename__="usercredit"
    
    credit_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    current_credit = Column(Integer)
    lastupdated_date = Column(DateTime)
    updated_by = Column(Integer)
    order_id = Column(String(16))
    issued_date = Column(Date)
    old_credit = Column(Integer, default = 0)
    old_credit_expiry_date = Column(Date)
    free_credit = Column(Integer)
    
    users = relationship('User', back_populates='usercredit')
    
class UserCreditTransaction(Base):
    __tablename__="usercredit_transaction"
    
    credittransction_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    credit_id = Column(Integer)
    campaign_id = Column(Integer)
    creditused_date = Column(DateTime)
    updated_by = Column(Integer)
    
    users = relationship('User', back_populates='usercredit_transaction')
    
class SubscriptionDetails(Base):
    __tablename__="subscription_details"
    
    subdetails_id = Column(Integer, primary_key=True, autoincrement=True)
    subscription_name = Column(String(50))
    subscriptioncost_monthly = Column(Float)
    subscriptioncost_annually = Column(Float)
    post_count_monthly = Column(Integer)
    post_count_annually = Column(Integer)
    discount_id = Column(Integer)
    priceper_post = Column(Float)
    
    discounts = relationship('Discounts', back_populates='subscriptiondetails')
    
class SubscriptionType(Base):
    __tablename__="subscription_type"
    
    subscription_duration_id = Column(Integer, primary_key=True)
    subscription_name = Column(String(50))
    
    subscription_duration = relationship('PlanType', back_populates='duration_type')
    
class Discounts(Base):
    __tablename__="discounts"
        
    discount_id = Column(Integer, primary_key=True, autoincrement=True)
    discount_name = Column(String(25))
    discount_value = Column(Float)
    discount_validity_date = Column(Date)
    subdetails_id = Column(Integer, ForeignKey('subscription_details.subdetails_id'))
    
    subscriptiondetails = relationship('SubscriptionDetails', back_populates='discounts')
    

class UserRoleMapping(Base):
    __tablename__ = "user_role_mapping"
    
    mapping_id = Column(Integer, primary_key= True)
    role_id =  Column(Integer) 
    user_id = Column(Integer) 
    created_date = Column(DateTime)
    created_by = Column(Integer)  
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default=False)


class EmailTemplateType(Base):
    __tablename__ = "email_template_type"
    email_template_type_id = Column(Integer, primary_key=True, autoincrement=True)
    email_template_type_name = Column(String(255))
    is_active = Column(Boolean, default=False)
    email_template = relationship('EmailTemplate', back_populates='email_template_type')
    

class EmailTemplate(Base):
    __tablename__ = "email_template"
    email_template_id = Column(Integer, primary_key=True, autoincrement=True)
    email_template_type_id = Column(Integer,ForeignKey('email_template_type.email_template_type_id'))
    template_url = Column(String(255)) 
    is_active =  Column(Boolean, default=False)
    last_modified = Column(DateTime) 
    modified_by = Column(Integer)
    email_template_type = relationship('EmailTemplateType', back_populates='email_template')

class PromoCode(Base):
    __tablename__ = "promo_code"
    promo_id = Column(Integer, primary_key= True) 
    promo_name = Column(String(100)) 
    promo_code = Column(String(255)) 
    days = Column(Integer)
    created_by = Column(Integer) 
    created_date = Column(DateTime) 
    user_promo_code_details = relationship('UserPromoCodeDetails', back_populates='promo_code')

class UserPromoCodeDetails(Base):
    __tablename__ = "user_promo_code_details"
    user_promo_code_details_id = Column(Integer, primary_key= True) 
    promo_id = Column(Integer, ForeignKey('promo_code.promo_id'))
    user_id = Column(Integer)
    status = Column(Boolean, default=True) 
    consumed_by = Column(Integer) 
    consumed_date = Column(DateTime)
    promo_code = relationship('PromoCode', back_populates='user_promo_code_details')
    
class UserCreditUpdate(Base):
    __tablename__ = "usercredit_update"
    credit_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    current_credit = Column(Integer)
    last_updated_date = Column(DateTime)
    updated_by = Column(Integer)
    
    users = relationship('User', back_populates='usercredit_update')
    
class Colors(Base):
    __tablename__ = "colors"
    color_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    color_code = Column(String(25))
    color_data = Column(Text)
    created_date = Column(DateTime)
    
    users = relationship('User', back_populates='colors')
    

class Post(Base):
    __tablename__ = "post"
    post_id = Column(Integer, primary_key = True, autoincrement= True)
    campaign_id = Column(Integer, ForeignKey('campaign.campaign_id'))
    social_media_id = Column(Integer, ForeignKey(social_media_foreign_key))
    scheduled_time = Column(String(30))
    caption = Column(String(4000))
    image_filename = Column(String(255))
    created_date = Column(DateTime)
    created_by = Column(Integer)
    modified_date = Column(DateTime)
    modified_by =  Column(Integer)
    is_deleted = Column(Boolean, default=False)
    is_downloaded = Column(Boolean, default=False)
    status = Column(String(1))
    errors = Column(String(255))
    job_id = Column(String(100))
    
    campaign = relationship('Campaign', back_populates = 'post')
    social_media = relationship('SocialMedia', back_populates = 'post')
    campaign_social_media_mapping = relationship('CampaignSocialMediaMapping', back_populates = 'post')
    
    


class Product(Base):
    __tablename__ = "product"
    product_id = Column(Integer, primary_key=True, autoincrement=True)
    product_title = Column(String(255))
    product_content = Column(Text)
    product_video = Column(String(255))
    product_thumbnail = Column(String(255))
    is_active =  Column(Boolean, default=True)
    created_date = Column(DateTime)
    created_by = Column(Integer)  
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default=False)


class Testimonials(Base):
    __tablename__ = "testimonials"
    testimonial_id = Column(Integer, primary_key=True, autoincrement=True)
    author_image = Column(String(255))
    author_name = Column(String(255))
    author_company = Column(String(255))
    testimonial_content = Column(Text)
    rating =  Column(Integer)
    created_date = Column(DateTime)
    created_by = Column(Integer)  
    modified_date = Column(DateTime)
    modified_by = Column(Integer)
    is_deleted = Column(Boolean, default=False)


class PostOut(BaseModel):
    post_id : int
    caption : str
    post_url : str
    social_media :  int   
    status: int
    errors: str 
    scheduled_datetime : Optional[datetime]
    created_date: datetime
    image_path : str
    
    class ConfigDict:
        from_attributes = True


class CampaignPostResponse(BaseModel):
    items: List[PostOut]
    campaign_id: int
    campaign_name: str
    campaign_status: int
    total: int
    page: int
    size: int
    pages: int
    
class Orders(Base):
    __tablename__ = "orders"
    serial_no = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(16))
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    plan_type_id = Column(Integer, ForeignKey('plan_type.plan_type_id'))
    amount = Column(Float)
    order_status_id = Column(Integer, ForeignKey('order_status.order_status_id'))
    payment_intent_id = Column(String(35))
    payment_type = Column(String(25))
    plan_duration = Column(Integer)
    created_date = Column(DateTime)
    next_billing_date = Column(Date)
    post_count = Column(Integer)
    payment_method_id = Column(String(35))
    billing_address = Column(String(250))
    email = Column(String(52))
    subscription_id = Column(String(35))
    is_valid = Column(Boolean)
    next_recurring_paid_status = Column(Boolean, default = False)
    invoice_id = Column(String(50))
    receipt_id = Column(String(50))
    
    users = relationship('User', back_populates='orders')
    plan_type = relationship('PlanType', back_populates='orders')
    order_status = relationship('OrderStatus', back_populates='orders')
    
class PlanType(Base):
    __tablename__ = "plan_type"
    plan_type_id = Column(Integer, primary_key=True)
    plan_name = Column(String(25))
    amount = Column(Float)
    post_count = Column(Integer)
    subscription_duration_id = Column(Integer, ForeignKey('subscription_type.subscription_duration_id'))
    
    orders = relationship('Orders', back_populates='plan_type')
    duration_type = relationship('SubscriptionType', back_populates='subscription_duration')
    
class OrderStatus(Base):
    __tablename__ = "order_status"
    order_status_id = Column(Integer, primary_key=True)
    status_name = Column(String(25))
    
    orders = relationship('Orders', back_populates='order_status')
    
class PaymentDetails(BaseModel):
    OrderID : str
    Date : datetime
    Plan : int
    Billing : int
    Payment : float
    Status : int
    
class OrderPaymentDetails(Base):
    __tablename__ = "order_payment_details"
    serial_no = Column(Integer, primary_key=True, autoincrement=True)
    order_id  = Column(String(255))
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    payment_intent_id = Column(String(255))
    address_line1 =  Column(String(255))
    address_line2 =  Column(String(255))
    city =  Column(String(255))
    state = Column(String(255))
    country = Column(String(255))
    postalcode = Column(Integer)
    payment_method_id = Column(String(255))
    last_modified_date = Column(DateTime)
    owner = Column(String(255))
    
    users = relationship('User', back_populates='order_payment_details')
    
class CreditTransactions(Base):
    __tablename__ = "credit_transactions"
    credit_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(user_foreign_key))
    credit_value = Column(Integer)
    order_id = Column(String(16))
    issued_date = Column(Date)
    expiry_date = Column(Date)
    credit_is_valid = Column(Boolean)
    credit_spent = Column(Integer, default=0)
    
    users = relationship('User', back_populates='credit_transactions')


class OrderDetails(BaseModel):
    Email: str
    OrderID : str
    Date : datetime
    Plan : int
    Billing : int
    Payment : float
    Status : int


class CreditRenewalSchedulerCheck(Base):
    __tablename__ = 'credit_renewal_scheduler_check'
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date)
    daily_check = Column(Boolean, default=False)
    

class RecurringPaymentSchedulerCheck(Base):
    __tablename__ = 'recurring_payment_scheduler_check'
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date)
    daily_check = Column(Boolean, default=False)
    
    
class CreditUpdateSchedulerCheck(Base):
    __tablename__ = 'credit_update_scheduler_check'
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date)
    daily_check = Column(Boolean, default=False)
    
    
class CreditUsed(Base):
    __tablename__ = 'credit_used'
    credit_used_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    credit_used = Column(Integer)
    created_by = Column(Integer)
    created_date = Column(DateTime)
    modified_by = Column(Integer)
    modified_date = Column(DateTime)
    
    
class UserFacebookPages(Base):
    __tablename__ = 'user_facebook_pages'
    user_facebook_pages_id  = Column(Integer, primary_key=True, autoincrement=True)
    user_id =  Column(Integer)
    fb_page_id =  Column(BIGINT)
    fb_page_name =  Column(String(255))
    fb_page_access_token =  Column(String(500))
    user_access_token = Column(String(500))
        

class UserInstagramAccount(Base):
    __tablename__ = "user_instagram_account"
    user_instagram_account_id  = Column(Integer, primary_key=True, autoincrement=True)
    user_id =  Column(Integer)
    insta_page_id =  Column(BIGINT)
    insta_username =  Column(String(255))
    user_access_token =  Column(String(500))
    fb_page_name = Column(String(255))
    
    
    
class EmailValidation(Base):
    __tablename__ = "email_validation"
    email_validation_id = Column(Integer, primary_key = True, autoincrement = True)
    email = Column(String(255))
    otp = Column(Integer)
    created_date = Column(DateTime)
    password = Column(String(255))
    company_name = Column(String(255))
    username = Column(String(255))
    referral_code = Column(String(50))
    

class ReferralCodes(Base):
    __tablename__ = "referral_codes"
    referral_code_id = Column(Integer, primary_key=True, autoincrement=True)
    referral_user_id = Column(Integer)
    referral_code = Column(String(50))
    issued_date = Column(DateTime)
    expiration_date = Column(DateTime)
    active_status = Column(Boolean, default = False)
    credits_awarded = Column(Integer)
    created_by = Column(Integer)
    created_on = Column(DateTime)
    modified_by = Column(Integer)
    modified_on = Column(DateTime) 
    autofill_code_url = Column(String(255))
    
    referral_code_users_mapping = relationship('ReferralCodeUsersMapping', back_populates = 'referral_codes')
    
    

class ReferralCodeUsersMapping(Base):
    __tablename__ = 'referral_code_users_mapping'

    referral_code_users_id = Column(Integer, primary_key = True, autoincrement = True)
    user_id = Column(Integer)
    referral_code_id = Column(Integer, ForeignKey('referral_codes.referral_code_id'))
    created_by = Column(Integer)
    created_on = Column(DateTime)
    modified_by = Column(Integer)
    modified_on = Column(DateTime)
    
    referral_codes = relationship('ReferralCodes', back_populates = 'referral_code_users_mapping')
    
    
    
class ImageCount(Base):
    __tablename__ = "image_count"
    image_count_id = Column(Integer, primary_key = True, autoincrement = True)
    user_id = Column(Integer)
    mj_image_count = Column(Integer)
    upload_image_count = Column(Integer)
    created_by = Column(Integer)
    created_on = Column(Integer)



class UploadVideo(Base):
    __tablename__ = "upload_video"
    upload_video_id = Column(Integer, primary_key = True, autoincrement = True)
    title  = Column(String(100))
    description = Column(Text)
    fb_caption = Column(Text)
    insta_caption = Column(Text)
    video_filename = Column(String(200))
    thumbnail_filename = Column(String(200))
    created_by = Column(Integer)
    created_on = Column(DateTime)
    modified_by = Column(Integer)
    modified_on = Column(DateTime)
    is_deleted = Column(Boolean)
    deleted_date = Column(DateTime)
    status = Column(Integer)
    facebook = Column(String(1))
    instagram = Column(String(1))
    fb_video_id = Column(String(250))
    instagram_video_id = Column(String(250))
    image_overlay_text = Column(String(50))
    insta_cover_url = Column(String(500))
    original_thumbnail_filename = Column(String(150))

    user_tags = relationship('UserTags', back_populates = 'upload_video')
    


class UserTags(Base):
    __tablename__ = "user_tags"

    tag_id = Column(Integer, primary_key = True, autoincrement = True)
    tagged_video_id = Column(Integer, ForeignKey('upload_video.upload_video_id'))
    username = Column(String)
    created_date = Column(DateTime)
    created_by = Column(Integer)
    is_deleted = Column(Boolean)
    
    upload_video = relationship('UploadVideo', back_populates = 'user_tags')
    
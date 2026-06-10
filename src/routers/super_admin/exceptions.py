from src.exception import BadRequest
from src.routers.super_admin.constants import ErrorCode

class TemplateSaveException(BadRequest):
    DETAIL = ErrorCode.TEMPLATE_SAVE_ERROR

class PromoSaveException(BadRequest):
    DETAIL = ErrorCode.PROMO_SAVE_ERROR

class PromoCodeEmailException(BadRequest):
    DETAIL = ErrorCode.PROMO_CODE_EMAIL_ERROR

class UserPromoCodeApplyException(BadRequest):
    DETAIL = ErrorCode.USER_PROMO_APPLY_ERROR

class PromoCodeExistException(BadRequest):
    DETAIL = ErrorCode.PROMO_CODE_EXIST_ERROR
    

class UserPromoCodeException(BadRequest):
    DETAIL = ErrorCode.USER_PROMO_CODE_ERROR

class PromoCodeListException(BadRequest):
    DETAIL = ErrorCode.PROMO_CODE_LIST_ERROR

class PromoCodeUsedException(BadRequest):
    DETAIL = ErrorCode.PROMO_CODE_USED_ERROR

class InvalidPromoCodeException(BadRequest):
    DETAIL = ErrorCode.INVALID_PROMO_CODE

class SubscribedUsersException(BadRequest):
    DETAIL = ErrorCode.SUBSCRIBED_USER_ERROR

class MediaUploadException(BadRequest):
    DETAIL = ErrorCode.MEDIA_UPLOAD_ERROR

class InvalidVideoFormatException(BadRequest):
    DETAIL = ErrorCode.INVALID_VIDEO_FORMAT_ERROR

class InvalidThumbnailFormatException(BadRequest):
    DETAIL = ErrorCode.INVALID_THUMBNAIL_FORMAT_ERROR

class ProductUpdateException(BadRequest):
    DETAIL = ErrorCode.PRODUCT_UPDATE_ERROR

class TestimonialUpdateException(BadRequest):
    DETAIL = ErrorCode.TESTIMONIAL_UPDATE_ERROR

class SaveProductException(BadRequest):
    DETAIL = ErrorCode.SAVE_PRODUCT_ERROR

class SaveTestimonialException(BadRequest):
    DETAIL = ErrorCode.SAVE_TESTIMONIAL_ERROR

class VideoResolutionException(BadRequest):
    DETAIL = ErrorCode.VIDEO_RESOLUTION_ERROR

class VideoQualityException(BadRequest):
    DETAIL = ErrorCode.VIDEO_QUALITY_ERROR

class OrdersDetailException(BadRequest):
    DETAIL = ErrorCode.ORDER_DETAIL_ERROR
    
class GetUsersListException(BadRequest):
    DETAIL = ErrorCode.GET_USER_LIST_ERROR

class AddFreeCreditException(BadRequest):
    DETAIL = ErrorCode.ADD_FREE_CREDIT_ERROR
    

class GetCampaignListException(BadRequest):
    DETAIL = ErrorCode.GET_CAMPAIGN_LIST_ERROR
    
    
class TransferCampaignException(BadRequest):
    DETAIL = ErrorCode.TRANSFER_CAMPAIGN_EXCEPTION
    
    
class CampaignNotFoundException(BadRequest):
    DETAIL = ErrorCode.CAMPAIGN_NOT_FOUND
    
    
class ReferralCodeCreateException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_CREATE_ERROR
    

class ReferralCodeExistsException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_EXISTS_ERROR
    
    
class ExpirationDateException(BadRequest):
    DETAIL = ErrorCode.EXPIRATION_DATE_ERROR
    
    
class UserDoesNotFoundException(BadRequest):
    DETAIL = ErrorCode.USER_DOES_NOT_FOUND_ERROR
    

    

class ReferralCodeNotFoundException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_NOT_FOUND
    
    

class GetReferralCodeUsersException(BadRequest):
    DETAIL = ErrorCode.GET_REFERRAL_CODE_ERROR
    
    
class ReferralCodePatternException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_PATTERN_ERROR
    
    
class ReferralCodeTrackRevenueException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_TRACK_REVENUE_ERROR
    
    
class GetReferralCodeListException(BadRequest):
    DETAIL = ErrorCode.GET_REFERRAL_CODE_LIST_ERROR
    
    
class CancelReferralCodeListException(BadRequest):
    DETAIL = ErrorCode.CANCEL_REFERRAL_CODE_ERROR
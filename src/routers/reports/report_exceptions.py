from .constants import ErrorCode
from ...exception import BadRequest

class TotalUserCountException(BadRequest):
    DETAIL = ErrorCode.TOTAL_USER_COUNT_ERROR


class TotalCampaignCountException(BadRequest):
    DETAIL = ErrorCode.TOTAL_CAMPAIGN_COUNT_ERROR


class RecentUsersException(BadRequest):
    DETAIL = ErrorCode.RECENT_USERS_ERROR


class TodayUsersException(BadRequest):
    DETAIL = ErrorCode.TODAY_USERS_ERROR


class AllUsersException(BadRequest):
    DETAIL = ErrorCode.ALL_USERS_ERROR


class MonthWiseUserCountException(BadRequest):
    DETAIL = ErrorCode.MONTH_WISE_USER_COUNT_ERROR


class UserWiseCampaignCountException(BadRequest):
    DETAIL = ErrorCode.USER_WISE_CAMPAIGN_COUNT_ERROR


class DateWiseCampaignCountException(BadRequest):
    DETAIL = ErrorCode.DATE_WISE_CAMPAIGN_COUNT_ERROR


class DateWiseUserCountException(BadRequest):
    DETAIL = ErrorCode.DATE_WISE_USER_COUNT_ERROR
    
class TotalCreditUsedCountException(BadRequest):
    DETAIL = ErrorCode.TOTAL_CREDIT_USED_COUNT_ERROR
    
    
class GetTotalMJCountException(BadRequest):
    DETAIL = ErrorCode.GET_TOTAL_MJ_COUNT_ERROR
    

class GetTotalUploadCountException(BadRequest):
    DETAIL = ErrorCode.GET_TOTAL_UPLOAD_COUNT_ERROR
    

class GetDateWiseImageCountException(BadRequest):
    DETAIL = ErrorCode.GET_DATE_WISE_IMAGE_COUNT_ERROR
    
class GetUserWiseImageCountException(BadRequest):
    DETAIL = ErrorCode.GET_USER_WISE_IMAGE_COUNT_ERROR
    

class GetInfluencerReferralCodeListException(BadRequest):
    DETAIL = ErrorCode.GET_INFLUENCER_REFERRAL_CODE_LIST_ERROR
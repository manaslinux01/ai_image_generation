from .constants import ErrorCode
from ...exception import BadRequest


class CampaignNotFoundException(BadRequest):
    DETAIL=ErrorCode.CAMPAIGN_NOT_FOUND

class InvalidSocialMediaIdException(BadRequest):
    DETAIL=ErrorCode.INVALID_SOCIAL_MEDIA_ID

class SocialMediaNotSelectedException(BadRequest):
    DETAIL=ErrorCode.SOCIAL_MEDIA_NOT_SELECTED

class InvalidTweetContentException(BadRequest):
    DETAIL=ErrorCode.INVALID_TWEET_CONTENT

class InvalidFacebookContentException(BadRequest):
    DETAIL=ErrorCode.INVALID_FB_CONTENT

class InvalidInstagramContentException(BadRequest):
    DETAIL=ErrorCode.INVALID_INSTA_CONTENT

class CampaignExistsException(BadRequest):
    DETAIL=ErrorCode.CAMPAIGN_EXISTS_ERROR
    
class EditImageSavingException(BadRequest):
    DETAIL=ErrorCode.EDIT_IMAGE_SAVE_ERROR
    
class ImageConversionException(BadRequest):
    DETAIL=ErrorCode.IMAGE_CONVERSION_ERROR
    
class OptionalInfoException(BadRequest):
    DETAIL=ErrorCode.OPTIONAL_INFO_ERROR

class CampaignListException(BadRequest):
    DETAIL=ErrorCode.CAMPAIGN_LIST_ERROR

class CampaignDetailsException(BadRequest):
    DETAIL=ErrorCode.CAMPAIGN_DETAILS_ERROR

class CampaignDeletionException(BadRequest):
    DETAIL = ErrorCode.CAMPAIGN_DELETE_ERROR
    
class AddColorException(BadRequest):
    DETAIL = ErrorCode.ADD_COLOR_ERROR
    
class RetrieveColorException(BadRequest):
    DETAIL = ErrorCode.RETRIEVE_COLOR_ERROR
    
class ImageListShowException(BadRequest):
    DETAIL = ErrorCode.IMAGE_SHOW_ERROR
    
class AddPostException(BadRequest):
    DETAIL = ErrorCode.ADD_POST_ERROR

class DeletePostException(BadRequest):
    DETAIL = ErrorCode.DELETE_POST_ERROR
    
class EditPostException(BadRequest):
    DETAIL = ErrorCode.EDIT_POST_ERROR
    
class DownloadCampaignException(BadRequest):
    DETAIL = ErrorCode.DOWNLOAD_CAMPAIGN_ERROR

class CampaignFileCreationException(BadRequest):
    DETAIL = ErrorCode.CAMPAIGN_FILE_CREATION_ERROR

class S3DownloadException(BadRequest):
    DETAIL = ErrorCode.S3_DOWNLOAD_ERROR

class ShowCampaignInfoException(BadRequest):
    DETAIL = ErrorCode.SHOW_CAMPAIGN_INFO_ERROR
    
class StartCampaignException(BadRequest):
    DETAIL = ErrorCode.START_CAMPAIGN_ERROR
    
class EditCampaignInfoException(BadRequest):
    DETAIL = ErrorCode.EDIT_CAMPAIGN_ERROR
    
class ImagePathException(BadRequest):
    DETAIL = ErrorCode.IMAGE_PATH_ERROR
    
class CampaignPostDetailException(BadRequest):
    DETAIL = ErrorCode.POST_DETAIL_ERROR
    
class CampaignPostListException(BadRequest):
    DETAIL = ErrorCode.POST_LIST_ERROR
    
class ProductInformationException(BadRequest):
    DETAIL = ErrorCode.FETCH_PRODUCTINFORMATION_ERROR
    
class ShowPostInfoException(BadRequest):
    DETAIL = ErrorCode.SHOW_POST_INFO_ERROR
    
class FileExtensionException(BadRequest):
    DETAIL = ErrorCode.FILE_EXTENSION_ERROR
    
class GenerateThumbnailException(BadRequest):
    DETAIL = ErrorCode.THUMBNAIL_GENERATION_ERROR
class UploadImageToS3Exception(BadRequest):
    DETAIL = ErrorCode.S3_UPLOAD_IMAGE_ERROR
    
class UploadImageException(BadRequest):
    DETAIL = ErrorCode.IMAGE_UPLOAD_ERROR
    
class PostNotFoundException(BadRequest):
    DETAIL = ErrorCode.POST_NOT_FOUND

class ScheduledTimeException(BadRequest):
    DETAIL = ErrorCode.SCHEDULE_TIME_ERROR

class CloneCampaignException(BadRequest):
    DETAIL = ErrorCode.CLONE_CAMPAIGN_ERROR

class InvalidStatusException(BadRequest):
    DETAIL = ErrorCode.INVALID_STATUS_ERROR

class InvalidCampaignStatusException(BadRequest):
    DETAIL = ErrorCode.INVALID_CAMPAIGN_STATUS_ERROR

class InvalidPostStatusException(BadRequest):
    DETAIL = ErrorCode.INVALID_POST_STATUS_ERROR

class NoSubscriptionException(BadRequest):
    DETAIL = ErrorCode.NO_SUBSCRIPTION_PLAN_ERROR

class LowCreditAvailabilityException(BadRequest):
    DETAIL = ErrorCode.LOW_CREDIT_AVAILABILITY_ERROR

class AvailableCreditsException(BadRequest):
    DETAIL = ErrorCode.AVAILABLE_CREDITS_ERROR

class CaptureCreditException(BadRequest):
    DETAIL = ErrorCode.CAPTURE_CREDIT_ERROR
    
class PostingException(BadRequest):
    DETAIL = ErrorCode.POSTING_ERROR
    
class StopSchedulingException(BadRequest):
    DETAIL = ErrorCode.STOP_SCHEDULED_POST_ERROR
class OriginalImageException(BadRequest):
    DETAIL = ErrorCode.GET_ORIGINAL_IMAGE_ERROR

class NoPostDownloadException(BadRequest):
    DETAIL = ErrorCode.NO_POST_DOWNLOAD_ERROR
    
    
class FBNotLinkedException(BadRequest):
    DETAIL = ErrorCode.FB_NOT_LINK_ERROR

class InstaNotLinkedException(BadRequest):
    DETAIL = ErrorCode.INSTA_NOT_LINK_ERROR

class TwitterNotLinkedException(BadRequest):
    DETAIL = ErrorCode.TWITTER_NOT_LINK_ERROR


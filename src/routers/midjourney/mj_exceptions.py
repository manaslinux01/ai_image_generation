from .constants import ErrorCode
from ...exception import BadRequest

class CampaignExistsException(BadRequest):
    DETAIL=ErrorCode.CAMPAIGN_EXISTS_ERROR

class ChatgptException(BadRequest):
    DETAIL=ErrorCode.CHATGPT_ERROR

class MidjourneyException(BadRequest):
    DETAIL=ErrorCode.MIDJOURNEY_ERROR

class DiscordException(BadRequest):
    DETAIL=ErrorCode.DISCORD_ERROR

class DiscordVersionException(BadRequest):
    DETAIL=ErrorCode.VERSION_ERROR
    
class DalleException(BadRequest):
    DETAIL=ErrorCode.DALLE_ERROR

class S3RetrivalException(BadRequest):
    DETAIL=ErrorCode.S3_RETRIVAL_ERROR

class Base64ConversionException(BadRequest):
    DETAIL=ErrorCode.BASE64_CONVERSION_ERROR

class S3UploadException(BadRequest):
    DETAIL=ErrorCode.S3_UPLOAD_ERROR

class MessageNotSentToDiscordException(BadRequest):
    DETAIL=ErrorCode.MESSAGE_NOT_SENT_TO_DISCORD_ERROR

class CampaignGenerationException(BadRequest):
    DETAIL=ErrorCode.GENERATE_CAMPAIGN_ERROR

class CaptionGenerationException(BadRequest):
    DETAIL = ErrorCode.GENERATE_CAPTION_ERROR

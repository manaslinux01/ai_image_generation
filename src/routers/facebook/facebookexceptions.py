from src.routers.facebook.constants import ErrorCode
from src.exception import BadRequest

class TokenException(BadRequest):
    DETAIL = ErrorCode.INVALID_TOKEN

class LinkFacebookException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_NOT_LINKED

class DatabaseUpdateException(BadRequest):
    DETAIL = ErrorCode.DATABASE_UPDATE_FAILED
    
class AccessTokenDecryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_DECRYPTION_ERROR

class AccessTokenEncryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_ENCRYPTION_ERROR

class AccessTokenUnavailableException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_INVALID_ERROR

class AccessTokenValidationException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_VALIDATION_ERROR

class ImageUrlException(BadRequest):
    DETAIL = ErrorCode.IMAGE_URL_INVALID_ERROR

class FBLengthExceedException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_LENGTH_EXCEED_ERROR
    
class FacebookException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_ERROR

class FBRetrievalException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_RETRIEVAL_ERROR
    
class FBUnlinkException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_UNLINK_ERROR
    
class FBLinkException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_LINK_ERROR
    
class UserFacebookPagesListException(BadRequest):
    DETAIL = ErrorCode.USER_FACEBOOK_PAGE_LIST_ERROR
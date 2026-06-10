from src.routers.instagram.constants import ErrorCode
from src.exception import BadRequest

class TokenException(BadRequest):
    DETAIL = ErrorCode.INVALID_TOKEN

class LinkInstagramException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_NOT_LINKED

class DatabaseUpdateException(BadRequest):
    DETAIL = ErrorCode.DATABASE_UPDATE_FAILED
    
class AccessTokenDecryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_DECRYPTION_ERROR

class AccessTokenEncryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_ENCRYPTION_ERROR

class AccessTokenValidationException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_VALIDATION_ERROR

class InstaLengthExceedException(BadRequest):
    DETAIL = ErrorCode.INSTA_LENGTH_EXCEED_ERROR

class InstagramException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_ERROR

class InstaRetrievalException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_RETRIEVAL_ERROR

class InstaUnlinkException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_UNLINK_ERROR
    
class InstaLinkException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_LINK_ERROR
    
class UserInstagramAccountListException(BadRequest):
    DETAIL = ErrorCode.USER_INSTAGRAM_LIST_ERROR
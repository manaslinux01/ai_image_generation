from src.routers.twitter.constants import ErrorCode
from src.exception import BadRequest

class TokenException(BadRequest):
    DETAIL = ErrorCode.INVALID_TOKEN

class LinkTwitterException(BadRequest):
    DETAIL = ErrorCode.TWITTER_NOT_LINKED

class AccessTokenDecryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_DECRYPTION_ERROR 

class AccessTokenEncryptionException(BadRequest):
    DETAIL = ErrorCode.ACCESS_TOKEN_ENCRYPTION_ERROR 

class TwitterPostingException(BadRequest):
    DETAIL = ErrorCode.TWITTER_POSTING_ERROR

class TwitterLengthExceedException(BadRequest):
    DETAIL = ErrorCode.TWITTER_LENGTH_EXCEED_ERROR 

class TwitterAuthorizationException(BadRequest):
    DETAIL = ErrorCode.TWITTER_AUTHORIZATION_ERROR

class OauthTokenException(BadRequest):
    DETAIL = ErrorCode.OAUTH_TOKEN_ERROR

class TwitterRedirectException(BadRequest):
    DETAIL = ErrorCode.TWITTER_REDIRECT_ERROR

class TwitterUnlinkException(BadRequest):
    DETAIL = ErrorCode.TWITTER_UNLINK_ERROR

class TwitterConnectionException(BadRequest):
    DETAIL = ErrorCode.TWITTER_CONNECTION_ERROR

class TwitterPostURLException(BadRequest):
    DETAIL = ErrorCode.TWITTER_URL_ERROR
    

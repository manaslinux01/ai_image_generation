from .constants import ErrorCode
from ...exception import BadRequest, NotAuthenticated, PermissionDenied


class SignUpException(BadRequest):
    DETAIL=ErrorCode.SIGNUP_ERROR
    
    
class UserTakenException(BadRequest):
    DETAIL = ErrorCode.USER_TAKEN

class CompanyTakenException(BadRequest):
    DETAIL=ErrorCode.COMPANY_TAKEN

class LoginException(BadRequest):
    DETAIL=ErrorCode.LOGIN_ERROR


class EmailIncorrectException(BadRequest):
    DETAIL=ErrorCode.INVALID_EMAIL_CREDENTIALS


class PasswordIncorrectException(BadRequest):
    DETAIL=ErrorCode.INVALID_CREDENTIAL_ERROR

class PasswordInvalidException(BadRequest):
    DETAIL=ErrorCode.INVALID_CRITERIA
    
class DBConnectivityException(BadRequest):
    DETAIL=ErrorCode.DATABASE_CONNECTION_ERROR
    

class AuthRequiredException(NotAuthenticated):
    DETAIL = ErrorCode.AUTHENTICATION_REQUIRED


class AuthorizationFailedException(PermissionDenied):
    DETAIL = ErrorCode.AUTHORIZATION_FAILED


class InvalidTokenException(NotAuthenticated):
    DETAIL = ErrorCode.INVALID_TOKEN


class InvalidAuthorizationCodeException(NotAuthenticated):
    DETAIL = ErrorCode.INVALID_CODE


class InvalidAuthenticationSchemeException(NotAuthenticated):
    DETAIL = ErrorCode.INVALID_SCHEME


class InvalidCredentialsException(BadRequest):
    DETAIL = ErrorCode.INVALID_CREDENTIALS


class RefreshTokenNotValidException(NotAuthenticated):
    DETAIL = ErrorCode.REFRESH_TOKEN_NOT_VALID
    

class PasswordResetLinkExpiredException(BadRequest):
    DETAIL = ErrorCode.RESET_LINK_EXPIRED


class PasswordResetMailNotSendException(BadRequest):
    DETAIL = ErrorCode.RESET_MAIL_NOT_SEND
    

class InvalidTimestampException(BadRequest):
    DETAIL = ErrorCode.INVALID_TIMESTAMP_ERROR 
    
    
class UserNotFoundException(BadRequest):
    DETAIL = ErrorCode.USER_NOT_FOUND_ERROR 


class PasswordResetLinkUsedException(BadRequest):
    DETAIL = ErrorCode.RESET_LINK_USED


class InvalidUserException(BadRequest):
    DETAIL = ErrorCode.INVALID_USER_ERROR 


class SendPasswordResetLinkException(BadRequest):
    DETAIL = ErrorCode.SEND_RESET_LINK_ERROR


class PasswordResetException(BadRequest):
    DETAIL = ErrorCode.RESET_ERROR


class JWTVerificationException(BadRequest):
    DETAIL = ErrorCode.JWT_VERIFICATION_ERROR


class JWTAuthenticationException(BadRequest):
    DETAIL = ErrorCode.JWT_AUTHENTICATION_ERROR
    
class PROCESSISSUEEXCEPTION(BadRequest):
    DETAIL = ErrorCode.PROCESS_ERROR
    
class SubscriptionPlanExpiredException(BadRequest):
    DETAIL = ErrorCode.SUBSCRIPTION_PLAN_VALIDITY
    
class OldCreditException(BadRequest):
    DETAIL = ErrorCode.OLD_CREDIT_UPDATE
    
class GetRemainingCreditException(BadRequest):
    DETAIL = ErrorCode.GET_REMAINING_CREDIT_ERROR

class CreditRenewalException(BadRequest):
    DETAIL = ErrorCode.CREDIT_RENEWAL_ERROR
    
class CreditRenewalSchedulerException(BadRequest):
    DETAIL = ErrorCode.CREDIT_RENEWAL_SCHEDULER_ERROR
    
class CreditUpdateSchedulerException(BadRequest):
    DETAIL = ErrorCode.UPDATE_CREDIT_SCHEDULER_ERROR
    
    
    
class SendOTPException(BadRequest):
    DETAIL = ErrorCode.SEND_OTP_ERROR
    
    
class VerifyOTPException(BadRequest):
    DETAIL = ErrorCode.VERIFY_OTP_ERROR
    

class OTPExpiredException(BadRequest):
    DETAIL = ErrorCode.OTP_EXPIRED_ERROR
    

class OTPInvalidException(BadRequest):
    DETAIL = ErrorCode.INVALID_OTP_ERROR
    
class OldPasswordIncorrectException(BadRequest):
    DETAIL = ErrorCode.OLD_PASSWORD_INCORRECT_ERROR
    
    

class ReferralCodeExpiredException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_EXPIRED_ERROR

class ReferralCodeInvalidException(BadRequest):
    DETAIL = ErrorCode.REFERRAL_CODE_INVALID_ERROR
    
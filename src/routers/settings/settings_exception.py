from .constants import ErrorCode
from ...exception import BadRequest


class S3UploadException(BadRequest):
    DETAIL=ErrorCode.S3_UPLOAD_ERROR

class UpdateProfilePictureException(BadRequest):
    DETAIL=ErrorCode.UPDATE_PROFILE_PIC_ERROR

class UserDetailsException(BadRequest):
    DETAIL=ErrorCode.GET_USER_DETAILS_ERROR

class CompanyDoesNotExistException(BadRequest):
    DETAIL=ErrorCode.COMPANY_NOT_FOUND_ERROR

class UpdateException(BadRequest):
    DETAIL=ErrorCode.UPDATE_SETTINGS_ERROR
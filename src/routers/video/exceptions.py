from src.routers.video.constants import ErrorCode
from src.exception import BadRequest
from fastapi import HTTPException

class UploadVideoException(BadRequest):
    DETAIL = ErrorCode.UPLOAD_VIDEO_ERROR


class GetUploadVideoListException(BadRequest):
    DETAIL = ErrorCode.GET_UPLOAD_VIDEO_LIST_ERROR


class VideoNotFoundException(BadRequest):
    DETAIL = ErrorCode.VIDEO_NOT_FOUND_ERROR


class DeleteUploadVideoListException(BadRequest):
    DETAIL = ErrorCode.DELETE_UPLOAD_VIDEO_ERROR


class EditUploadVideoListException(BadRequest):
    DETAIL = ErrorCode.EDIT_UPLOAD_VIDEO_ERROR


class GetUploadVideoException(BadRequest):
    DETAIL = ErrorCode.GET_UPLOAD_VIDEO_ERROR


class GenerateVideoCaptionException(BadRequest):
    DETAIL = ErrorCode.GENERATE_CAPTION_ERROR


class FacebookNotLinkedException(BadRequest):
    DETAIL = ErrorCode.FACEBOOK_NOT_LINK_ERROR


class InstagramNotLinkedException(BadRequest):
    DETAIL = ErrorCode.INSTAGRAM_NOT_LINK_ERROR


class VideoPublishException(BadRequest):
    DETAIL = ErrorCode.VIDEO_PUBLISH_ERROR


class FBVideoPublishException(BadRequest):
    DETAIL = ErrorCode.FB_VIDEO_PUBLISH_ERROR



class InvalidUsernameException(HTTPException):
    def __init__(self, error: str):
        detail = error
        super().__init__(status_code=400, detail=detail)
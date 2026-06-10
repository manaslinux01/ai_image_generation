from src.exception import BadRequest
from src.routers.home.constants import ErrorCode

class ProductDetailsException(BadRequest):
    DETAIL = ErrorCode.PRODUCT_DETAILS_ERROR

class TestimonialDetailsException(BadRequest):
    DETAIL = ErrorCode.TESTIMONIAL_DETAILS_ERROR
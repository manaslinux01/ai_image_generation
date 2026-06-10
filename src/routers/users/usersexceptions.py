from src.routers.users.constants import Errorcode
from src. exception import BadRequest

class UserCountException(BadRequest):
    DETAIL=Errorcode.USER_COUNT_ERROR
    
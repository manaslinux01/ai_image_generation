from fastapi import Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from datetime import datetime
from ... import functions
from ... import logger_setup
from .authexceptions import AuthRequiredException, InvalidAuthenticationSchemeException, InvalidTokenException, \
InvalidAuthorizationCodeException, JWTAuthenticationException, JWTVerificationException
import io

logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()

class JWTBearer(HTTPBearer):
    def __init__(self, auto_error: bool = True):
        super(JWTBearer, self).__init__(auto_error=auto_error)

    async def __call__(self, request: Request):
        try:
            try:
                credentials: HTTPAuthorizationCredentials = await super(JWTBearer, self).__call__(request)
            except Exception as error:
                logger.error(f"Error while fetching credentials: {error}")                
                raise AuthRequiredException()
            
            if credentials:
                if credentials.scheme != "Bearer":
                    logger.error(f"Expected Bearer scheme but got {credentials.scheme}")
                    raise InvalidAuthenticationSchemeException()
                if not self.verify_jwt(credentials.credentials):
                    logger.error("Received an invalid token")
                    raise InvalidTokenException()
                return credentials.credentials
            else:
                raise InvalidAuthorizationCodeException()
        except AuthRequiredException as error:
            raise AuthRequiredException()
        except InvalidAuthenticationSchemeException as error:
            raise InvalidAuthenticationSchemeException()
        except InvalidTokenException as error:
            raise InvalidTokenException()
        except InvalidAuthorizationCodeException as error:
            raise InvalidAuthorizationCodeException()
        except Exception as error:
            logger.error(f"Error: {error}")
            raise JWTAuthenticationException()
        finally:
            current_time_utc = datetime.now()
            log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
            s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)

    def verify_jwt(self, jwtoken: str) -> bool:
        is_token_valid: bool = False
        try:
            try:
                payload = functions.decode_jwt(jwtoken)
            except Exception:
                payload = None
            if payload:
                is_token_valid = True
            return is_token_valid
        except Exception as error:
            logger.error(f"Error: {error}")
            raise JWTVerificationException()
        finally:
            current_time_utc = datetime.now()
            log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
            s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)
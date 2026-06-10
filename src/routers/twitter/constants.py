class ErrorCode:
    INVALID_TOKEN = "Invalid or expired social media token and keys"
    TWITTER_NOT_LINKED = "Please link your X(Twitter) account before posting"
    ACCESS_TOKEN_DECRYPTION_ERROR = "Error while decrypting social media keys"
    ACCESS_TOKEN_ENCRYPTION_ERROR = "Error while encrypting social media keys"
    TWITTER_POSTING_ERROR = "Error while posting to X(Twitter)"
    TWITTER_LENGTH_EXCEED_ERROR = "Your tweet caption must be lesser than 280 characters"
    TWITTER_AUTHORIZATION_ERROR = "Error while authorizing X(Twitter)"
    OAUTH_TOKEN_ERROR = "Authorization not received from X(Twitter)"
    TWITTER_REDIRECT_ERROR = "Error while redirecting from X(Twitter)"
    TWITTER_UNLINK_ERROR = "Error while unlinking X(Twitter) account"
    TWITTER_CONNECTION_ERROR = "Error while connecting X(Twitter)"
    TWITTER_URL_ERROR = "Error while getting tweet URL"
   
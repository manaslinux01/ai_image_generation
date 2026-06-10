from src.exception import BadRequest
from src.routers.stripe.constants import ErrorCode

class ClientSecretException(BadRequest):
    DETAIL = ErrorCode.CLIENT_SECRET_ERROR
    
class UserNotFoundException(BadRequest):
    DETAIL = ErrorCode.USER_NOT_FOUND
    
class GenerateOrderIdException(BadRequest):
    DETAIL = ErrorCode.GENERATE_ORDER_ID
    
class PlanDetailsException(BadRequest):
    DETAIL = ErrorCode.PLAN_DETAIL_ERROR
    
class OrderStatusException(BadRequest):
    DETAIL = ErrorCode.ORDER_STATUS_ERROR
    
class OrderRetrieveException(BadRequest):
    DETAIL = ErrorCode.RETRIEVE_ORDER_DETAILS_ERROR
    
class PaymentDetailsListException(BadRequest):
    DETAIL = ErrorCode.PAYMENT_DETAILS_ERROR
    
class PaymentCaptureException(BadRequest):
    DETAIL = ErrorCode.PAYMENT_CAPTURE_ERROR
    
class CreateSubscriptionException(BadRequest):
    DETAIL = ErrorCode.CREATE_SUBSCRIPTION_ERROR
    
class ProductDetailException(BadRequest):
    DETAIL = ErrorCode.PRODUCT_DETAIL_ERROR
    
class ProductSubscriptionException(BadRequest):
    DETAIL = ErrorCode.PRODUCT_SUBSCRIPTION_ERROR
    
class ExistingSubscriptionException(BadRequest):
    DETAIL = ErrorCode.EXISTING_SUBSCRIPTION_ERROR
    
class AddSubscriptionException(BadRequest):
    DETAIL = ErrorCode.ADD_SUBSCRIPTION_ERROR
    
class DateConversionException(BadRequest):
    DETAIL = ErrorCode.DATE_CONVERSION_ERROR
    
class UpgradePlanException(BadRequest):
    DETAIL = ErrorCode.UPGRADE_DOWNGRADE_ERROR
    
class ProductIdException(BadRequest):
    DETAIL = ErrorCode.PRODUCT_ID_ERROR
    
class UpdatePlanValidityException(BadRequest):
    DETAIL = ErrorCode.UPDATE_PLAN_VALIDITY_ERROR
    
class CurrentPlanException(BadRequest):
    DETAIL = ErrorCode.CURRENT_PLAN_ERROR
    
class ViewCurrentPlanException(BadRequest):
    DETAIL = ErrorCode.VIEW_CURRENT_PLAN_ERROR
    
class BillingAddressException(BadRequest):
    DETAIL = ErrorCode.FETCH_BILLING_ADDRESS_ERROR
    
class InvalidEmailException(BadRequest):
    DETAIL = ErrorCode.INVALID_EMAIL_ERROR
    
class UpdatePaymentDetailsException(BadRequest):
    DETAIL = ErrorCode.PAYMENT_DETAILS_ERROR
    
class CancelPlanException(BadRequest):
    DETAIL = ErrorCode.CANCEL_PLAN_ERROR
    
class NoCurrentPlanException(BadRequest):
    DETAIL = ErrorCode.NO_CURRENT_PLAN_ERROR

class CancelFreeTireException(BadRequest):
    DETAIL = ErrorCode.CANCEL_FREE_TIRE_ERROR

class ChangeBillingAddressException(BadRequest):
    DETAIL = ErrorCode.CHANGE_ADDRESS_ERROR
    
class DownloadInvoiceException(BadRequest):
    DETAIL = ErrorCode.DOWNLOAD_INVOICE_ERROR
    
class AssignCreditException(BadRequest):
    DETAIL = ErrorCode.ASSIGN_CREDIT_ERROR
    
class EmailInvoiceException(BadRequest):
    DETAIL = ErrorCode.EMAIL_INVOICE_ERROR
    
class InvoiceUrlException(BadRequest):
    DETAIL = ErrorCode.INVOICE_URL_ERROR
    
class InsertCreditDatabaseException(BadRequest):
    DETAIL = ErrorCode.INSERT_DATABASE_ERROR
    
    
class DownloadReceiptException(BadRequest):
    DETAIL = ErrorCode.DOWNLOAD_RECEIPT_ERROR
    
class RetrieveReceiptException(BadRequest):
    DETAIL = ErrorCode.GET_RECEIPT_URL_ERROR

class RetrieveInvoiceException(BadRequest):
    DETAIL = ErrorCode.GET_INVOICE_URL_ERROR
    
class OrdersAndCreditAddException(BadRequest):
    DETAIL = ErrorCode.CREDIT_ADD_ERROR
    
class RecurringPaymentSchedulerException(BadRequest):
    DETAIL = ErrorCode.RECURRING_PAYMENT_SCHEDULER_ERROR
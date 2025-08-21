"""Constants for csg_client

中文：
- 本文件为南网在线 App/Web 接口所需的常量与枚举定义集合。
- 包含基地址、加密参数、登录类型/二维码类型、响应码、序列化字段名等。
"""

from enum import Enum

BASE_PATH_WEB = "https://95598.csg.cn/ucs/ma/wt/"  # 网上营业厅（Web）前缀
BASE_PATH_APP = "https://95598.csg.cn/ucs/ma/zt/"  # 南网在线 App 前缀（主要使用）

# https://95598.csg.cn/js/app.1.6.177.1667607288138.js
PARAM_KEY = "cOdHFNHUNkZrjNaN".encode("utf8")  # AES-CBC 密钥（来自前端 JS）
PARAM_IV = "oMChoRLZnTivcQyR".encode("utf8")   # AES-CBC 初始向量（来自前端 JS）
LOGON_CHANNEL_ONLINE_HALL = "3"  # web
LOGON_CHANNEL_HANDHELD_HALL = "4"  # app
RESP_STA_SUCCESS = "00"
RESP_STA_EMPTY_PARAMETER = "01"
RESP_STA_SYSTEM_ERROR = "02"
RESP_STA_NO_LOGIN = "04"
RESP_STA_QR_NOT_SCANNED = "09"
SESSION_KEY_LOGIN_TYPE = "10"


class LoginType(str, Enum):
    """Login type from JS

    中文：登录方式类型枚举，对应接口中的 `credType`。
    """

    LOGIN_TYPE_SMS = "11"
    LOGIN_TYPE_PWD_AND_SMS = "1011"
    LOGIN_TYPE_WX_QR = "20"
    LOGIN_TYPE_ALI_QR = "21"
    LOGIN_TYPE_CSG_QR = "30"


class QRCodeType(str, Enum):
    """QR code type used in creation API

    中文：二维码登录所用的渠道类型。
    """

    QR_CSG = "app"
    QR_WECHAT = "wechat"
    QR_ALIPAY = "alipay"


LOGIN_TYPE_TO_QR_CODE_TYPE = {
    LoginType.LOGIN_TYPE_CSG_QR: QRCodeType.QR_CSG,
    LoginType.LOGIN_TYPE_WX_QR: QRCodeType.QR_WECHAT,
    LoginType.LOGIN_TYPE_ALI_QR: QRCodeType.QR_ALIPAY,
}

AREACODE_FALLBACK = AREACODE_GUANGDONG = "030000"  # 默认地区码：广东（接口要求）

# https://95598.csg.cn/js/chunk-31aec193.1.6.177.1667607288138.js
CREDENTIAL_PUBKEY = (
    "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQD1RJE6GBKJlFQvTU6g0ws9R"
    "+qXFccKl4i1Rf4KVR8Rh3XtlBtvBxEyTxnVT294RVvYz6THzHGQwREnlgdkjZyGBf7tmV2CgwaHF+ttvupuzOmRVQ"
    "/difIJtXKM+SM0aCOqBk0fFaLiHrZlZS4qI2/rBQN8VBoVKfGinVMM+USswwIDAQAB"
)

# the value of these login types are the same as the enum above
# however they're not programmatically linked in the source code
# use them as seperated parameters for now
# 中文：以下常量与枚举值一致，但在原 JS 中并未编程绑定，这里独立给出以避免耦合
LOGIN_TYPE_PHONE_CODE = "11"
LOGIN_TYPE_PHONE_PWD_CODE = "1011"
SEND_MSG_TYPE_VERIFICATION_CODE = "1"
VERIFICATION_CODE_TYPE_LOGIN = "1"

# https://95598.csg.cn/js/chunk-49c87982.1.6.177.1667607288138.js
RESP_STA_QR_TIMEOUT = "00010001"

# from packet capture
RESP_STA_LOGIN_WRONG_CREDENTIAL = "00010002"

QR_EXPIRY_SECONDS = 300  # 二维码有效期（秒）

# account object serialisation and deserialisation
ATTR_ACCOUNT_NUMBER = "account_number"
ATTR_AREA_CODE = "area_code"
ATTR_ELE_CUSTOMER_ID = "ele_customer_id"
ATTR_METERING_POINT_ID = "metering_point_id"
ATTR_METERING_POINT_NUMBER = "metering_point_number"
ATTR_ADDRESS = "address"
ATTR_USER_NAME = "user_name"
ATTR_AUTH_TOKEN = "auth_token"
ATTR_LOGIN_TYPE = "login_type"

# JSON/Headers used in raw APIs
HEADER_X_AUTH_TOKEN = "x-auth-token"
HEADER_CUST_NUMBER = "custNumber"
JSON_KEY_STA = "sta"
JSON_KEY_MESSAGE = "message"
JSON_KEY_CUST_NUMBER = "custNumber"
JSON_KEY_DATA = "data"
JSON_KEY_LOGON_CHAN = "logonChan"
JSON_KEY_SMS_CODE = "code"
JSON_KEY_CRED_TYPE = "credType"
JSON_KEY_AREA_CODE = "areaCode"
JSON_KEY_PARAM = "param"
JSON_KEY_ACCT_ID = "acctId"
JSON_KEY_ELE_CUST_ID = "eleCustId"
JSON_KEY_METERING_POINT_ID = "meteringPointId"
JSON_KEY_METERING_POINT_NUMBER = "meteringPointNumber"
JSON_KEY_YEAR_MONTH = "yearMonth"

# for wrapper functions
WF_ATTR_LADDER = "ladder"
WF_ATTR_LADDER_START_DATE = "start_date"
WF_ATTR_LADDER_REMAINING_KWH = "remaining_kwh"
WF_ATTR_LADDER_TARIFF = "tariff"

WF_ATTR_DATE = "date"
WF_ATTR_MONTH = "month"
WF_ATTR_CHARGE = "charge"
WF_ATTR_KWH = "kwh"

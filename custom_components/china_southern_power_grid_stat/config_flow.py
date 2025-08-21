# -*- coding: utf-8 -*-
"""
Config flow for China Southern Power Grid Statistics integration.
Steps:
1. User input account credentials (username and password), the validity of credential verified
2. Get all electricity accounts linked to the user account, let user select one of them
3. Get the rest of needed parameters and save the config entries

中文说明：
- 本文件实现 Home Assistant 自定义集成的配置流程（Config Flow 与 Options Flow）。
- 支持多种登录方式（短信、短信+密码、南网/微信/支付宝扫码），登录后可在“选项”中添加多个缴费号。
- 登录成功后会将 `auth_token` 与绑定的缴费号信息持久化到配置条目中；登录过期时走重认证流程。
"""
from __future__ import annotations

import copy
import logging
import time
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import ConfigEntryAuthFailed
from requests import RequestException

from .const import (
    ABORT_ALL_ADDED,
    ABORT_NO_ACCOUNT,
    CONF_ACCOUNT_NUMBER,
    CONF_ACTION,
    CONF_AUTH_TOKEN,
    CONF_ELE_ACCOUNTS,
    CONF_GENERAL_ERROR,
    CONF_NOTIFY_ON_TODAY_DATA,
    CONF_LOGIN_TYPE,
    CONF_REFRESH_QR_CODE,
    CONF_SETTINGS,
    CONF_SMS_CODE,
    CONF_UPDATE_INTERVAL,
    CONF_UPDATED_AT,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    ERROR_CANNOT_CONNECT,
    ERROR_INVALID_AUTH,
    ERROR_QR_NOT_SCANNED,
    ERROR_UNKNOWN,
    LOGIN_TYPE_TO_QR_APP_NAME,
    STEP_ADD_ACCOUNT,
    STEP_ALI_QR_LOGIN,
    STEP_CSG_QR_LOGIN,
    STEP_INIT,
    STEP_QR_LOGIN,
    STEP_SETTINGS,
    STEP_SMS_LOGIN,
    STEP_SMS_PWD_LOGIN,
    STEP_USER,
    STEP_VALIDATE_SMS_CODE,
    STEP_WX_QR_LOGIN,
)
from .csg_client import (
    LOGIN_TYPE_TO_QR_CODE_TYPE,
    CSGClient,
    CSGElectricityAccount,
    InvalidCredentials,
    LoginType,
)

_LOGGER = logging.getLogger(__name__)


class CSGConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for China Southern Power Grid Statistics.

    中文：配置流程入口。负责：
    - 引导用户选择登录方式
    - 处理短信/密码验证与二维码登录
    - 持久化认证信息与初始化配置结构
    - 触发重认证（reauth）时的更新逻辑
    """

    VERSION = 1
    _reauth_entry: config_entries.ConfigEntry | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return CSGOptionsFlowHandler(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """
        Handle the initial step.
        Let user choose the login method.
        """
        # 中文：首步仅展示登录方式菜单，不做实际校验
        self.context["user_data"] = {}
        return self.async_show_menu(
            step_id=STEP_USER,
            menu_options=[
                STEP_SMS_LOGIN,
                STEP_SMS_PWD_LOGIN,
                STEP_CSG_QR_LOGIN,
                STEP_WX_QR_LOGIN,
                STEP_ALI_QR_LOGIN,
            ],
        )

    async def async_step_sms_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle SMS login step."""
        if user_input is None:
            # initial step, need phone number to send SMS code
            return self.async_show_form(
                step_id=STEP_SMS_LOGIN,
                data_schema=vol.Schema(
                    {
                        # TODO hardcoded string, should be a reference to strings.json?
                        vol.Required(CONF_USERNAME): vol.All(
                            str, vol.Length(min=11, max=11), msg="请输入11位手机号"
                        )
                    }
                ),
            )
        self.context["user_data"][CONF_USERNAME] = user_input[CONF_USERNAME]
        self.context["user_data"][CONF_PASSWORD] = ""
        self.context["user_data"][CONF_LOGIN_TYPE] = LoginType.LOGIN_TYPE_SMS
        return await self.async_step_validate_sms_code()

    async def async_step_sms_pwd_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle SMS and password login step."""
        if user_input is None:
            return self.async_show_form(
                step_id=STEP_SMS_PWD_LOGIN,
                data_schema=vol.Schema(
                    {
                        vol.Required(CONF_USERNAME): vol.All(
                            str, vol.Length(min=11, max=11), msg="请输入11位手机号"
                        ),
                        vol.Required(CONF_PASSWORD): vol.All(
                            str, vol.Length(min=8, max=16), msg="请输入8-16位登陆密码"
                        ),  # as shown on CSG web login page
                    }
                ),
            )
        self.context["user_data"][CONF_USERNAME] = user_input[CONF_USERNAME]
        self.context["user_data"][CONF_PASSWORD] = user_input[CONF_PASSWORD]
        self.context["user_data"][CONF_LOGIN_TYPE] = LoginType.LOGIN_TYPE_PWD_AND_SMS
        return await self.async_step_validate_sms_code()

    async def async_step_validate_sms_code(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle SMS code validation step, for both SMS and SMS+password login.

        中文：
        - 第一次进入：发送短信验证码，并展示输入框
        - 第二次进入：校验验证码（若选择了“短信+密码”，则同时校验密码）
        """
        schema = vol.Schema(
            {
                vol.Required(CONF_SMS_CODE): vol.All(
                    str, vol.Length(min=6, max=6), msg="请输入6位短信验证码"
                ),
            }
        )
        client: CSGClient = CSGClient()
        username = self.context["user_data"][CONF_USERNAME]

        if user_input is None:
            await self.check_and_set_unique_id(username)
            errors = {}
            error_detail = ""
            try:
                await self.hass.async_add_executor_job(
                    client.api_send_login_sms, username
                )
            except RequestException:
                errors[CONF_GENERAL_ERROR] = ERROR_CANNOT_CONNECT
            except Exception as ge:
                _LOGGER.exception("Unexpected exception when sending sms code")
                errors[CONF_GENERAL_ERROR] = ERROR_UNKNOWN
                error_detail = str(ge)
            else:
                return self.async_show_form(
                    step_id=STEP_VALIDATE_SMS_CODE,
                    data_schema=schema,
                    description_placeholders={"phone_no": username},
                )
            return self.async_show_form(
                step_id=STEP_VALIDATE_SMS_CODE,
                data_schema=schema,
                errors=errors,
                description_placeholders={"error_detail": error_detail},
            )

        # sms code is present, validate with api
        password = self.context["user_data"][CONF_PASSWORD]
        login_type: LoginType = self.context["user_data"][CONF_LOGIN_TYPE]
        sms_code = user_input[CONF_SMS_CODE]

        errors = {}
        error_detail = ""
        try:
            if login_type == LoginType.LOGIN_TYPE_SMS:
                auth_token = await self.hass.async_add_executor_job(
                    client.api_login_with_sms_code,
                    username,
                    sms_code,
                )
            elif login_type == LoginType.LOGIN_TYPE_PWD_AND_SMS:
                auth_token = await self.hass.async_add_executor_job(
                    client.api_login_with_password_and_sms_code,
                    username,
                    password,
                    sms_code,
                )
            else:
                raise ValueError(
                    f"Invalid login type for step {STEP_VALIDATE_SMS_CODE}: {login_type}"
                )
        except RequestException:
            errors[CONF_GENERAL_ERROR] = ERROR_CANNOT_CONNECT
        except InvalidCredentials as ice:
            errors[CONF_GENERAL_ERROR] = ERROR_INVALID_AUTH
            error_detail = str(ice)
        except Exception as ge:
            _LOGGER.exception("Unexpected exception during login validation")
            errors[CONF_GENERAL_ERROR] = ERROR_UNKNOWN
            error_detail = str(ge)
        else:
            return await self.create_or_update_config_entry(
                auth_token, login_type, password, username
            )
        return self.async_show_form(
            step_id=STEP_VALIDATE_SMS_CODE,
            data_schema=schema,
            errors=errors,
            description_placeholders={"error_detail": error_detail},
        )

    async def async_step_csg_qr_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """CSG APP QR Login"""
        self.context["user_data"][CONF_LOGIN_TYPE] = LoginType.LOGIN_TYPE_CSG_QR
        return await self.async_step_qr_login()

    async def async_step_wx_qr_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """WeChat QR Login"""
        self.context["user_data"][CONF_LOGIN_TYPE] = LoginType.LOGIN_TYPE_WX_QR
        return await self.async_step_qr_login()

    async def async_step_ali_qr_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """AliPay QR Login"""
        self.context["user_data"][CONF_LOGIN_TYPE] = LoginType.LOGIN_TYPE_ALI_QR
        return await self.async_step_qr_login()

    async def async_step_qr_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle QR code login step."""
        client: CSGClient = CSGClient()
        if user_input is None:
            # 中文：创建二维码并展示；用户扫码完成后点击下一步
            login_type = self.context["user_data"][CONF_LOGIN_TYPE]
            login_id, image_link = await self.hass.async_add_executor_job(
                client.api_create_login_qr_code, LOGIN_TYPE_TO_QR_CODE_TYPE[login_type]
            )
            self.context["user_data"]["login_id"] = login_id
            self.context["user_data"]["image_link"] = image_link
            return self.async_show_form(
                step_id=STEP_QR_LOGIN,
                data_schema=vol.Schema(
                    {vol.Required(CONF_REFRESH_QR_CODE, default=False): bool}
                ),
                description_placeholders={
                    "description": f"<p>使用{LOGIN_TYPE_TO_QR_APP_NAME[login_type]}扫码登录。登录完成后，点击下一步。"
                    f'</p><img src="{image_link}" alt="QR code" style="width: 200px;"/>',
                },
            )
        if user_input[CONF_REFRESH_QR_CODE]:
            return await self.async_step_qr_login()
        return await self.async_step_validate_qr_login()

    async def async_step_validate_qr_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Get QR scan status after user has scanned the code.

        中文：检查扫码状态。若已登录成功，提取 `x-auth-token` 并获取手机号作为唯一 ID。
        若未检测到扫码，回到上一步继续展示二维码。
        """
        client: CSGClient = CSGClient()
        login_type = self.context["user_data"][CONF_LOGIN_TYPE]
        login_id = self.context["user_data"]["login_id"]
        ok, auth_token = await self.hass.async_add_executor_job(
            client.api_get_qr_login_status, login_id
        )
        if ok:
            # for QR login, use mobile number as username
            client.set_authentication_params(auth_token)
            user_info = await self.hass.async_add_executor_job(client.api_get_user_info)
            username = user_info["mobile"]
            await self.check_and_set_unique_id(username)
            return await self.create_or_update_config_entry(
                auth_token, login_type, "", username
            )

        # scan not detected, return to previous step
        image_link = self.context["user_data"]["image_link"]
        return self.async_show_form(
            step_id=STEP_QR_LOGIN,
            data_schema=vol.Schema(
                {vol.Required(CONF_REFRESH_QR_CODE, default=False): bool}
            ),
            errors={CONF_GENERAL_ERROR: ERROR_QR_NOT_SCANNED},
            # had to do this because strings.json conflicts with html tags
            description_placeholders={
                "description": f"<p>使用{LOGIN_TYPE_TO_QR_APP_NAME[login_type]}扫码登录。登录完成后，点击下一步。</p>"
                f'<img src="{image_link}" alt="QR code" style="width: 200px;"/>',
            },
        )

    async def check_and_set_unique_id(self, username: str):
        """set unique id for the config entry, abort if already configured.

        中文：使用手机号码作为唯一 ID，若已存在则直接中止配置流程（避免重复添加）。
        """
        # TODO: username (mobile) may not be the best unique id
        unique_id = f"CSG-{username}"
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()

    async def create_or_update_config_entry(
        self, auth_token, login_type, password, username
    ) -> FlowResult:
        """Create or update config entry
        If the account is newly added, create a new entry
        If the account is already added (reauth), update the existing entry

        中文：创建或更新配置条目。
        - 正常流程：创建新的条目，保存登录态与空的缴费号列表
        - 重认证：保留既有缴费号/设置，仅更新认证相关字段，并触发条目重载
        """
        data = {
            CONF_USERNAME: username,
            CONF_PASSWORD: password,
            CONF_LOGIN_TYPE: login_type,
            CONF_AUTH_TOKEN: auth_token,
            CONF_ELE_ACCOUNTS: {},
            CONF_SETTINGS: {
                CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
                CONF_NOTIFY_ON_TODAY_DATA: False,
            },
            CONF_UPDATED_AT: str(int(time.time() * 1000)),
        }
        # handle normal creation and reauth
        if self._reauth_entry:
            # reauth
            # save the old config and only update the auth related data
            old_config = copy.deepcopy(self._reauth_entry.data)
            data[CONF_ELE_ACCOUNTS] = old_config[CONF_ELE_ACCOUNTS]
            data[CONF_SETTINGS] = old_config[CONF_SETTINGS]
            self.hass.config_entries.async_update_entry(self._reauth_entry, data=data)
            await self.hass.config_entries.async_reload(self._reauth_entry.entry_id)
            self._reauth_entry = None
            return self.async_abort(reason="reauth_successful")
        # normal creation
        # check if account already exists

        return self.async_create_entry(
            title=f"CSG-{username}",
            data=data,
        )

    async def async_step_reauth(self, user_input=None):
        """Perform reauth upon an API authentication error."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Dialog that informs the user that reauth is required."""
        if user_input is None:
            return self.async_show_form(
                step_id="reauth_confirm",
                data_schema=vol.Schema({}),
            )
        return await self.async_step_user()


class CSGOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for China Southern Power Grid Statistics.

    中文：选项流程，支持：
    - 为当前主账户添加新的缴费号（避免重复）
    - 配置刷新间隔（下限 60 秒）
    """

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry
        self.all_electricity_accounts: list[CSGElectricityAccount] = []

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""

        schema = vol.Schema(
            {
                vol.Required(CONF_ACTION, default=STEP_ADD_ACCOUNT): vol.In(
                    {
                        STEP_ADD_ACCOUNT: "添加已绑定的缴费号",
                        STEP_SETTINGS: "参数设置",
                    }
                ),
            }
        )
        if user_input:
            if user_input[CONF_ACTION] == STEP_ADD_ACCOUNT:
                return await self.async_step_add_account()
            if user_input[CONF_ACTION] == STEP_SETTINGS:
                return await self.async_step_settings()
        return self.async_show_form(step_id=STEP_INIT, data_schema=schema)

    async def async_step_add_account(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select one of the electricity accounts from current account.

        中文：从南网账户下已绑定的电费账户中选择一个添加到本集成条目。
        - 会汇总系统中所有集成条目已添加过的缴费号，避免重复添加
        - 选中后将账户序列化并写入配置条目，然后重载使新实体生效
        """
        # account_no: f'{account_no} ({name} {addr})'

        all_csg_config_entries = self.hass.config_entries.async_entries(DOMAIN)
        # get a list of all account numbers from all config entries
        all_account_numbers = []
        for config_entry in all_csg_config_entries:
            all_account_numbers.extend(config_entry.data[CONF_ELE_ACCOUNTS].keys())
        if user_input:
            account_num_to_add = user_input[CONF_ACCOUNT_NUMBER]
            for account in self.all_electricity_accounts:
                if account.account_number == account_num_to_add:
                    # store the account config in main entry instead of creating new entries
                    new_data = self.config_entry.data.copy()
                    new_data[CONF_ELE_ACCOUNTS][account_num_to_add] = account.dump()
                    # this must be set or update won't be detected
                    new_data[CONF_UPDATED_AT] = str(int(time.time() * 1000))
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data=new_data,
                    )
                    _LOGGER.info(
                        "Added ele account to %s: %s",
                        self.config_entry.data[CONF_USERNAME],
                        account_num_to_add,
                    )
                    _LOGGER.info("Reloading entry because of new added account")
                    await self.hass.config_entries.async_reload(
                        self.config_entry.entry_id
                    )
                    return self.async_create_entry(
                        title="",
                        data={},
                    )
        # end of handling add account

        # start of getting all unbound accounts
        # 中文：获取所有绑定的电费账户，过滤掉系统中已添加过的缴费号
        client = CSGClient.load(
            {
                CONF_AUTH_TOKEN: self.config_entry.data[CONF_AUTH_TOKEN],
            }
        )
        logged_in = await self.hass.async_add_executor_job(client.verify_login)
        if not logged_in:
            # token expired
            raise ConfigEntryAuthFailed("Login expired")
        await self.hass.async_add_executor_job(client.initialize)

        accounts = await self.hass.async_add_executor_job(
            client.get_all_electricity_accounts
        )
        self.all_electricity_accounts = accounts
        if not accounts:
            _LOGGER.warning(
                "No linked ele accounts found in csg account %s",
                self.config_entry.data[CONF_USERNAME],
            )
            return self.async_abort(reason=ABORT_NO_ACCOUNT)
        selections = {}
        for account in accounts:
            if account.account_number not in all_account_numbers:
                # avoid adding one ele account twice
                selections[account.account_number] = (
                    f"{account.account_number} ({account.user_name} {account.address})"
                )
        if not selections:
            _LOGGER.info(
                "Account %s: no ele account to add (all already added), abort",
                self.config_entry.data[CONF_USERNAME],
            )
            return self.async_abort(reason=ABORT_ALL_ADDED)

        schema = vol.Schema(
            {
                vol.Required(CONF_ACCOUNT_NUMBER): vol.In(selections),
            }
        )
        return self.async_show_form(
            step_id=STEP_ADD_ACCOUNT,
            data_schema=schema,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Settings of parameters.

        中文：参数设置（目前仅刷新间隔），更新后写回配置条目并立即生效。
        """
        update_interval = self.config_entry.data[CONF_SETTINGS][CONF_UPDATE_INTERVAL]
        notify_on_today_data = self.config_entry.data[CONF_SETTINGS].get(
            CONF_NOTIFY_ON_TODAY_DATA, False
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_UPDATE_INTERVAL, default=update_interval): vol.All(
                    int, vol.Range(min=60), msg="刷新间隔不能低于60秒"
                ),
                vol.Required(
                    CONF_NOTIFY_ON_TODAY_DATA, default=notify_on_today_data
                ): bool,
            }
        )
        if user_input is None:
            return self.async_show_form(step_id=STEP_SETTINGS, data_schema=schema)

        new_data = self.config_entry.data.copy()
        new_data[CONF_SETTINGS][CONF_UPDATE_INTERVAL] = user_input[CONF_UPDATE_INTERVAL]
        new_data[CONF_SETTINGS][CONF_NOTIFY_ON_TODAY_DATA] = user_input[
            CONF_NOTIFY_ON_TODAY_DATA
        ]
        new_data[CONF_UPDATED_AT] = str(int(time.time() * 1000))
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data=new_data,
        )
        return self.async_create_entry(
            title="",
            data={},
        )

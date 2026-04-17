"""
parser.py — парсинг WebGUI роутера.

Стратегия:
  1. Пробуем через requests (быстро, без браузера).
  2. Если роутер использует JS-рендеринг или requests не смог —
     fallback на Selenium (headless Chrome).
"""

import logging
import re
import requests
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _make_base_url(ip: str) -> str:
    ip = ip.strip()
    if not ip.startswith("http"):
        ip = f"http://{ip}"
    return ip.rstrip("/")


# ─── requests-based parser ────────────────────────────────────────────────────

class RequestsParser:
    """
    Универсальный HTTP-парсер.
    Пробует несколько типичных эндпоинтов авторизации и страниц с настройками Wi-Fi.
    """

    # Типичные пути авторизации для популярных роутеров
    AUTH_PATHS = [
        "/login",
        "/userRpm/LoginRpm.htm",   # TP-Link
        "/cgi-bin/login.cgi",
        "/",
    ]

    # Типичные пути со страницей Wi-Fi
    WIFI_PATHS = [
        "/api/v1/wifi",
        "/cgi-bin/wifi.cgi",
        "/userRpm/WlanNetworkRpm.htm",
        "/wireless",
        "/wlan",
    ]

    # Типичные пути с серийным номером
    SN_PATHS = [
        "/api/v1/system/info",
        "/cgi-bin/status.cgi",
        "/userRpm/StatusRpm.htm",
        "/status",
        "/info",
    ]

    def __init__(self, ip: str, login: str, password: str, timeout: int = 10):
        self.base_url = _make_base_url(ip)
        self.login = login
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Mozilla/5.0"})

    def _try_auth(self) -> bool:
        """Пробует стандартные формы авторизации."""
        credentials = {"username": self.login, "password": self.password,
                       "user": self.login, "pass": self.password,
                       "admin": self.login}

        for path in self.AUTH_PATHS:
            url = self.base_url + path
            try:
                # GET для получения формы / cookie
                r = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                if r.status_code >= 400:
                    continue
                
                # POST с кредами
                r = self.session.post(url, data=credentials, timeout=self.timeout, allow_redirects=True)
                
                # Простая проверка: если в ответе нет слова "login" или "password" (в полях ввода), 
                # то, возможно, мы залогинились. Или наоборот, если есть "logout".
                # Но самый надежный способ — проверить, что статус 200 и мы не на той же странице логина.
                if r.status_code < 400:
                    logger.debug("Auth attempt at %s: %s", url, r.status_code)
                    # Если мы все еще видим форму логина после POST, значит не залогинились
                    if 'type="password"' in r.text.lower() and path != "/":
                         continue
                    return True
            except RequestException:
                continue
        return False

    def _extract_ssid(self, html: str) -> str:
        patterns = [
            r'ssid["\s:=]+(["\'])([^"\']{1,64})\1',
            r'SSID["\s:=]+(["\'])([^"\']{1,64})\1',
            r'"ssid"\s*:\s*"([^"]+)"',
            r'name="ssid"\s+value="([^"]+)"',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(2) if len(m.groups()) == 2 else m.group(1)
        return ""

    def _extract_wifi_password(self, html: str) -> str:
        patterns = [
            r'(?:wpa_?passphrase|wifi[_-]?pass(?:word)?|psk|key)["\s:=]+(["\'])([^"\']{1,64})\1',
            r'"password"\s*:\s*"([^"]+)"',
            r'name="(?:psk|wpakey|passphrase|wifi_password)"\s+value="([^"]+)"',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(2) if len(m.groups()) == 2 else m.group(1)
        return ""

    def _extract_sn(self, html: str) -> str:
        patterns = [
            r'(?:serial[_-]?number|sn|SerialNumber)["\s:=]+(["\'])([A-Za-z0-9\-]{4,32})\1',
            r'"sn"\s*:\s*"([^"]+)"',
            r'(?:serial|SN)[^\w]([A-Z0-9]{6,20})',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(2) if len(m.groups()) == 2 else m.group(1)
        return ""

    def parse(self) -> dict:
        ssid = wifi_password = sn = ""

        if not self._try_auth():
            raise RuntimeError("Не удалось выполнить авторизацию через HTTP")

        # Парсим Wi-Fi страницы
        for path in self.WIFI_PATHS:
            try:
                r = self.session.get(self.base_url + path, timeout=self.timeout)
                if r.status_code == 200:
                    s = self._extract_ssid(r.text)
                    p = self._extract_wifi_password(r.text)
                    if s:
                        ssid = s
                    if p:
                        wifi_password = p
                    if ssid and wifi_password:
                        break
            except RequestException:
                continue

        # Парсим страницу SN
        for path in self.SN_PATHS:
            try:
                r = self.session.get(self.base_url + path, timeout=self.timeout)
                if r.status_code == 200:
                    s = self._extract_sn(r.text)
                    if s:
                        sn = s
                        break
            except RequestException:
                continue

        return {"ssid": ssid, "wifi_password": wifi_password, "serial_number": sn}


# ─── Selenium-based parser (fallback) ────────────────────────────────────────

class SeleniumParser:
    """Headless Chrome fallback — работает с любым JS-роутером."""

    def __init__(self, ip: str, login: str, password: str, timeout: int = 20):
        self.base_url = _make_base_url(ip)
        self.login = login
        self.password = password
        self.timeout = timeout

    def _get_driver(self):
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service

        opts = Options()
        opts.add_argument("--headless")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1280,800")

        return webdriver.Chrome(options=opts)

    def parse(self) -> dict:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.common.exceptions import WebDriverException

        driver = self._get_driver()
        try:
            driver.get(self.base_url)

            wait = WebDriverWait(driver, self.timeout)

            # Авторизация: ищем поля логин/пароль
            try:
                login_field = wait.until(EC.presence_of_element_located(
                    (By.CSS_SELECTOR, 'input[type="text"], input[name*="user"], input[name*="login"]')
                ))
                login_field.clear()
                login_field.send_keys(self.login)

                pass_field = driver.find_element(By.CSS_SELECTOR, 'input[type="password"]')
                pass_field.clear()
                pass_field.send_keys(self.password)

                # Submit
                try:
                    submit = driver.find_element(By.CSS_SELECTOR, 'button[type="submit"], input[type="submit"]')
                    submit.click()
                except Exception:
                    pass_field.submit()

                import time
                time.sleep(3)
            except WebDriverException as e:
                logger.warning("Selenium auth failed: %s", e)

            page_html = driver.page_source

            rp = RequestsParser.__new__(RequestsParser)
            ssid = rp._extract_ssid(page_html)
            wifi_password = rp._extract_wifi_password(page_html)
            sn = rp._extract_sn(page_html)

            return {"ssid": ssid, "wifi_password": wifi_password, "serial_number": sn}
        finally:
            driver.quit()


# ─── Unified entry point ──────────────────────────────────────────────────────

def parse_router(ip: str, login: str, password: str, router_type: str = "auto") -> dict:
    """
    Основная функция парсинга.
    Поддерживает демо-режим и выбор типа роутера.
    """
    logger.info("Starting parse for %s (type: %s)", ip, router_type)

    # Демо-режим
    if ip.lower() == "test" and login.lower() == "test" and password.lower() == "test":
        logger.info("Demo mode activated")
        return {
            "ssid": "DEMO_WIFI_6G",
            "wifi_password": "demo-password-123",
            "serial_number": "SN-DEMO-2026-XYZ",
            "demo": True
        }

    # Настройка путей в зависимости от типа
    parser = RequestsParser(ip, login, password)
    
    if router_type == "tplink":
        parser.AUTH_PATHS = ["/userRpm/LoginRpm.htm", "/"]
        parser.WIFI_PATHS = ["/userRpm/WlanNetworkRpm.htm"]
        parser.SN_PATHS = ["/userRpm/StatusRpm.htm"]
    elif router_type == "huawei":
        parser.AUTH_PATHS = ["/api/system/user_login", "/api/system/login", "/"]
        parser.WIFI_PATHS = ["/api/wlan/basic-settings", "/api/wlan/multi-basic-settings"]
        parser.SN_PATHS = ["/api/system/deviceinfo", "/api/device/information"]
    elif router_type == "keenetic":
        parser.AUTH_PATHS = ["/auth"]
        parser.WIFI_PATHS = ["/api/v1/wifi/settings"]
        parser.SN_PATHS = ["/api/v1/system/status"]

    try:
        result = parser.parse()
        # Если ничего не нашли, считаем это ошибкой (чтобы "падало" в GUI)
        if not result.get("ssid") and not result.get("serial_number"):
            raise ValueError("Не удалось извлечь данные (SSID/SN не найдены). Проверьте тип роутера.")
        
        logger.info("requests parser succeeded: %s", result)
        return result
    except Exception as e:
        logger.warning("requests parser failed (%s), trying Selenium...", e)

    try:
        result = SeleniumParser(ip, login, password).parse()
        if not result.get("ssid") and not result.get("serial_number"):
            raise ValueError("Selenium не смог найти данные на странице.")
        logger.info("selenium parser result: %s", result)
        return result
    except Exception as e:
        logger.error("All parsers failed for %s: %s", ip, e)
        raise RuntimeError(f"Ошибка парсинга {ip}: {str(e)}")

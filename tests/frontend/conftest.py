import os
import re
from urllib.parse import urlparse

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.getenv("ROADWATCH_URL", "https://diogee23.github.io/CptS322_PNW-RoadWatch/")

BACKEND_PATTERN = "*onrender.com*"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def origin():
    u = urlparse(BASE_URL)
    return f"{u.scheme}://{u.netloc}"


@pytest.fixture
def driver():
    opts = Options()
    if os.getenv("HEADLESS", "0") == "1":
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1400,1000")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    drv = webdriver.Chrome(options=opts)
    yield drv
    drv.quit()


@pytest.fixture
def page(driver, base_url):
    """The site loaded with the alert backend blocked and live refresh switched off.

    Tests inject their own alerts with MapView.showPins(), so they are deterministic.
    Because the backend is blocked, the "data may be outdated" banner is expected.
    """
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": [BACKEND_PATTERN]})
    driver.get(base_url)
    WebDriverWait(driver, 20).until(lambda d: d.execute_script("return !!window.roadwatchMap"))
    driver.execute_script("window.roadwatchMap.refresh = async function () {};")
    return driver

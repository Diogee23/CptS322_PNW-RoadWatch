"""Selenium tests for PNW RoadWatch.

Most tests are deterministic: they block the Render backend, inject fake alerts / fake
routes through the page's own JS classes, and never touch the Google API.
Tests marked `live` use the real Google Places + Routes APIs and only run with RUN_LIVE=1.
"""
import os
from datetime import datetime, timezone

import pytest
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

NOW = datetime.now(timezone.utc).isoformat()


def alert(id_, sev, kind="Snow", lat=47.42, lng=-121.41, desc="Test alert", agency="WA DOT"):
    return {"alertID": id_, "alertType": kind, "severity": sev, "description": desc,
            "location": {"latitude": lat, "longitude": lng},
            "sourceAgency": agency, "lastUpdated": NOW}


def show_alerts(driver, alerts):
    driver.execute_script("window.roadwatchMap.showPins(arguments[0]);", alerts)


def map_zoom(driver):
    return driver.execute_script("return window.roadwatchMap.map.getZoom();")


def wait_for(driver, condition, timeout=10):
    return WebDriverWait(driver, timeout).until(condition)


# --- Page / Map Tests ---

def test_page_loads_with_map(page):
    assert page.find_element(By.ID, "mapViewContainer").is_displayed()
    wait_for(page, lambda d: d.find_elements(By.CSS_SELECTOR, "#mapViewContainer .leaflet-tile-loaded"))
    assert page.find_element(By.CSS_SELECTOR, ".leaflet-control-zoom").is_displayed()


def click_zoom_button(driver, selector):
    """Click a zoom button and wait until Leaflet reports the zoom (and its animation) is finished."""
    driver.execute_script(
        "window.__zoomEnded = false;"
        "window.roadwatchMap.map.once('zoomend', function () { window.__zoomEnded = true; });")
    driver.find_element(By.CSS_SELECTOR, selector).click()
    wait_for(driver, lambda d: d.execute_script("return window.__zoomEnded;"))


def test_zoom_in_and_out_buttons(page):
    start = map_zoom(page)
    click_zoom_button(page, ".leaflet-control-zoom-in")
    assert map_zoom(page) == start + 1
    click_zoom_button(page, ".leaflet-control-zoom-out")
    assert map_zoom(page) == start


def test_cannot_zoom_out_past_minimum(page):
    assert map_zoom(page) == 6                      
    page.execute_script("window.roadwatchMap.zoomOut();")
    page.implicitly_wait(0)
    assert map_zoom(page) == 6


def test_map_is_locked_to_pacific_northwest(page):
    # Try to jump to the middle of the Atlantic; the map should snap back inside the bounds.
    page.execute_script("window.roadwatchMap.map.setView([10, -30], 6, {animate: false});")
    wait_for(page, lambda d: d.execute_script(
        "const c = window.roadwatchMap.map.getCenter();"
        "return c.lat > 40.8 && c.lat < 50 && c.lng > -126 && c.lng < -109.8;"))


# --- Pins Tests ---

def test_pins_render_for_each_severity(page):
    show_alerts(page, [
        alert("1", "low"), alert("2", "moderate"), alert("3", "high"),
        alert("4", "critical"), alert("5", None), alert("6", "weird-value"),
    ])
    pins = page.find_elements(By.CSS_SELECTOR, ".alert-pin")
    assert len(pins) == 6
    classes = [next(c for c in p.get_attribute("class").split() if c.startswith("sev-")) for p in pins]
    assert classes == ["sev-low", "sev-moderate", "sev-high", "sev-critical", "sev-unknown", "sev-unknown"]


def test_severity_is_case_insensitive(page):
    # WA DOT sends "High"/"Medium" style values; the map should still colour them.
    show_alerts(page, [alert("1", "HIGH"), alert("2", " Moderate ")])
    classes = [p.get_attribute("class") for p in page.find_elements(By.CSS_SELECTOR, ".alert-pin")]
    assert any("sev-high" in c for c in classes)
    assert any("sev-moderate" in c for c in classes)


def test_showing_new_alerts_replaces_old_pins(page):
    show_alerts(page, [alert("1", "low"), alert("2", "high")])
    assert len(page.find_elements(By.CSS_SELECTOR, ".alert-pin")) == 2
    show_alerts(page, [alert("3", "high")])
    assert len(page.find_elements(By.CSS_SELECTOR, ".alert-pin")) == 1


def test_clicking_pin_opens_popup_with_details(page):
    show_alerts(page, [alert("1", "high", kind="Snow", desc="Chains required on I-90.", agency="WA DOT")])
    page.execute_script("arguments[0].click();", page.find_element(By.CSS_SELECTOR, ".alert-pin"))
    popup = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".leaflet-popup .alert-popup")))
    assert popup.find_element(By.TAG_NAME, "h3").text == "Snow"
    assert "Chains required on I-90." in popup.text
    assert "WA DOT" in popup.text
    assert "high" in popup.text


def test_unknown_severity_popup_says_unknown(page):
    show_alerts(page, [alert("1", "???")])
    page.execute_script("arguments[0].click();", page.find_element(By.CSS_SELECTOR, ".alert-pin"))
    popup = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".leaflet-popup .alert-popup")))
    assert "Unknown" in popup.text


def test_popup_escapes_html_from_the_backend(page):
    show_alerts(page, [alert("1", "low", kind="<img id='xss' src=x>", desc="<b id='bold'>hi</b>")])
    page.execute_script("arguments[0].click();", page.find_element(By.CSS_SELECTOR, ".alert-pin"))
    popup = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".leaflet-popup .alert-popup")))
    assert not popup.find_elements(By.ID, "xss")
    assert not popup.find_elements(By.ID, "bold")
    assert popup.find_element(By.TAG_NAME, "h3").text == "<img id='xss' src=x>"


# --- Banner Tests ---

def test_outdated_banner_shows_when_backend_unreachable(page):
    # `page` blocks the backend, so the initial fetch failed.
    banner = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".map-banner:not(.geo-msg)")))
    assert "outdated" in banner.text.lower()


# --- Current Location Tests ---

def set_geolocation(driver, origin, lat, lng):
    driver.execute_cdp_cmd("Browser.grantPermissions", {"origin": origin, "permissions": ["geolocation"]})
    driver.execute_cdp_cmd("Emulation.setGeolocationOverride", {"latitude": lat, "longitude": lng, "accuracy": 50})


def test_locate_button_shows_blue_dot_inside_region(page, origin):
    set_geolocation(page, origin, 46.7298, -117.1817)        # Pullman, WA
    btn = page.find_element(By.CSS_SELECTOR, ".locate-btn")
    btn.click()
    wait_for(page, EC.presence_of_element_located((By.CSS_SELECTOR, ".user-dot")))
    assert "active" in btn.get_attribute("class")
    wait_for(page, lambda d: map_zoom(d) >= 12)               


def test_locate_outside_region_shows_message(page, origin):
    set_geolocation(page, origin, 51.5072, -0.1276)           # London
    page.find_element(By.CSS_SELECTOR, ".locate-btn").click()
    msg = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".geo-msg")))
    assert "outside" in msg.text.lower()


def test_locate_permission_denied_shows_message_and_can_be_dismissed(page, origin):
    page.execute_cdp_cmd("Browser.setPermission", {
        "permission": {"name": "geolocation"}, "setting": "denied", "origin": origin})
    page.find_element(By.CSS_SELECTOR, ".locate-btn").click()
    msg = wait_for(page, EC.visibility_of_element_located((By.CSS_SELECTOR, ".geo-msg")))
    assert "blocked" in msg.text.lower()
    msg.find_element(By.CSS_SELECTOR, ".geo-close").click()
    wait_for(page, EC.invisibility_of_element_located((By.CSS_SELECTOR, ".geo-msg")))


# --- Directions Tests (No Google API Calls) ---

def place(country, state):
    """Minimal stand-in for a google.maps.places.Place."""
    return {"addressComponents": [
        {"types": ["country"], "shortText": country},
        {"types": ["administrative_area_level_1"], "shortText": state},
    ]}


def run_show_route(driver, origin, destination):
    driver.set_script_timeout(20)
    driver.execute_async_script("""
        const done = arguments[arguments.length - 1];
        window.__dir = window.__dir ||
            new DirectionsController(window.roadwatchMap, document.getElementById('directionsPanel'));
        window.__dir.showRoute(arguments[0], arguments[1]).then(() => done());
    """, origin, destination)


def panel_text(driver):
    return driver.find_element(By.ID, "directionsPanel").text


def test_missing_start_or_destination_shows_error(page):
    run_show_route(page, None, None)
    assert "enter a starting location and a destination" in panel_text(page).lower()


@pytest.mark.parametrize("origin_place, dest_place, expected", [
    (place("US", "CA"), place("US", "WA"), "starting location is outside"),
    (place("US", "WA"), place("US", "MT"), "destination is outside"),
    (place("US", "CA"), place("US", "NV"), "starting location and destination are outside"),
    # "WA" is also Western Australia: the country check must reject it
    (place("AU", "WA"), place("US", "WA"), "starting location is outside"),
    (place("CA", "BC"), place("US", "OR"), "starting location is outside"),
])
def test_out_of_region_places_are_rejected(page, origin_place, dest_place, expected):
    run_show_route(page, origin_place, dest_place)
    text = panel_text(page).lower()
    assert expected in text
    assert "washington, oregon, and idaho" in text


FAKE_ROUTE_JS = """
    window.__dir = window.__dir ||
        new DirectionsController(window.roadwatchMap, document.getElementById('directionsPanel'));
    window.roadwatchMap.db.update(arguments[0]);
    window.__dir.render({
      path: [{lat: 46.73, lng: -117.18}, {lat: 46.90, lng: -117.30}, {lat: 47.66, lng: -117.43}],
      durationMillis: (2 * 60 + 5) * 60000,
      distanceMeters: 160934.4,
      legs: [{steps: [
        {instructions: 'Head north on Main St', distanceMeters: 500,
         path: [{lat: 46.73, lng: -117.18}, {lat: 46.74, lng: -117.18}]},
        {instructions: 'Turn right onto US-195', distanceMeters: 90000,
         path: [{lat: 46.74, lng: -117.18}, {lat: 46.90, lng: -117.30}]},
      ]}],
    });
"""


@pytest.fixture
def rendered_route(page):
    near = alert("near", "high", kind="Snow", desc="On the route", lat=46.90, lng=-117.30)
    far = alert("far", "low", kind="Crash", desc="Nowhere near", lat=45.67, lng=-118.79)
    page.execute_script(FAKE_ROUTE_JS, [near, far])
    return page


def test_route_summary_shows_time_and_distance(rendered_route):
    summary = rendered_route.find_element(By.CSS_SELECTOR, ".dir-summary").text
    assert summary == "2 hr 5 min · 100.0 mi"


def test_route_lists_only_alerts_near_the_route(rendered_route):
    box = rendered_route.find_element(By.ID, "routeAlerts")
    assert "1 alert along this route" in box.text
    assert "On the route" in box.text
    assert "Nowhere near" not in box.text


def test_route_with_no_nearby_alerts_says_so(page):
    page.execute_script(FAKE_ROUTE_JS, [alert("far", "low", lat=45.67, lng=-118.79)])
    assert "No active alerts along this route" in page.find_element(By.ID, "routeAlerts").text


def test_route_lists_steps_and_clicking_one_highlights_it(rendered_route):
    steps = rendered_route.find_elements(By.CSS_SELECTOR, ".dir-steps li")
    assert [s.find_element(By.TAG_NAME, "span").text for s in steps] == \
        ["Head north on Main St", "Turn right onto US-195"]
    steps[1].click()
    assert "active" in steps[1].get_attribute("class")
    assert rendered_route.execute_script("return window.__dir.stepLayer.getLayers().length;") == 1
    steps[0].click()
    assert "active" not in steps[1].get_attribute("class")


def test_route_has_alert_filter_checkbox_and_save_button(rendered_route):
    box = rendered_route.find_element(By.CSS_SELECTOR, ".dir-filter input[type=checkbox]")
    assert box.is_selected()
    assert rendered_route.find_element(By.CSS_SELECTOR, ".dir-save").text == "Save route"


def test_out_of_region_attempt_clears_previous_route(rendered_route):
    assert rendered_route.execute_script("return window.__dir.routeLayer.getLayers().length;") > 0
    run_show_route(rendered_route, place("US", "CA"), place("US", "WA"))
    assert rendered_route.execute_script("return window.__dir.routeLayer.getLayers().length;") == 0


# --- Live Tests (Real Google Places/Routes) ---

PLACE_HOST = "gmp-place-autocomplete"
live = pytest.mark.skipif(os.getenv("RUN_LIVE") != "1", reason="set RUN_LIVE=1 to run live Google API tests")


def place_input(driver, index):
    host = driver.find_elements(By.CSS_SELECTOR, PLACE_HOST)[index]
    return host.shadow_root.find_element(By.CSS_SELECTOR, "input")


def choose_place(driver, index, text):
    wait = WebDriverWait(driver, 15)
    host = wait.until(lambda d: (hosts := d.find_elements(By.CSS_SELECTOR, PLACE_HOST))
                      and len(hosts) > index and hosts[index])
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", host)
    box = wait.until(lambda d: (b := place_input(d, index)).is_displayed() and b.is_enabled() and b)
    ActionChains(driver).move_to_element(box).click().pause(0.5).perform()
    ActionChains(driver).send_keys(text).perform()
    wait.until(lambda d: place_input(d, index).get_attribute("aria-expanded") == "true")
    ActionChains(driver).send_keys(Keys.ARROW_DOWN).pause(0.3).send_keys(Keys.ENTER).perform()


def submit_directions(driver, timeout=30):
    """Click 'Get directions', retrying until the app has both places and shows a real result.

    Choosing an autocomplete suggestion loads the place details asynchronously, so an early
    click gets "Please enter ...". Returns the directions panel text once a result appears.
    """
    def attempt(d):
        panel = d.find_element(By.ID, "directionsPanel").text
        if not panel or panel.startswith("Please enter"):
            d.find_element(By.ID, "getDirectionsBtn").click()
            return False
        return False if panel == "Finding route..." else panel

    return WebDriverWait(driver, timeout, poll_frequency=1).until(attempt)


@pytest.mark.live
@live
def test_live_route_pullman_to_seattle(driver, base_url):
    driver.get(base_url)
    choose_place(driver, 0, "Pullman, WA")
    choose_place(driver, 1, "Seattle, WA")
    submit_directions(driver)
    summary = driver.find_element(By.CSS_SELECTOR, ".dir-summary").text
    assert "hr" in summary and "mi" in summary


@pytest.mark.live
@live
def test_live_destination_outside_region_is_rejected(driver, base_url):
    driver.get(base_url)
    choose_place(driver, 0, "Pullman, WA")
    choose_place(driver, 1, "Vancouver, BC, Canada")
    text = submit_directions(driver)
    assert "outside" in text.lower()

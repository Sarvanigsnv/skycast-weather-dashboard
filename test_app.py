"""
Every call to OpenWeather and Gemini is mocked, so the tests run offline and
never use your real API keys.

"""

from types import SimpleNamespace

import pytest
import requests

import app as skycast


# ---------------------------------------------------------------------------
# Shared fixtures and fake data
# ---------------------------------------------------------------------------

GEO_RESULT = {
    "name": "Hyderabad",
    "lat": 17.385,
    "lon": 78.4867,
    "country": "IN",
}

CURRENT_RESULT = {
    "timezone": 19800,  # UTC+05:30
    "main": {
        "temp": 31.2,
        "feels_like": 34.0,
        "humidity": 55,
        "pressure": 1008,
    },
    "wind": {"speed": 5, "deg": 120},  # 5 m/s -> 18.0 km/h
    "weather": [{"id": 800}],
    "visibility": 10000,
}

FORECAST_RESULT = {
    "list": [
        {
            "dt": 1700000000,
            "main": {"temp": 30.0, "temp_min": 28.0, "temp_max": 31.0},
            "weather": [{"id": 500}],
            "pop": 0.4,
        },
        {
            "dt": 1700010800,
            "main": {"temp": 27.0, "temp_min": 26.0, "temp_max": 28.0},
            "weather": [{"id": 801}],
            "pop": 0.1,
        },
        {
            "dt": 1700097200,
            "main": {"temp": 29.0, "temp_min": 27.0, "temp_max": 30.0},
            "weather": [{"id": 804}],
            "pop": 0.0,
        },
    ]
}


@pytest.fixture
def client():
    skycast.app.config["TESTING"] = True
    return skycast.app.test_client()


@pytest.fixture(autouse=True)
def configured_api_key(monkeypatch):
    """Pretend the OpenWeather key is configured."""
    monkeypatch.setattr(skycast, "API_KEY", "test-key")


@pytest.fixture(autouse=True)
def clean_cache():
    """Start every test with an empty cache so tests don't affect each other."""
    with skycast.app.app_context():
        skycast.cache.clear()
    yield
    with skycast.app.app_context():
        skycast.cache.clear()


@pytest.fixture
def upstream(monkeypatch):
    """Replace get_json with a fake OpenWeather and record every call."""
    calls = []

    def fake_get_json(url, params):
        calls.append(url)
        if url == skycast.GEOCODING_URL:
            return [GEO_RESULT]
        if url == skycast.REVERSE_GEOCODING_URL:
            return [{"name": "Hyderabad", "country": "IN"}]
        if url == skycast.CURRENT_WEATHER_URL:
            return CURRENT_RESULT
        if url == skycast.FORECAST_URL:
            return FORECAST_RESULT
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)
    return calls


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"HTTP {self.status_code}", response=self
            )


# ---------------------------------------------------------------------------
# /health and /
# ---------------------------------------------------------------------------

def test_health_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


# ---------------------------------------------------------------------------
# convert_weather_code
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "openweather_id, expected_wmo",
    [
        (211, 95),   # thunderstorm
        (300, 53),   # drizzle
        (500, 63),   # light rain
        (501, 63),   # moderate rain
        (502, 65),   # heavy rain
        (511, 66),   # freezing rain
        (520, 81),   # light shower rain
        (522, 82),   # heavy shower rain
        (600, 71),   # light snow
        (601, 73),   # snow
        (602, 75),   # heavy snow
        (741, 45),   # fog
        (800, 0),    # clear sky
        (801, 1),    # few clouds
        (802, 2),    # scattered clouds
        (803, 3),    # broken clouds
        (804, 3),    # overcast
        (999, 3),    # unknown ID falls back to overcast
    ],
)
def test_convert_weather_code(openweather_id, expected_wmo):
    assert skycast.convert_weather_code(openweather_id) == expected_wmo


# ---------------------------------------------------------------------------
# get_json (OpenWeather request wrapper)
# ---------------------------------------------------------------------------

def test_get_json_adds_api_key_and_returns_data(monkeypatch):
    captured = {}

    def fake_get(url, params=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return FakeResponse(200, {"ok": True})

    monkeypatch.setattr(skycast.requests, "get", fake_get)

    result = skycast.get_json("https://example.test/api", {"q": "Pune"})

    assert result == {"ok": True}
    assert captured["params"]["appid"] == "test-key"
    assert captured["params"]["q"] == "Pune"
    assert captured["timeout"] == 20


def test_get_json_without_api_key_raises(monkeypatch):
    monkeypatch.setattr(skycast, "API_KEY", None)

    with pytest.raises(RuntimeError):
        skycast.get_json("https://example.test/api", {})


def test_get_json_404_raises_value_error(monkeypatch):
    monkeypatch.setattr(
        skycast.requests, "get", lambda *a, **k: FakeResponse(404)
    )

    with pytest.raises(ValueError):
        skycast.get_json("https://example.test/api", {})


def test_get_json_401_raises_runtime_error(monkeypatch):
    monkeypatch.setattr(
        skycast.requests, "get", lambda *a, **k: FakeResponse(401)
    )

    with pytest.raises(RuntimeError):
        skycast.get_json("https://example.test/api", {})


def test_get_json_429_raises_http_error(monkeypatch):
    monkeypatch.setattr(
        skycast.requests, "get", lambda *a, **k: FakeResponse(429)
    )

    with pytest.raises(requests.HTTPError):
        skycast.get_json("https://example.test/api", {})


def test_get_json_server_error_raises_http_error(monkeypatch):
    monkeypatch.setattr(
        skycast.requests, "get", lambda *a, **k: FakeResponse(500)
    )

    with pytest.raises(requests.HTTPError):
        skycast.get_json("https://example.test/api", {})


def test_get_json_timeout_is_re_raised(monkeypatch):
    def fake_get(*args, **kwargs):
        raise requests.Timeout("too slow")

    monkeypatch.setattr(skycast.requests, "get", fake_get)

    with pytest.raises(requests.Timeout):
        skycast.get_json("https://example.test/api", {})


# ---------------------------------------------------------------------------
# /api/weather: successful lookups
# ---------------------------------------------------------------------------

def test_weather_by_city_returns_normalized_payload(client, upstream):
    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 200
    data = response.get_json()

    assert data["location"]["name"] == "Hyderabad"
    assert data["location"]["country"] == "IN"
    assert data["location"]["timezone"] == "UTC+05:30"

    assert data["current"]["temperature_2m"] == 31.2
    assert data["current"]["wind_speed_10m"] == 18.0  # 5 m/s * 3.6
    assert data["current"]["weather_code"] == 0       # clear sky


def test_weather_forecast_is_grouped_and_converted(client, upstream):
    data = client.get("/api/weather?city=Hyderabad").get_json()

    hourly = data["hourly"]
    daily = data["daily"]

    assert len(hourly["time"]) == 3
    assert hourly["precipitation_probability"][0] == 40  # pop 0.4 -> 40%
    assert hourly["weather_code"][0] == 63               # OpenWeather 500

    # Every daily list has one entry per day and the lists line up.
    assert len(daily["time"]) >= 1
    assert len(daily["time"]) == len(daily["temperature_2m_max"])
    assert len(daily["time"]) == len(daily["temperature_2m_min"])
    assert len(daily["time"]) == len(daily["weather_code"])
    assert len(daily["time"]) == len(daily["precipitation_probability_max"])


def test_weather_by_coordinates_uses_reverse_geocoding(client, upstream):
    response = client.get("/api/weather?lat=17.385&lon=78.4867")

    assert response.status_code == 200
    data = response.get_json()
    assert data["location"]["name"] == "Hyderabad"
    assert data["location"]["country"] == "IN"
    assert data["location"]["latitude"] == 17.385


def test_weather_by_coordinates_survives_reverse_geocoding_failure(
    client, monkeypatch
):
    def fake_get_json(url, params):
        if url == skycast.REVERSE_GEOCODING_URL:
            raise requests.ConnectionError("reverse geocoding down")
        if url == skycast.CURRENT_WEATHER_URL:
            return CURRENT_RESULT
        if url == skycast.FORECAST_URL:
            return FORECAST_RESULT
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?lat=17.385&lon=78.4867")

    assert response.status_code == 200
    assert response.get_json()["location"]["name"] == "Your location"


# ---------------------------------------------------------------------------
# /api/weather: caching
# ---------------------------------------------------------------------------

def test_repeated_request_is_served_from_cache(client, upstream):
    first = client.get("/api/weather?city=Hyderabad")
    calls_after_first = len(upstream)

    second = client.get("/api/weather?city=Hyderabad")

    assert first.status_code == second.status_code == 200
    assert first.get_json() == second.get_json()
    # The second request must not call OpenWeather again.
    assert len(upstream) == calls_after_first


def test_different_cities_are_cached_separately(client, upstream):
    client.get("/api/weather?city=Hyderabad")
    calls_after_first = len(upstream)

    client.get("/api/weather?city=Mumbai")

    assert len(upstream) > calls_after_first


# ---------------------------------------------------------------------------
# /api/weather: input validation and error handling
# ---------------------------------------------------------------------------

def test_weather_requires_city_or_coordinates(client, upstream):
    response = client.get("/api/weather")

    assert response.status_code == 400
    assert "error" in response.get_json()


@pytest.mark.parametrize(
    "query",
    [
        "lat=95&lon=10",     # latitude too high
        "lat=-91&lon=10",    # latitude too low
        "lat=10&lon=181",    # longitude too high
        "lat=10&lon=-181",   # longitude too low
    ],
)
def test_weather_rejects_out_of_range_coordinates(client, upstream, query):
    response = client.get(f"/api/weather?{query}")

    assert response.status_code == 400


def test_weather_without_api_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(skycast, "API_KEY", None)

    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 503


def test_weather_unknown_city_returns_404(client, monkeypatch):
    def fake_get_json(url, params):
        if url == skycast.GEOCODING_URL:
            return []  # OpenWeather found nothing
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Nowhereville")

    assert response.status_code == 404
    assert "couldn't find" in response.get_json()["error"]


def test_weather_timeout_returns_504(client, monkeypatch):
    def fake_get_json(url, params):
        raise requests.Timeout("too slow")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 504


def test_weather_rate_limit_returns_429(client, monkeypatch):
    def fake_get_json(url, params):
        raise requests.HTTPError(
            "rate limit", response=SimpleNamespace(status_code=429)
        )

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 429


def test_weather_upstream_http_error_returns_502(client, monkeypatch):
    def fake_get_json(url, params):
        raise requests.HTTPError(
            "server error", response=SimpleNamespace(status_code=500)
        )

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 502


def test_weather_connection_error_returns_502(client, monkeypatch):
    def fake_get_json(url, params):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Hyderabad")

    assert response.status_code == 502


def test_weather_unexpected_response_shape_returns_502(client, monkeypatch):
    def fake_get_json(url, params):
        if url == skycast.GEOCODING_URL:
            return [{"name": "Broken"}]  # missing "lat" and "lon"
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(skycast, "get_json", fake_get_json)

    response = client.get("/api/weather?city=Broken")

    assert response.status_code == 502


# ---------------------------------------------------------------------------
# /api/assistant (Gemini is mocked)
# ---------------------------------------------------------------------------

class FakeGeminiClient:
    """Fake Gemini client that records the prompt it was sent."""

    def __init__(self, answer="It is sunny, wear light clothes.", error=None):
        self.prompts = []
        self._answer = answer
        self._error = error
        self.models = SimpleNamespace(generate_content=self._generate_content)

    def _generate_content(self, model, contents, config):
        self.prompts.append(contents)
        if self._error:
            raise self._error
        return SimpleNamespace(text=self._answer)


WEATHER_CONTEXT = {"location": {"name": "Hyderabad"}, "current": {"temperature_2m": 31}}


def valid_body(**overrides):
    body = {
        "message": "Should I carry an umbrella?",
        "weather": WEATHER_CONTEXT,
        "history": [],
    }
    body.update(overrides)
    return body


def test_assistant_returns_503_when_not_configured(client, monkeypatch):
    monkeypatch.setattr(skycast, "gemini_client", None)

    response = client.post("/api/assistant", json=valid_body())

    assert response.status_code == 503


def test_assistant_rejects_non_json_body(client, monkeypatch):
    monkeypatch.setattr(skycast, "gemini_client", FakeGeminiClient())

    response = client.post(
        "/api/assistant", data="not json", content_type="application/json"
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "overrides",
    [
        {"message": 123},                 # not a string
        {"message": "   "},               # blank after strip
        {"message": "x" * 501},           # too long
        {"weather": None},                # no weather loaded yet
        {"weather": "sunny"},             # wrong type
        {"history": "hello"},             # wrong type
    ],
)
def test_assistant_validates_input(client, monkeypatch, overrides):
    fake = FakeGeminiClient()
    monkeypatch.setattr(skycast, "gemini_client", fake)

    response = client.post("/api/assistant", json=valid_body(**overrides))

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert fake.prompts == []  # Gemini must not be called on bad input


def test_assistant_returns_answer(client, monkeypatch):
    fake = FakeGeminiClient(answer="Carry a light umbrella.")
    monkeypatch.setattr(skycast, "gemini_client", fake)

    response = client.post("/api/assistant", json=valid_body())

    assert response.status_code == 200
    assert response.get_json() == {"answer": "Carry a light umbrella."}


def test_assistant_prompt_includes_weather_and_question(client, monkeypatch):
    fake = FakeGeminiClient()
    monkeypatch.setattr(skycast, "gemini_client", fake)

    client.post("/api/assistant", json=valid_body())

    prompt = fake.prompts[0]
    assert "Hyderabad" in prompt
    assert "Should I carry an umbrella?" in prompt


def test_assistant_keeps_only_latest_eight_history_messages(client, monkeypatch):
    fake = FakeGeminiClient()
    monkeypatch.setattr(skycast, "gemini_client", fake)

    history = [
        {
            "role": "user" if i % 2 == 0 else "assistant",
            "content": f"hist-item-{i:02d}",
        }
        for i in range(12)
    ]

    client.post("/api/assistant", json=valid_body(history=history))

    prompt = fake.prompts[0]
    assert "hist-item-03" not in prompt   # older than the last 8
    assert "hist-item-04" in prompt       # first of the last 8
    assert "hist-item-11" in prompt


def test_assistant_ignores_history_with_invalid_roles(client, monkeypatch):
    fake = FakeGeminiClient()
    monkeypatch.setattr(skycast, "gemini_client", fake)

    history = [
        {"role": "system", "content": "SECRET-INJECTED-RULE"},
        {"role": "user", "content": "legit-message"},
    ]

    client.post("/api/assistant", json=valid_body(history=history))

    prompt = fake.prompts[0]
    assert "SECRET-INJECTED-RULE" not in prompt
    assert "legit-message" in prompt


def test_assistant_empty_model_answer_returns_502(client, monkeypatch):
    monkeypatch.setattr(skycast, "gemini_client", FakeGeminiClient(answer=""))

    response = client.post("/api/assistant", json=valid_body())

    assert response.status_code == 502


def test_assistant_model_failure_returns_502(client, monkeypatch):
    monkeypatch.setattr(
        skycast,
        "gemini_client",
        FakeGeminiClient(error=RuntimeError("model unavailable")),
    )

    response = client.post("/api/assistant", json=valid_body())

    assert response.status_code == 502
    assert "temporarily unavailable" in response.get_json()["error"]
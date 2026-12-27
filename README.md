# SkyCast – Weather Dashboard

A responsive weather dashboard built using **Python Flask, HTML, CSS, and JavaScript**. Users can search for a city or detect their current location to view weather conditions and forecasts.

**Live Demo:** [SkyCast Weather Dashboard](https://skycast-weather-dashboard-emi7.onrender.com/)

**GitHub:** [skycast-weather-dashboard](https://github.com/Sarvanigsnv/skycast-weather-dashboard)

## Features

- Search for weather information by city name.
- Detect current location using browser geolocation.
- View current weather conditions, including temperature, humidity, wind speed, and pressure.
- View hourly forecasts and a 5-day weather forecast.
- Switch between Celsius and Fahrenheit.
- Access previously searched cities.
- Gemini-powered AI assistant for weather-related queries.
- City-specific conversation context for contextual follow-up questions.
- TTL-based response caching to reduce repeated city lookup time.
- Responsive interface for desktop and mobile devices.
- Loading indicators and error handling for API requests.
- 
## Performance and Testing

- Implemented TTL-based response caching in Flask, reducing median city lookup time from **321 ms to 5 ms** in local testing.
- Added **58 Pytest test cases** covering API routes and error handling.
- Used mocked external API calls during testing to validate application behaviour without depending on live API responses.

## Technologies Used

- **Backend:** Python, Flask
- **Frontend:** HTML5, CSS3, JavaScript
- **API:** OpenWeather API
- **HTTP Requests:** Python Requests
- **Deployment:** Render

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Loads the weather dashboard |
| GET | `/api/weather?city=Hyderabad` | Retrieves weather information for a city |
| GET | `/api/weather?lat=17.385&lon=78.4867` | Retrieves weather using geographic coordinates |
| GET | `/health` | Checks backend health status |

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/Sarvanigsnv/skycast-weather-dashboard.git
cd skycast-weather-dashboard
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure API keys

Get an API key from [OpenWeather](https://openweathermap.org/api).

If the Gemini assistant is enabled, obtain a Gemini API key from [Google AI Studio](https://aistudio.google.com/).

Set the required environment variables in PowerShell:

```powershell
$env:OPENWEATHER_API_KEY="your_openweather_api_key"
$env:GEMINI_API_KEY="your_gemini_api_key"
```

For macOS/Linux:

```bash
export OPENWEATHER_API_KEY="your_openweather_api_key"
export GEMINI_API_KEY="your_gemini_api_key"
```

Keep API keys in environment variables. Do not commit secrets or API keys to the repository.

### 5. Start the application

```bash
python app.py
```

Open the following address in your browser:

```text
http://127.0.0.1:5000/
```

## Running Tests

Run the automated test suite using:

```bash
pytest -v
```

The test suite includes API route and error-handling tests with external API calls mocked.

## Deployment

The application is deployed using **Render**.

Deployment configuration uses environment variables for API credentials rather than storing secrets in the source code.

## Author

**Sarvani Gangaraju**

- [GitHub](https://github.com/Sarvanigsnv)

## Application Screenshots

![SkyCast Dashboard](screenshots/Dashboard.png)

![Weather Forecast](screenshots/forecast.png)

![SkyCast AI Assistant](screenshots/Ai-assistant.png)

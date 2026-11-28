import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, time
from zoneinfo import ZoneInfo


def update_maxmin_weather(data):
    tz = ZoneInfo("America/Argentina/Buenos_Aires")
    now = datetime.now(tz)
    today = now.strftime("%Y-%m-%d")

    outdoor = data.get("outdoor") if isinstance(data, dict) else None
    temp_info = outdoor.get("temperature") if isinstance(outdoor, dict) else None

    if isinstance(temp_info, dict):
        temp = float(temp_info["value"])
        raw_time = temp_info.get("time")
    else:
        temp = float(temp_info)
        raw_time = None

    peak_dt = now
    if raw_time is not None:
        try:
            ts = int(float(raw_time))
            if ts > 10**11:
                ts = ts // 1000
            peak_dt = datetime.fromtimestamp(ts, tz=tz)
        except (ValueError, TypeError):
            pass

    peak_time = peak_dt.strftime("%H:%M")
    maxmin_path = os.path.join("data", "maxmindia.json")

    existing = None
    if os.path.exists(maxmin_path) and os.path.getsize(maxmin_path) > 0:
        try:
            with open(maxmin_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if (
                isinstance(loaded, dict)
                and loaded.get("date") == today
                and isinstance(loaded.get("max"), dict)
                and isinstance(loaded.get("min"), dict)
                and "value" in loaded["max"]
                and "time" in loaded["max"]
                and "value" in loaded["min"]
                and "time" in loaded["min"]
            ):
                existing = loaded
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            existing = None

    if existing is None:
        if now.time() < time(0, 1):
            return
        maxmin_data = {
            "date": today,
            "max": {"value": temp, "time": peak_time},
            "min": {"value": temp, "time": peak_time},
        }
    else:
        cur_max = float(existing["max"]["value"])
        cur_max_time = str(existing["max"]["time"])
        cur_min = float(existing["min"]["value"])
        cur_min_time = str(existing["min"]["time"])

        if temp >= cur_max:
            cur_max, cur_max_time = temp, peak_time
        if temp <= cur_min:
            cur_min, cur_min_time = temp, peak_time

        maxmin_data = {
            "date": today,
            "max": {"value": cur_max, "time": cur_max_time},
            "min": {"value": cur_min, "time": cur_min_time},
        }

    os.makedirs("data", exist_ok=True)
    with open(maxmin_path, "w", encoding="utf-8") as f:
        json.dump(maxmin_data, f, indent=2, ensure_ascii=False)

    print("Archivo data/maxmindia.json actualizado con éxito.")


def fetch_and_clean_weather():
    # 1. Obtener credenciales desde las variables de entorno
    app_key = os.environ.get("ECOWITT_APPLICATION_KEY")
    api_key = os.environ.get("ECOWITT_API_KEY")
    mac = os.environ.get("ECOWITT_STATION_MAC")

    if not all([app_key, api_key, mac]):
        raise ValueError(
            "Faltan variables de entorno para la API de Ecowitt."
        )

    # 2. Armar la URL de la API de Ecowitt
    base_url = "https://api.ecowitt.net/api/v3/device/real_time"
    params = {
        "application_key": app_key,
        "api_key": api_key,
        "mac": mac,
        "temp_unitid": "1",
        "rainfall_unitid": "12",
        "wind_speed_unitid": "7",
        "solar_irradiance_unitid": "16",
        "pressure_unitid": "3",
        "capacity_unitid": "24",
        "call_back": "all",
    }

    url = f"{base_url}?{urllib.parse.urlencode(params)}"

    # 3. Descargar datos de la API
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as response:
        if response.status != 200:
            raise RuntimeError(
                f"Error en la petición a Ecowitt: {response.status}"
            )
        raw_data = json.loads(response.read().decode("utf-8"))

    # 4. Limpiar privacidad (remueve indoor, battery y vpd de outdoor)
    data = raw_data.get("data", {})

    if "outdoor" in data and isinstance(data["outdoor"], dict):
        data["outdoor"].pop("vpd", None)

    data.pop("indoor", None)
    data.pop("battery", None)

    # 5. Asegurar directorio 'data' y guardar 'latest.json'
    os.makedirs("data", exist_ok=True)
    with open("data/latest.json", "w", encoding="utf-8") as f:
        json.dump(raw_data, f, indent=2, ensure_ascii=False)

    print("Archivo data/latest.json generado con éxito.")
    update_maxmin_weather(data)


if __name__ == "__main__":
    fetch_and_clean_weather()
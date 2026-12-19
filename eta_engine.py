from datetime import datetime, timedelta
import requests

def _add_minutes(time_str: str, minutes: int) -> str:
    base = datetime.strptime(time_str, "%H:%M")
    return (base + timedelta(minutes=int(minutes))).strftime("%H:%M")

def detect_midblock_halt(sim_inputs: dict) -> dict:
    if sim_inputs.get("midblock_halt_active", False):
        return {
            "is_halted": True,
            "location_label": "14.2 km before Visakhapatnam (VSKP) Loop Line",
            "lat": 17.7850,
            "lon": 83.2410,
            "reason": "Priority Vande Bharat Overtake (20833)",
            "clearance_mins": int(sim_inputs.get("overtake_wait_mins", 12)),
        }
    return {
        "is_halted": False,
        "location_label": "Moving Normally on Mainline",
        "lat": None,
        "lon": None,
        "reason": "Clear Block",
        "clearance_mins": 0,
    }

def fetch_live_weather_details(lat: float, lon: float, fallback_cap: int = 110) -> dict:
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}&current=temperature_2m,precipitation,visibility"
    )
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            current = resp.json().get("current", {})
            temp = current.get("temperature_2m", 28.0)
            precip = current.get("precipitation", 0.0) or 0.0
            vis = current.get("visibility", 10000) or 10000
            if precip > 2.0 or vis < 1500:
                cap = 65
            elif precip > 0.3 or vis < 4000:
                cap = 85
            else:
                cap = fallback_cap
            return {
                "source": "LIVE OPEN-METEO API",
                "temp_c": temp,
                "precip_mm": precip,
                "visibility_km": round(vis / 1000, 1),
                "speed_cap": cap,
            }
    except Exception:
        pass
    return {
        "source": "SIMULATOR OVERRIDE",
        "temp_c": 29.0,
        "precip_mm": 0.0,
        "visibility_km": 10.0,
        "speed_cap": fallback_cap,
    }

def calculate_dynamic_etas(stations: list[dict], sim_inputs: dict) -> list[dict]:
    initial_delay = int(sim_inputs.get("initial_delay_mins", 0))
    overtake_wait = int(sim_inputs.get("overtake_wait_mins", 0))
    weather_cap = int(sim_inputs.get("weather_speed_cap", 110))
    tsr_zones = int(sim_inputs.get("tsr_zones", 0))
    congestion_mins = int(sim_inputs.get("congestion_mins", 0))
    include_lc = bool(sim_inputs.get("include_lc_delays", True))

    running_delay = initial_delay
    slot_missed = initial_delay > 20
    output = []

    for idx, stn in enumerate(stations):
        row = stn.copy()
        tags = []

        if idx == 0:
            if initial_delay > 0:
                tags.append(f"+{initial_delay}m Upstream Delay")
        else:
            if stn["station_code"] == "VSKP" and overtake_wait > 0:
                running_delay += overtake_wait
                tags.append(f"+{overtake_wait}m Mid-Block Overtake")

            if weather_cap < 110:
                w_pen = 5 if weather_cap == 85 else 10
                running_delay += w_pen
                tags.append(f"+{w_pen}m Weather Cap ({weather_cap} km/h)")

            if tsr_zones > 0 and idx <= 6:
                tsr_pen = tsr_zones * 3
                running_delay += tsr_pen
                tags.append(f"+{tsr_pen}m TSR 30km/h Zones")

            if congestion_mins > 0 and idx >= 4:
                cong_step = max(2, congestion_mins // 3)
                running_delay += cong_step
                tags.append(f"+{cong_step}m Ahead Freight Headway")

            if include_lc and stn["lc_gate_delay_mins"] > 0:
                lc_pen = stn["lc_gate_delay_mins"]
                running_delay += lc_pen
                tags.append(f"+{lc_pen}m LC Gate Queue")

            buf = stn["recovery_buffer_mins"]
            if buf > 0:
                if weather_cap >= 90 and tsr_zones <= 2 and running_delay > 0:
                    recovered = min(buf, running_delay)
                    running_delay -= recovered
                    row["buffer_status"] = f"Recovered -{recovered}m Usable Slack"
                    tags.append(f"-{recovered}m Buffer Recovered")
                else:
                    row["buffer_status"] = "Dead Slack (Speed Capped)"
                    tags.append("0m Dead Slack")
            else:
                row["buffer_status"] = "No Printed Slack"

            if stn["is_reversal_junction"] and running_delay > 15:
                plat_pen = 18
                running_delay += plat_pen
                slot_missed = True
                row["platform_status"] = "Platform Re-Allocated (+18m Outer Hold)"
                tags.append("+18m VSKP Reversal Slot Missed")
            elif slot_missed and stn["station_code"] in ("BZA", "MAS"):
                running_delay += 8
                row["platform_status"] = "Secondary Platform Assigned (+8m)"
                tags.append("+8m Junction Slot Cascade")
            else:
                row["platform_status"] = "Scheduled Platform Locked"

        running_delay = max(0, int(running_delay))
        uncertainty = min(24, 3 + int(stn["distance_km"] / 85))

        row["predicted_delay_mins"] = running_delay
        row["dynamic_eta"] = _add_minutes(stn["scheduled_arrival"], running_delay)
        row["confidence_bounds"] = f"±{uncertainty}m"
        row["attribution_tags"] = tags if tags else ["On-Time Corridor Run"]
        output.append(row)

    return output

def calculate_static_offset_etas(stations: list[dict], initial_delay_mins: int) -> list[dict]:
    results = []
    static_delay = max(0, int(initial_delay_mins))
    for stn in stations:
        static_delay = max(0, static_delay - stn["recovery_buffer_mins"])
        results.append({
            "station_code": stn["station_code"],
            "static_delay_mins": static_delay,
            "static_eta": _add_minutes(stn["scheduled_arrival"], static_delay),
        })
    return results

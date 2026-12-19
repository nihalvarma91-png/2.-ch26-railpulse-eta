from datetime import datetime, timedelta


def _shift_time_str(time_str: str, shift_mins: int) -> str:
    base = datetime.strptime(time_str, "%H:%M")
    return (base + timedelta(minutes=shift_mins)).strftime("%H:%M")


def get_route_stations(train_no: str = "12839") -> list[dict]:
    base_stations = [
        {
            "station_code": "HWH",
            "station_name": "Howrah Jn",
            "lat": 22.5839,
            "lon": 88.3428,
            "distance_km": 0,
            "scheduled_arrival": "23:55",
            "recovery_buffer_mins": 0,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "KGP",
            "station_name": "Kharagpur Jn",
            "lat": 22.3396,
            "lon": 87.3249,
            "distance_km": 116,
            "scheduled_arrival": "01:40",
            "recovery_buffer_mins": 5,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "BBS",
            "station_name": "Bhubaneswar",
            "lat": 20.2663,
            "lon": 85.8436,
            "distance_km": 437,
            "scheduled_arrival": "06:35",
            "recovery_buffer_mins": 5,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "BAM",
            "station_name": "Brahmapur",
            "lat": 19.3075,
            "lon": 84.7963,
            "distance_km": 603,
            "scheduled_arrival": "09:10",
            "recovery_buffer_mins": 0,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "VZM",
            "station_name": "Vizianagaram Jn",
            "lat": 18.1174,
            "lon": 83.3977,
            "distance_km": 820,
            "scheduled_arrival": "12:55",
            "recovery_buffer_mins": 5,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 5,
        },
        {
            "station_code": "VSKP",
            "station_name": "Visakhapatnam Jn",
            "lat": 17.7219,
            "lon": 83.2895,
            "distance_km": 881,
            "scheduled_arrival": "14:15",
            "recovery_buffer_mins": 15,
            "is_reversal_junction": True,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "RJY",
            "station_name": "Rajahmundry",
            "lat": 16.9845,
            "lon": 81.7840,
            "distance_km": 1081,
            "scheduled_arrival": "17:45",
            "recovery_buffer_mins": 5,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 5,
        },
        {
            "station_code": "BZA",
            "station_name": "Vijayawada Jn",
            "lat": 16.5186,
            "lon": 80.6199,
            "distance_km": 1230,
            "scheduled_arrival": "20:30",
            "recovery_buffer_mins": 15,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
        {
            "station_code": "NLR",
            "station_name": "Nellore",
            "lat": 14.4530,
            "lon": 79.9868,
            "distance_km": 1485,
            "scheduled_arrival": "00:25",
            "recovery_buffer_mins": 0,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 5,
        },
        {
            "station_code": "MAS",
            "station_name": "MGR Chennai Central",
            "lat": 13.0827,
            "lon": 80.2750,
            "distance_km": 1661,
            "scheduled_arrival": "03:45",
            "recovery_buffer_mins": 10,
            "is_reversal_junction": False,
            "lc_gate_delay_mins": 0,
        },
    ]

    shift = 120 if train_no == "12841" else 0
    result = []
    for stn in base_stations:
        copy_stn = stn.copy()
        if shift:
            copy_stn["scheduled_arrival"] = _shift_time_str(
                stn["scheduled_arrival"], shift
            )
        result.append(copy_stn)
    return result


def get_route_segments(stations: list[dict]) -> list[dict]:
    segments = []
    for i in range(len(stations) - 1):
        curr_s = stations[i]
        next_s = stations[i + 1]
        segments.append({
            "segment_name": f"{curr_s['station_code']} → {next_s['station_code']}",
            "from_code": curr_s["station_code"],
            "to_code": next_s["station_code"],
            "from_lat": curr_s["lat"],
            "from_lon": curr_s["lon"],
            "to_lat": next_s["lat"],
            "to_lon": next_s["lon"],
            "distance_km": next_s["distance_km"] - curr_s["distance_km"],
        })
    return segments

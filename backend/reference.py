AIRLINES = {
    "DL": {"name": "Delta Air Lines", "skyteam": True, "hubs": ["ATL", "JFK", "LAX", "DTW", "MSP"]},
    "AM": {"name": "Aeromexico", "skyteam": True, "hubs": ["MEX", "GDL", "MTY", "CUN"]},
    "AF": {"name": "Air France", "skyteam": True, "hubs": ["CDG", "ORY", "NCE"]},
    "KL": {"name": "KLM", "skyteam": True, "hubs": ["AMS"]},
    "KE": {"name": "Korean Air", "skyteam": True, "hubs": ["ICN", "GMP"]},
    "ME": {"name": "Middle East Airlines", "skyteam": True, "hubs": ["BEY"]},
    "UX": {"name": "Air Europa", "skyteam": True, "hubs": ["MAD"]},
    "AR": {"name": "Aerolineas Argentinas", "skyteam": True, "hubs": ["EZE", "AEP"]},
    "CI": {"name": "China Airlines", "skyteam": True, "hubs": ["TPE"]},
    "MU": {"name": "China Eastern", "skyteam": True, "hubs": ["PVG", "SHA"]},
    "GA": {"name": "Garuda Indonesia", "skyteam": True, "hubs": ["CGK"]},
    "KQ": {"name": "Kenya Airways", "skyteam": True, "hubs": ["NBO"]},
    "SV": {"name": "Saudia", "skyteam": True, "hubs": ["JED", "RUH"]},
    "RO": {"name": "TAROM", "skyteam": True, "hubs": ["OTP"]},
    "VN": {"name": "Vietnam Airlines", "skyteam": True, "hubs": ["HAN", "SGN"]},
    "VS": {"name": "Virgin Atlantic", "skyteam": True, "hubs": ["LHR"]},
    "MF": {"name": "XiamenAir", "skyteam": True, "hubs": ["XMN"]},
    "SK": {"name": "SAS", "skyteam": True, "hubs": ["CPH", "ARN", "OSL"]},
    "LA": {"name": "LATAM", "skyteam": False, "hubs": ["SCL", "GRU"]},
    "UU": {"name": "Air Austral", "skyteam": False, "hubs": ["RUN"]},
    "AX": {"name": "Partner Carrier AX", "skyteam": False, "hubs": ["MEX"]},
}

AIRPORTS = {
    "ATL": ("Atlanta", 33.64, -84.43), "JFK": ("New York JFK", 40.64, -73.78),
    "LAX": ("Los Angeles", 33.94, -118.41), "DTW": ("Detroit", 42.21, -83.35),
    "MSP": ("Minneapolis", 44.88, -93.22), "LEX": ("Lexington", 38.04, -84.61),
    "MEX": ("Mexico City", 19.44, -99.07), "GDL": ("Guadalajara", 20.52, -103.31),
    "MTY": ("Monterrey", 25.78, -100.11), "CUN": ("Cancun", 21.04, -86.87),
    "CDG": ("Paris CDG", 49.01, 2.55), "ORY": ("Paris Orly", 48.72, 2.38),
    "NCE": ("Nice", 43.66, 7.21), "AMS": ("Amsterdam", 52.31, 4.76),
    "ICN": ("Seoul Incheon", 37.46, 126.44), "GMP": ("Seoul Gimpo", 37.56, 126.80),
    "BEY": ("Beirut", 33.82, 35.49), "MAD": ("Madrid", 40.49, -3.57),
    "EZE": ("Buenos Aires EZE", -34.82, -58.54), "AEP": ("Buenos Aires AEP", -34.56, -58.42),
    "TPE": ("Taipei", 25.08, 121.23), "PVG": ("Shanghai Pudong", 31.14, 121.81),
    "SHA": ("Shanghai Hongqiao", 31.20, 121.34), "CGK": ("Jakarta", -6.13, 106.66),
    "NBO": ("Nairobi", -1.32, 36.93), "JED": ("Jeddah", 21.68, 39.15),
    "RUH": ("Riyadh", 24.96, 46.70), "OTP": ("Bucharest", 44.57, 26.09),
    "HAN": ("Hanoi", 21.22, 105.81), "SGN": ("Ho Chi Minh City", 10.82, 106.66),
    "LHR": ("London Heathrow", 51.47, -0.45), "XMN": ("Xiamen", 24.54, 118.13),
    "CPH": ("Copenhagen", 55.62, 12.66), "ARN": ("Stockholm", 59.65, 17.92),
    "OSL": ("Oslo", 60.19, 11.10), "SCL": ("Santiago", -33.39, -70.79),
    "GRU": ("Sao Paulo", -23.43, -46.47), "RUN": ("La Reunion", -20.89, 55.51),
    "MAA": ("Chennai", 12.99, 80.17),
}

ERROR_STATUSES = ["Business Error", "Validate Error", "Internal Error", "Technical Error"]

PRIORITY_RANK = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def airline_name(code):
    return AIRLINES.get(code, {}).get("name", code)

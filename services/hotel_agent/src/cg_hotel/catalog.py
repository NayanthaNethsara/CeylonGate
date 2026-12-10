"""Cinnamon's own inventory: the hotels the concierge can sell and the fleet that drives
guests between them. Government services (trains, park permits, ETAs) are never listed here;
the concierge reads those live from CeylonGate."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Property:
    property_id: str
    name: str
    town: str
    region: str
    nightly_lkr: int
    blurb: str
    ref_prefix: str


PROPERTIES = {
    "colombo": Property(
        "colombo",
        "Cinnamon Life Colombo",
        "Colombo",
        "city",
        52_000,
        "Harbour-view rooms in the heart of Colombo, 45 minutes from the airport.",
        "CL",
    ),
    "kandy": Property(
        "kandy",
        "Cinnamon Citadel Kandy",
        "Kandy",
        "hill",
        38_000,
        "A riverside retreat on the Mahaweli, ten minutes from the Temple of the Tooth.",
        "CK",
    ),
    "yala": Property(
        "yala",
        "Cinnamon Wild Yala",
        "Yala",
        "wild",
        46_000,
        "Jungle chalets on the edge of Yala National Park, minutes from the gate.",
        "CW",
    ),
    "beach": Property(
        "beach",
        "Cinnamon Bey Beruwala",
        "Beruwala",
        "beach",
        41_000,
        "A beach resort on the south-west coast, two hours from the airport.",
        "CB",
    ),
}

# Places the fleet drives between, with the name a driver would use.
PLACES = {
    "airport": "Bandaranaike International Airport",
    "colombo": PROPERTIES["colombo"].name,
    "kandy": PROPERTIES["kandy"].name,
    "yala": PROPERTIES["yala"].name,
    "beach": PROPERTIES["beach"].name,
    "colombo_fort": "Colombo Fort railway station",
    "kandy_station": "Kandy railway station",
    "ella_station": "Ella railway station",
    "yala_gate": "Yala National Park entrance",
}

# Door-to-door drive minutes for the fleet's usual routes.
DRIVES = {
    ("airport", "colombo"): 45,
    ("colombo", "colombo_fort"): 10,
    ("colombo", "kandy"): 180,
    ("colombo", "yala"): 240,
    ("kandy_station", "kandy"): 20,
    ("kandy", "kandy_station"): 20,
    ("kandy", "yala"): 300,
    ("ella_station", "yala"): 150,
    ("yala", "yala_gate"): 25,
    ("yala", "beach"): 270,
    ("kandy", "beach"): 240,
    ("colombo", "beach"): 75,
    ("colombo", "airport"): 45,
    ("kandy", "airport"): 180,
    ("yala", "airport"): 300,
    ("beach", "airport"): 120,
}

# The vehicles and drivers the fleet agent assigns when it confirms a ride.
VEHICLES = [
    ("Nuwan Perera", "Toyota KDH van, 9 seats", "WP PH-4521"),
    ("Sampath Silva", "Toyota Prius, 3 seats", "WP CBA-7712"),
    ("Ruwan Fernando", "Toyota KDH van, 9 seats", "CP NB-3390"),
    ("Dilshan Jayawardena", "Toyota Axio, 3 seats", "SP KA-1186"),
    ("Chaminda Rathnayake", "Nissan Caravan, 8 seats", "SP LE-2047"),
]


def drive_minutes(origin: str, destination: str) -> int:
    return DRIVES.get((origin, destination)) or DRIVES.get((destination, origin)) or 120


def place(key: str) -> str:
    return PLACES.get(key, key)


def rooms_for(pax: int) -> int:
    return max(1, -(-pax // 3))

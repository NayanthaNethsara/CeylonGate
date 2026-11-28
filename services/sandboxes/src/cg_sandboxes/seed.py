from datetime import date, time, timedelta

from cg_common.quota import citizen_quota
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.common import QuotaPolicy
from cg_sandboxes.models import (
    Base,
    Block,
    Citizen,
    CitizenAlert,
    Park,
    Run,
    Slot,
    Train,
    Traveller,
    VisitHistory,
    WatchlistEntry,
)

SEED_DAYS = 21
CLASS_CAPACITY = {"first": 60, "second": 120, "observation": 40}
DEFAULT_FARES_LKR = {"first": 3000, "second": 1500, "observation": 4000}
SLOT_CAPACITY = 20
BACKGROUND_LOAD = 0.8

TRAINS = [
    (
        "1005",
        "Podi Menike",
        "Kandy",
        "Ella",
        ["Kandy", "Peradeniya", "Hatton", "Nanu Oya", "Haputale", "Ella"],
        time(8, 45),
        time(15, 10),
        {"first": 3000, "second": 1500, "observation": 4000},
    ),
    (
        "1015",
        "Udarata Menike",
        "Kandy",
        "Ella",
        ["Kandy", "Peradeniya", "Hatton", "Nanu Oya", "Haputale", "Ella"],
        time(11, 10),
        time(17, 35),
        {"first": 3000, "second": 1500, "observation": 4000},
    ),
    (
        "1045",
        "Ella Odyssey",
        "Kandy",
        "Ella",
        ["Kandy", "Nanu Oya", "Haputale", "Ella"],
        time(6, 10),
        time(12, 20),
        {"first": 4000, "second": 2500, "observation": 5000},
    ),
    (
        "1047",
        "Denuwara Menike",
        "Kandy",
        "Ella",
        ["Kandy", "Peradeniya", "Nanu Oya", "Ella"],
        time(13, 30),
        time(19, 55),
        {"first": 3000, "second": 1500, "observation": 4000},
    ),
    (
        "1001",
        "Intercity Express",
        "Colombo Fort",
        "Kandy",
        ["Colombo Fort", "Polgahawela", "Peradeniya", "Kandy"],
        time(7, 0),
        time(9, 30),
        {"first": 2200, "second": 1200, "observation": 2800},
    ),
]

TRAVELLERS = [
    ("C01X338815", "DEU", "Anna Müller", date(1984, 4, 2), date(2032, 1, 14)),
    ("C01X561203", "DEU", "Jonas Müller", date(2016, 9, 21), date(2029, 6, 30)),
    ("C01X449271", "DEU", "Lena Müller", date(1986, 7, 9), date(2031, 8, 3)),
    ("GB55710902", "GBR", "Tom Becker", date(1979, 2, 17), date(2027, 5, 2)),
    ("18FR226544", "FRA", "Marie Dubois", date(1990, 11, 5), date(2033, 3, 22)),
    ("N88213409", "NLD", "Sven de Vries", date(1988, 1, 30), date(2031, 10, 1)),
    ("YA4419023", "AUS", "Grace Liu", date(1993, 5, 14), date(2030, 12, 9)),
    ("K72290341", "JPN", "Haruto Sato", date(1975, 8, 8), date(2034, 2, 18)),
    ("P5520187", "IND", "Priya Nair", date(1995, 3, 3), date(2033, 7, 27)),
    ("E99183006", "ESP", "Lucia Romero", date(1982, 12, 12), date(2032, 5, 5)),
    ("X4410922", "USA", "Daniel Brooks", date(1970, 6, 25), date(2031, 1, 19)),
    ("W00000001", "XXX", "Watchlist Test Record", date(1980, 1, 1), date(2031, 1, 1)),
]

CITIZENS = [
    (
        "903450342V",
        "Nimal Perera",
        "+94771234342",
        "si",
        [
            {"name": "Kumari Perera", "nic_no": "926781234V", "relation": "spouse"},
            {"name": "Sunil Perera", "nic_no": "612340987V", "relation": "parent"},
        ],
    ),
    (
        "198845601234",
        "Kavitha Rajan",
        "+94779876543",
        "ta",
        [
            {"name": "Arjun Rajan", "nic_no": "198612304567", "relation": "spouse"},
        ],
    ),
]

PARKS = [
    (
        "yala",
        "Yala National Park",
        "Hambantota",
        1500,
        12000,
        14000,
        ["Leopards", "Sloth Bears", "Coastal Lagoons"],
        [(f"yala-b{n}", f"Block {n}") for n in range(1, 6)],
    ),
    (
        "udawalawe",
        "Udawalawe National Park",
        "Ratnapura",
        1200,
        10500,
        12000,
        ["Wild Elephants", "Reservoir", "Elephant Transit Home"],
        [
            ("udawalawe-b1", "Main Safari Zone"),
            ("udawalawe-b2", "Elephant Transit Corridor"),
        ],
    ),
    (
        "wilpattu",
        "Wilpattu National Park",
        "Anuradhapura",
        1500,
        12000,
        15000,
        ["Natural Villus", "Leopards", "Quiet Forest Trails"],
        [
            ("wilpattu-b1", "Villu Circuit"),
            ("wilpattu-b2", "Maradanmaduwa Zone"),
        ],
    ),
    (
        "horton",
        "Horton Plains National Park",
        "Nuwara Eliya",
        1000,
        9500,
        6000,
        ["World's End", "Baker's Falls", "Cloud Forest"],
        [
            ("horton-b1", "World's End Trail"),
        ],
    ),
]


def _runs_for(start: date, ratio: float) -> list[Run]:
    runs: list[Run] = []
    for offset in range(SEED_DAYS):
        day = start + timedelta(days=offset)
        for train_no, *_ in TRAINS:
            for travel_class, capacity in CLASS_CAPACITY.items():
                quota = citizen_quota(capacity, ratio)
                booked_citizen = quota // 2 if day.month == 12 else 0
                booked_partner = (
                    max(0, int(capacity * BACKGROUND_LOAD) - booked_citizen)
                    if day.month == 12
                    else int(capacity * 0.3)
                )
                runs.append(
                    Run(
                        run_id=f"{train_no}-{day.isoformat()}-{travel_class}",
                        train_no=train_no,
                        date=day,
                        travel_class=travel_class,
                        capacity=capacity,
                        citizen_quota=quota,
                        booked_partner=min(booked_partner, capacity - quota),
                        booked_citizen=booked_citizen,
                        carriages=1,
                    )
                )
    return runs


def _slots_for(start: date, ratio: float) -> list[Slot]:
    slots: list[Slot] = []
    for offset in range(SEED_DAYS):
        day = start + timedelta(days=offset)
        for _park_id, _name, _dist, _c_fee, _f_fee, _j_fee, _hi, blocks in PARKS:
            for block_id, _block_name in blocks:
                for session in ("morning", "afternoon"):
                    slots.append(
                        Slot(
                            slot_id=f"{block_id}-{day.isoformat()}-{session}",
                            block_id=block_id,
                            date=day,
                            session=session,
                            capacity=SLOT_CAPACITY,
                            citizen_quota=citizen_quota(SLOT_CAPACITY, ratio),
                            booked_partner=4,
                            booked_citizen=1,
                        )
                    )
    return slots


async def reset_and_seed(session: AsyncSession, today: date | None = None) -> None:
    start = today or date.today()
    policy = QuotaPolicy()
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(table.delete())

    session.add_all(
        Train(
            train_no=train_no,
            name=name,
            origin=origin,
            destination=destination,
            stops=stops,
            depart_time=depart,
            arrive_time=arrive,
            classes=list(CLASS_CAPACITY),
            fares_lkr=fares,
            active=True,
        )
        for train_no, name, origin, destination, stops, depart, arrive, fares in TRAINS
    )
    session.add_all(_runs_for(start, policy.railways_ratio))
    for park_id, name, district, c_fee, f_fee, j_fee, highlights, blocks in PARKS:
        session.add(
            Park(
                park_id=park_id,
                name=name,
                district=district,
                entry_fee_citizen_lkr=c_fee,
                entry_fee_foreign_lkr=f_fee,
                jeep_fee_lkr=j_fee,
                highlights=highlights,
            )
        )
        session.add_all(
            Block(block_id=block_id, park_id=park_id, name=block_name, status="open")
            for block_id, block_name in blocks
        )
    session.add_all(_slots_for(start, policy.wildlife_ratio))
    session.add_all(
        Traveller(passport_no=no, nationality=nat, full_name=name, dob=dob, passport_expiry=exp)
        for no, nat, name, dob, exp in TRAVELLERS
    )
    session.add_all(
        [
            VisitHistory(
                passport_no="C01X449271",
                name_on_record="Lena Mueller",
                entry_date=date(2024, 3, 11),
                exit_date=date(2024, 3, 25),
                compliant=True,
            ),
            VisitHistory(
                passport_no="18FR226544",
                name_on_record="Marie Dubois",
                entry_date=date(2022, 1, 4),
                exit_date=date(2022, 1, 20),
                compliant=True,
            ),
            VisitHistory(
                passport_no="18FR226544",
                name_on_record="Marie Dubois",
                entry_date=date(2023, 12, 1),
                exit_date=date(2023, 12, 19),
                compliant=True,
            ),
        ]
    )
    session.add(WatchlistEntry(passport_no="W00000001", reason="Test record only"))
    session.add_all(
        Citizen(
            nic_no=nic,
            name=name,
            phone=phone,
            preferred_language=lang,
            companions=companions,
        )
        for nic, name, phone, lang, companions in CITIZENS
    )
    session.add(
        CitizenAlert(
            alert_id="ALT-SEED-01",
            nic_no="903450342V",
            department="railways",
            severity="info",
            title="Kandy-Ella Hill Country Services Active",
            message="Citizen quota (30%) is open on Podi Menike (1005) and Udarata Menike (1015).",
            ref="1005",
            acknowledged=False,
        )
    )
    await session.commit()


async def is_seeded(session: AsyncSession) -> bool:
    return (await session.scalar(select(Park.park_id).limit(1))) is not None

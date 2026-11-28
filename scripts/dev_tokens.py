from cg_common.auth import issue_local_token
from cg_common.config import get_settings

PEOPLE = {
    "warden": ("user:k.perera@wildlife.gov.lk", "k.perera@wildlife.gov.lk", "K. Perera"),
    "immigration officer": (
        "user:r.jayasinghe@immigration.gov.lk",
        "r.jayasinghe@immigration.gov.lk",
        "R. Jayasinghe",
    ),
    "railways supervisor": (
        "user:n.wickramasinghe@railway.gov.lk",
        "n.wickramasinghe@railway.gov.lk",
        "N. Wickramasinghe",
    ),
    "platform admin": (
        "user:a.rajapaksha@ceylongate.gov.lk",
        "a.rajapaksha@ceylongate.gov.lk",
        "A. Rajapaksha",
    ),
    "auditor": ("user:d.silva@ceylongate.gov.lk", "d.silva@ceylongate.gov.lk", "D. Silva"),
    "partner owner": ("user:s.demel@cinnamon.demo", "s.demel@cinnamon.demo", "S. de Mel"),
    "guest": ("anna.mueller", "anna@example.de", "Anna Müller"),
}


def main() -> None:
    if get_settings().auth_provider != "local":
        raise SystemExit("Set AUTH_PROVIDER=local to print development tokens.")
    for label, (subject, email, name) in PEOPLE.items():
        print(
            f"{label}:\n  {issue_local_token(subject, lifetime_seconds=3600, email=email, name=name)}\n"
        )
    print(f"citizen (NIC 903450342V):\n  {issue_local_token('903450342V', lifetime_seconds=3600)}")
    print("\nPartner agents get tokens from POST /local/oauth2/token with client credentials.")


if __name__ == "__main__":
    main()

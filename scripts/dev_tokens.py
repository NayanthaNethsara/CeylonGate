from cg_common.auth import issue_local_token
from cg_common.config import get_settings

STAFF = {
    "warden": ("k.perera@wildlife.gov.lk", "K. Perera"),
    "immigration officer": ("r.jayasinghe@immigration.gov.lk", "R. Jayasinghe"),
    "railways supervisor": ("n.wickramasinghe@railway.gov.lk", "N. Wickramasinghe"),
    "platform admin": ("a.rajapaksha@ceylongate.gov.lk", "A. Rajapaksha"),
    "auditor": ("d.silva@ceylongate.gov.lk", "D. Silva"),
}
PARTNER_OWNER = ("s.demel@cinnamon.demo", "S. de Mel")
CITIZEN_NIC = "903450342V"
GUEST = ("anna@example.de", "Anna Müller")
LIFETIME_SECONDS = 3600


def main() -> None:
    settings = get_settings()
    if settings.auth_provider != "local":
        raise SystemExit("Set AUTH_PROVIDER=local to print development tokens.")
    web_app = settings.wso2_ceylongate_client_id
    for label, (email, name) in STAFF.items():
        token = issue_local_token(
            email,
            lifetime_seconds=LIFETIME_SECONDS,
            email=email,
            name=name,
            azp=web_app,
            email_verified=True,
            amr=["pwd", "totp"],
        )
        print(f"{label} (gov portal API):\n  {token}\n")
    email, name = PARTNER_OWNER
    owner = issue_local_token(
        email,
        lifetime_seconds=LIFETIME_SECONDS,
        email=email,
        name=name,
        azp=web_app,
        email_verified=True,
    )
    print(f"partner owner (gateway /partner/*):\n  {owner}\n")
    citizen = issue_local_token(
        CITIZEN_NIC, lifetime_seconds=LIFETIME_SECONDS, nic=CITIZEN_NIC, azp=web_app
    )
    print(f"citizen NIC {CITIZEN_NIC} (gov portal API /citizen/*):\n  {citizen}\n")
    email, name = GUEST
    guest = issue_local_token(
        email,
        lifetime_seconds=LIFETIME_SECONDS,
        email=email,
        name=name,
        azp=settings.wso2_cinnamon_client_id,
        email_verified=True,
    )
    print(f"hotel guest (hotel agent /api/concierge/*):\n  {guest}\n")
    print("Partner agents get tokens from POST /local/oauth2/token with client credentials.")


if __name__ == "__main__":
    main()

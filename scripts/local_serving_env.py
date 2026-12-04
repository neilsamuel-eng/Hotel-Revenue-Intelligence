"""Write fresh test-only Compose credentials to an ignored file."""

import os
import secrets
from pathlib import Path


def main() -> None:
    target = Path("data/local/serving.env")
    if target.exists():
        print("Using the existing local serving environment.")
        return
    app, admin, signing = (secrets.token_urlsafe(40) for _ in range(3))
    entries = {
        "HOTEL_APP_DB_PASSWORD": app,
        "HOTEL_DB_ADMIN_PASSWORD": admin,
        "HOTEL_SIGNING_KEY": signing,
        "HOTEL_DATABASE_DSN": f"postgresql://hotel_runtime:{app}@advisor-db:5432/hotel",
    }
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in entries.items())
    print("Local serving environment created without printing credentials.")


if __name__ == "__main__":
    main()
import os


def get_port() -> int:
    raw_port = os.getenv("PORT", "8080")
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise RuntimeError("PORT must be an integer") from exc

    if not 1 <= port <= 65535:
        raise RuntimeError("PORT must be between 1 and 65535")

    return port


BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DATABASE_PATH = os.getenv("DATABASE_PATH", "./data/japanbot.db").strip()
PORT = get_port()

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tools.base import Tool

PARAMETERS = {
    "type": "object",
    "properties": {
        "timezone": {
            "type": "string",
            "description": "IANA timezone such as Africa/Cairo. Defaults to the server timezone.",
        }
    },
}


def current_time(arguments):
    timezone_name = (arguments.get("timezone") or "").strip()
    if timezone_name:
        try:
            moment = datetime.now(ZoneInfo(timezone_name))
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown timezone: {timezone_name}") from exc
    else:
        moment = datetime.now().astimezone()
    return moment.strftime("%Y-%m-%d %H:%M:%S %Z (%A)")


def build():
    return Tool(
        name="current_time",
        description="Return the current date and time, optionally for a specific IANA timezone.",
        parameters=PARAMETERS,
        handler=current_time,
    )

"""A pretend outside service. It never uses the network, and knows only this year."""

THIS_YEAR = 2026


def ask_partner(year: int) -> str:
    if year != THIS_YEAR:
        raise ConnectionError("transport.school.internal:8443 refused the connection")
    return "on time"

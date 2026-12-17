"""Calculate the Yucatec Tzolk’in day for a Gregorian civil date."""

import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo

GMT_CORRELATION = 584_283
UNIX_EPOCH = date(1970, 1, 1)
UNIX_EPOCH_JDN = 2_440_588

DAY_NAMES = (
    "Imix’", "Ik’", "Ak’b’al", "K’an", "Chikchan",
    "Kimi", "Manik’", "Lamat", "Muluk", "Ok",
    "Chuwen", "Eb’", "B’en", "Ix", "Men",
    "K’ib’", "Kab’an", "Etz’nab’", "Kawak", "Ajaw",
)


def calculate(day: date) -> tuple[int, str]:
    """Return the day number and name using GMT 584283."""
    julian_day_number = UNIX_EPOCH_JDN + (day - UNIX_EPOCH).days
    elapsed_days = julian_day_number - GMT_CORRELATION
    # Long Count day zero is 4 Ajaw.
    number = (elapsed_days + 3) % 13 + 1
    name = DAY_NAMES[(elapsed_days + 19) % len(DAY_NAMES)]
    return number, name


HAAB_MONTHS = (
    "Pop", "Wo’", "Sip", "Sotz’", "Sek", "Xul", "Yaxk’in", "Mol", "Ch’en",
    "Yax", "Sak’", "Keh", "Mak", "K’ank’in", "Muwan", "Pax", "K’ayab’",
    "Kumk’u", "Wayeb’",
)


def _elapsed_days(day: date) -> int:
    return UNIX_EPOCH_JDN + (day - UNIX_EPOCH).days - GMT_CORRELATION


def long_count(day: date) -> tuple[int, int, int, int, int]:
    """Return (b'ak'tun, k'atun, tun, winal, k'in) using GMT 584283."""
    elapsed = _elapsed_days(day)
    if elapsed < 0:
        raise ValueError("date precedes the Long Count epoch")
    baktun, rest = divmod(elapsed, 144_000)
    katun, rest = divmod(rest, 7_200)
    tun, rest = divmod(rest, 360)
    winal, kin = divmod(rest, 20)
    return baktun, katun, tun, winal, kin


def haab(day: date) -> tuple[int, str]:
    """Return the Haab' day (0-19, 0-4 in Wayeb') and month name."""
    # Long Count day zero is 8 Kumk'u: position 17 * 20 + 8 in the year.
    position = (_elapsed_days(day) + 348) % 365
    month, number = divmod(position, 20)
    return number, HAAB_MONTHS[month]


def written_date(day: date) -> str:
    """Return the Long Count, Tzolk'in and Haab' date written out in Latin script."""
    count = ".".join(str(part) for part in long_count(day))
    number, name = calculate(day)
    haab_number, month = haab(day)
    return f"{count} · {number} {name} {haab_number} {month}"


def oslo_today() -> date:
    return datetime.now(ZoneInfo("Europe/Oslo")).date()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "date", nargs="?", metavar="YYYY-MM-DD",
        help="Gregorian date (default: today in Europe/Oslo)",
    )
    args = parser.parse_args()
    if args.date is None:
        day = oslo_today()
    else:
        try:
            day = date.fromisoformat(args.date)
        except ValueError:
            parser.error("expected a valid Gregorian date in YYYY-MM-DD format")
        if day.isoformat() != args.date:
            parser.error("expected a valid Gregorian date in YYYY-MM-DD format")

    number, name = calculate(day)
    print(f"{number} {name}")


if __name__ == "__main__":
    main()

# Tzolk’in date calculator

Run from the repository root with Python 3.9 or later and the system’s IANA
time zone data.

```sh
python3 components/tzolkin/tzolkin.py
python3 components/tzolkin/tzolkin.py 2012-12-21
```

The first command uses today’s civil date in `Europe/Oslo`, including daylight
saving time. The second uses an explicit proleptic Gregorian date and prints
`4 Ajaw`. Successful output is a single line containing the number and name.

## Calendar convention

The day names follow the Yucatec Mayan column of the Smithsonian’s day-name
table, with title casing. The name cycle is listed in the code from Imix’ to
Ajaw. The 13 numbers and 20 names each advance by one per civil day, so the
same pair recurs every 260 days.
[Smithsonian NMAI, *The Maya Calendar System*, Table 2](https://maya.nmai.si.edu/sites/default/files/resources/The%20Maya%20Calendar%20System.pdf)

Each Gregorian date gets the integer Julian day number at noon on that
date. Subtracting the Goodman–Martínez–Thompson correlation constant
`584283` yields the elapsed Long Count days. Day zero is **4 Ajaw**. For
elapsed day `d`, the number is `1 + (d + 3) % 13` and the zero-based name
index is `(d + 19) % 20`. The noon convention labels dates for the
arithmetic. The display changes at Oslo civil midnight.
[U.S. Naval Observatory, Julian Date Converter](https://aa.usno.navy.mil/data/JulianDate)
[Mark Van Stone, “Correlating the Maya Calendar and Ours”](https://www.famsi.org/research/vanstone/2012/2012Part4.pdf)

## Verification

```sh
python3 -B -m unittest discover -s components/tzolkin -v
```

The fixtures use 1–5 December 2004 from Pitts’s published table and
21 December 2012 from the Smithsonian. Pitts’s spellings are normalized
to the Smithsonian’s Yucatec forms. The 2004 dates exercise the number
wrap from 13 to 1 and the name wrap from Ajaw to Imix’. Fixed UTC instants
exercise Oslo midnight in winter and summer.
[Mark Pitts, *Maya Glyphs*, Book 2, Appendix 2](https://www.famsi.org/research/pitts/MayaGlyphsBook2.pdf)
[Smithsonian NMAI, *Living Maya Time* glossary](https://maya.nmai.si.edu/sites/default/files/resources/site-glossary-en.pdf)

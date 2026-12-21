"""Date-specific notes for the ChaacUX preview."""

from dataclasses import dataclass
from datetime import date

HISTORICAL_SOURCE = "https://www.famsi.org/mayawriting/dictionary/montgomery/daysigns.htm"
CONTEMPORARY_SOURCE = (
    "https://maya.nmai.si.edu/sites/default/files/resources/"
    "The%20Meaning%20of%20the%20Days%20in%20the%20Maya%20Sacred%20Calendar.pdf#page=3"
)


@dataclass(frozen=True)
class Annotation:
    historical: str
    kiche_name: str
    contemporary: str
    invitation: str


ANNOTATIONS = {
    date(2026, 11, 23): Annotation(
        "Montgomery catalogs Chicchan as the fifth day sign (T764).",
        "Kan",
        "Komon Tohil associates Kan with asking for strength and health and letting go of anger.",
        "Restore equilibrium. Address one irritating problem, or deliberately leave a working system undisturbed.",
    ),
    date(2026, 11, 24): Annotation(
        "Montgomery catalogs Kimi as the sixth day sign (T509hv).",
        "Kame",
        "Komon Tohil connects Kame with death and the owl that announces it.",
        "Retire something obsolete. Review unused configuration, but remove nothing without a backup.",
    ),
    date(2026, 11, 25): Annotation(
        "Montgomery catalogs Manik’ as the seventh day sign (T671).",
        "Kej",
        "Komon Tohil links Kej with the deer and the four corners of the Earth.",
        "Strengthen the foundations. Verify a backup or check configuration reproducibility.",
    ),
    date(2026, 11, 26): Annotation(
        "Montgomery catalogs Lamat as the eighth day sign (T510).",
        "Q’anil",
        "Komon Tohil connects Q’anil with seeds, the color yellow, and the seasons.",
        "Plant one small improvement without expanding it into a larger project.",
    ),
    date(2026, 11, 27): Annotation(
        "Montgomery catalogs Muluk as the ninth day sign (T513).",
        "Toj",
        "Komon Tohil connects Toj with offerings and identifies it as the nawal of fire.",
        "Practice reciprocity. Document a useful discovery, credit a contributor, or share a small improvement.",
    ),
}


def annotation_for(day: date) -> Annotation | None:
    return ANNOTATIONS.get(day)

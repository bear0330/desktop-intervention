from enum import IntEnum


class Effect(IntEnum):
    GRAYSCALE = 1
    INVERSION = 2
    RED = 3

    @classmethod
    def fromName(cls, name):
        member = cls.__members__.get(name.upper())
        if member is None:
            raise ValueError("Unknown display effect")
        return member


class DisplayResource:
    EFFECTS = "/api/v1/display/effects"
    INTERVENTION = "/api/v1/display/intervention"
    MAX_DURATION_SECONDS = 900
    DEFAULT_API_URL = "http://127.0.0.1:8765"

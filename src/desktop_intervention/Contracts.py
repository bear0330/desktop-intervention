from enum import IntEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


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

class AlertKind(IntEnum):
    BEEP = 1
    SPEECH = 2
    NOTIFICATION = 3
    DIALOG = 4

    @classmethod
    def fromName(cls, name):
        member = cls.__members__.get(name.upper())
        if member is None:
            raise ValueError("Unknown alert kind")

        return member


class InterventionResource:
    CAPABILITIES = "/api/v1/capabilities"
    INTERVENTIONS = "/api/v1/interventions"
    ALERTS = "/api/v1/alerts"
    ALERT = ALERTS + "/{kind}"
    MIN_REPEAT_SECONDS = 5


class AlertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    durationSeconds: int = Field(strict=True, ge=1, le=DisplayResource.MAX_DURATION_SECONDS)
    message: str = Field(default="", max_length=300)
    title: str = Field(default="Desktop Intervention", max_length=80)
    frequencyHz: int = Field(default=500, strict=True, ge=200, le=2000)
    toneMilliseconds: int = Field(default=500, strict=True, ge=50, le=1000)
    repeatIntervalSeconds: int = Field(default=0, strict=True, ge=0, le=DisplayResource.MAX_DURATION_SECONDS)
    rate: int = Field(default=0, strict=True, ge=-5, le=5)
    volume: int = Field(default=70, strict=True, ge=0, le=80)

    @field_validator("title", "message")
    @classmethod
    def validatePlainText(cls, value):
        if any(char in value for char in ('~', '"')) or any(not char.isprintable() for char in value):
            raise ValueError("Use plain printable text without NirCmd variable or quote syntax")

        return value

    @field_validator("repeatIntervalSeconds")
    @classmethod
    def validateRepeat(cls, value):
        if 0 < value < InterventionResource.MIN_REPEAT_SECONDS:
            raise ValueError("Repeat interval must be zero or at least five seconds")

        return value

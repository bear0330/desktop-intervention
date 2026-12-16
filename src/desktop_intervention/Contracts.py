from enum import IntEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class NamedKind(IntEnum):
    @classmethod
    def fromName(cls, name):
        member = cls.__members__.get(name.upper())
        if member is None:
            raise ValueError(f"Unknown {cls.__name__}: {name}")

        return member


class Effect(NamedKind):
    GRAYSCALE = 1
    INVERSION = 2
    RED = 3


class DisplayResource:
    EFFECTS = "/api/v1/display/effects"
    INTERVENTION = "/api/v1/display/intervention"
    MAX_DURATION_SECONDS = 900
    DEFAULT_API_URL = "http://127.0.0.1:8765"


class AlertKind(NamedKind):
    BEEP = 1
    SPEECH = 2
    NOTIFICATION = 3
    DIALOG = 4


class InterventionResource:
    CAPABILITIES = "/api/v1/capabilities"
    INTERVENTIONS = "/api/v1/interventions"
    ALERTS = "/api/v1/alerts"
    ALERT = ALERTS + "/{kind}"
    OVERLAY = "/api/v1/overlay"
    MIN_REPEAT_SECONDS = 5
    MAX_OVERLAY_SECONDS = 60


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


class OverlayKind(NamedKind):
    OVERLAY = 5


class OverlayMode(NamedKind):
    BANNER = 1
    CENTER = 2
    FULLSCREEN = 3


class OverlayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=240)
    mode: str = "fullscreen"
    durationSeconds: int = Field(strict=True, ge=1, le=InterventionResource.MAX_OVERLAY_SECONDS)
    opacity: float = Field(default=0.85, ge=0.2, le=1.0, strict=True)
    backgroundColor: str = Field(default="#181818", pattern=r"^#[0-9A-Fa-f]{6}$")
    textColor: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$")
    fontSize: int = Field(default=28, strict=True, ge=12, le=64)
    monitor: int | None = Field(default=None, strict=True, ge=0, le=32)
    clickThrough: bool = Field(default=True, strict=True)
    dismissOnEscape: bool = Field(default=True, strict=True)

    @field_validator("message")
    @classmethod
    def validateMessage(cls, value):
        if not value.strip() or any(not char.isprintable() for char in value):
            raise ValueError("Overlay message must be nonempty printable text")

        return value

    @field_validator("mode")
    @classmethod
    def validateMode(cls, value):
        return OverlayMode.fromName(value).name.lower()

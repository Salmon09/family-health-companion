from typing import Literal, Optional

from pydantic import BaseModel, Field

Language = Literal["english", "semi_english"]


class Condition(BaseModel):
    name: str
    plain_explanation: str = ""
    status: str = ""  # e.g. "healed", "ongoing", "surgery planned"


class Medicine(BaseModel):
    name: str
    dose: str = ""
    frequency: str = ""
    duration: str = ""


class FollowUp(BaseModel):
    what: str
    date: Optional[str] = None  # ISO date if known
    doctor: str = ""


class ReportSummary(BaseModel):
    patient_name: str = ""
    age: str = ""
    hospital: str = ""
    report_date: str = ""
    summary_plain: str = ""
    conditions: list[Condition] = Field(default_factory=list)
    procedures: list[str] = Field(default_factory=list)
    medicines: list[Medicine] = Field(default_factory=list)
    follow_ups: list[FollowUp] = Field(default_factory=list)
    questions_for_doctor: list[str] = Field(default_factory=list)
    warning_signs: list[str] = Field(default_factory=list)
    diet_tags: list[str] = Field(default_factory=list)
    source: Literal["ai", "offline"] = "offline"


class MemberIn(BaseModel):
    name: str
    relation: str = ""
    age: Optional[int] = None
    vegetarian: bool = True
    diet_tags: list[str] = Field(default_factory=list)


class Member(MemberIn):
    id: int


class ReminderIn(BaseModel):
    member_id: int
    title: str
    kind: Literal["medicine", "checkup", "physio", "test", "other"] = "other"
    due_date: Optional[str] = None
    time_of_day: Optional[str] = None
    repeat: Literal["none", "daily", "weekly", "monthly"] = "none"


class Reminder(ReminderIn):
    id: int
    done: bool = False


class DietRow(BaseModel):
    time: str
    label: str
    items: str


class DietPlan(BaseModel):
    member_name: str
    language: Language
    tags: list[str]
    rows: list[DietRow]
    eat_often: list[str]
    avoid: list[str]


class Hospital(BaseModel):
    name: str
    lat: float
    lon: float
    distance_km: float
    phone: str = ""
    address: str = ""
    maps_url: str

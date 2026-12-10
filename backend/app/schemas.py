from typing import List, Literal, Optional, Annotated
from pydantic import BaseModel, Field


PositiveId = Annotated[int, Field(gt=0, le=2_147_483_647)]
ShortText = Annotated[str, Field(min_length=1, max_length=120)]
TopicSlug = Annotated[str, Field(min_length=1, max_length=80)]


class RegisterRequest(BaseModel):
    email: str = Field(max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="Друг", max_length=120)
    guest_profile_id: Optional[PositiveId] = None
    role: Literal["school", "spo", "parent"] = "school"


class LoginRequest(BaseModel):
    email: str = Field(max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(max_length=128)


class ProfilePayload(BaseModel):
    id: Optional[PositiveId] = None
    label: str = Field(default="Основной профиль", max_length=120)
    role: Literal["school", "spo", "parent"] = "school"
    grade: Optional[int] = Field(default=9, ge=7, le=11)
    fgos_code: Optional[str] = Field(default=None, max_length=32)
    fgos_name: Optional[str] = Field(default=None, max_length=200)
    industry: str = Field(default="ИТ и связь", max_length=120)
    target_profession: Optional[str] = Field(default=None, max_length=160)
    goal_mode: Literal["college", "vuz", "internship", "combo"] = "college"
    city: str = Field(default="Москва", max_length=120)
    format_pref: str = Field(default="Любой", max_length=64)
    gpa: Optional[float] = Field(default=None, ge=2, le=5)
    budget_rub: int = Field(default=0, ge=0, le=100_000_000)
    hours_per_week: int = Field(default=5, ge=1, le=25)
    target_year: int = Field(default=2027, ge=2026, le=2100)
    interests: List[ShortText] = Field(default_factory=list, max_length=40)
    skills: List[ShortText] = Field(default_factory=list, max_length=40)
    quiz_answers: List[Annotated[int, Field(ge=0, le=5)]] = Field(default_factory=list, max_length=3)


class PlanBuildRequest(BaseModel):
    profile_id: Optional[PositiveId] = None
    profile: Optional[ProfilePayload] = None
    program_ids: List[PositiveId] = Field(default_factory=list, max_length=3)
    trigger_reason: Optional[str] = Field(default=None, max_length=120)


class HoursUpdateRequest(BaseModel):
    hours_per_week: int = Field(ge=1, le=25)


class StepToggleRequest(BaseModel):
    status: Literal["todo", "done"]


class AchievementCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["github", "olympiad", "certificate"] = "github"
    proof_url_or_code: str = Field(min_length=1, max_length=500)
    covered_topic_slugs: List[TopicSlug] = Field(default_factory=list, max_length=30)


class SyntheticVuzSwitchRequest(BaseModel):
    version: Literal["v1", "v2", "v3"]


class AgentCheckRequest(BaseModel):
    program_ids: Optional[List[PositiveId]] = Field(default=None, max_length=40)
    use_llm: bool = False


class QuizRequest(BaseModel):
    answers: List[Annotated[int, Field(ge=0, le=5)]] = Field(min_length=3, max_length=3)
    role: Literal["school", "spo", "parent"] = "school"
    use_llm: bool = False


class ProfileImportRequest(BaseModel):
    code: str = Field(min_length=12, max_length=80)

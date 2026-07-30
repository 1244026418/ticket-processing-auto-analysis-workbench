from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


Priority = Literal["P0", "P1", "P2"]
TicketStatus = Literal["pending", "processing", "closed"]
TicketChannel = Literal["web", "email", "phone", "app"]


class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=8, max_length=5000)
    requester_name: str = Field(default="匿名用户", min_length=1, max_length=50)
    contact: str = Field(default="", max_length=120)
    channel: TicketChannel = "web"


class TicketStatusUpdate(BaseModel):
    status: TicketStatus
    note: str = Field(default="", max_length=300)


class AnalysisRun(BaseModel):
    mode: Literal["deepseek", "rules"] = "deepseek"


class AnalysisEdit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: Optional[str] = Field(default=None, min_length=2, max_length=30)
    priority: Optional[Priority] = None
    summary: Optional[str] = Field(default=None, min_length=4, max_length=500)
    suggested_role: Optional[str] = Field(default=None, min_length=2, max_length=50)
    suggested_team: Optional[str] = Field(default=None, min_length=2, max_length=50)
    can_auto_handle: Optional[bool] = None
    action_suggestion: Optional[str] = Field(default=None, min_length=4, max_length=1000)
    missing_information: Optional[List[str]] = None
    review_note: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def require_a_change(self):
        editable = (
            self.category,
            self.priority,
            self.summary,
            self.suggested_role,
            self.suggested_team,
            self.can_auto_handle,
            self.action_suggestion,
            self.missing_information,
        )
        if all(value is None for value in editable):
            raise ValueError("至少需要修改一个分析字段")
        return self


class AnalysisConfirm(BaseModel):
    review_note: str = Field(default="", max_length=300)

from pydantic import BaseModel, Field

NOT_SPECIFIED = "Not specified"
FORMATS = ("executive", "detailed", "brief", "actions")


class ActionItem(BaseModel):
    task: str
    assignee: str = NOT_SPECIFIED
    deadline: str = NOT_SPECIFIED
    status: str = "Open"


class SummaryData(BaseModel):
    overview: str = ""
    executive_summary: str = ""
    detailed_summary: str = ""
    discussion_points: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)

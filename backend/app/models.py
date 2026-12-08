from typing import Any, Literal
from pydantic import BaseModel, Field


EventCategory = Literal[
    "workshop",
    "seminar",
    "internship",
    "project",
    "institutional_event",
]
WritingStyle = Literal["academic", "technical", "executive"]
ReportLength = Literal["concise", "standard", "detailed"]
DeliverableType = Literal["full_report", "executive_summary"]


class UserRegister(BaseModel):
    email: str
    name: str
    password: str
    role: Literal["organizer", "admin"] = "organizer"


class UserLogin(BaseModel):
    email: str
    password: str
    remember: bool = False


class ProfileUpdate(BaseModel):
    name: str | None = None
    current_password: str | None = None
    new_password: str | None = None


class BrandingConfig(BaseModel):
    institution_name: str = "Department of Computer Science & Engineering"
    primary_color: str = "#1E3A5F"
    accent_color: str = "#2B6CB0"
    font_family: str = "Georgia"
    header_text: str = "Official Institutional Event Report"
    footer_text: str = "Verified Event Documentation · EventScribe AI"
    logo_path: str | None = None
    signature_left_label: str = "Event Coordinator"
    signature_left_name: str = ""
    signature_right_label: str = "Head of Department / Principal"
    signature_right_name: str = ""


class EventCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    category: EventCategory = "workshop"
    department: str = ""
    institution: str = ""
    event_date: str = ""
    end_date: str = ""
    venue: str = ""
    mode: str = "Offline"
    organizer_name: str = ""
    coordinator_email: str = ""
    target_audience: str = ""
    objectives: str = ""
    description: str = ""
    branding: BrandingConfig = Field(default_factory=BrandingConfig)


class EventUpdate(BaseModel):
    title: str | None = None
    category: EventCategory | None = None
    department: str | None = None
    institution: str | None = None
    event_date: str | None = None
    end_date: str | None = None
    venue: str | None = None
    mode: str | None = None
    organizer_name: str | None = None
    coordinator_email: str | None = None
    target_audience: str | None = None
    objectives: str | None = None
    description: str | None = None
    status: str | None = None
    branding: BrandingConfig | None = None


class FactUpdate(BaseModel):
    value: str
    status: Literal["verified", "rejected", "extracted"] = "verified"


class FactCreate(BaseModel):
    field_key: str
    field_label: str
    value: str
    source_quote: str = "Manually entered in Verification Center"


class ContradictionResolve(BaseModel):
    resolved_value: str


class ReportGenerateRequest(BaseModel):
    event_id: str
    template_id: str
    writing_style: WritingStyle = "academic"
    report_length: ReportLength = "standard"
    deliverable_type: DeliverableType = "full_report"
    custom_instructions: str = ""


class SectionRegenerateRequest(BaseModel):
    section_id: str
    writing_style: WritingStyle | None = None
    instruction: str = ""
    preview: bool = False


class EvidenceRef(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_or_row: str = ""
    excerpt: str = ""


class ReportSectionBlock(BaseModel):
    id: str
    title: str
    content: str
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    missing_placeholders: list[str] = Field(default_factory=list)
    table_data: dict[str, Any] | None = None
    chart_path: str | None = None
    image_paths: list[str] = Field(default_factory=list)
    word_count: int = 0
    optional: bool = False
    align: str | None = None
    needs_reverify: bool = False


class DocumentFormat(BaseModel):
    """Document-wide layout. Missing on older reports, so every field has a default."""

    theme: str = "institutional"
    font_family: str = "Times New Roman"
    font_size_pt: float = 12
    text_color: str = "#1e293b"
    body_align: str = "justify"
    line_spacing: float = 1.15
    space_after_pt: float = 8
    page_size: str = "A4"
    orientation: str = "portrait"
    margin_top_in: float = 1
    margin_bottom_in: float = 1
    margin_left_in: float = 1
    margin_right_in: float = 1
    border: str = "none"
    border_color: str = "#1E3A5F"
    border_width_pt: float = 1.25
    border_line: str = "solid"
    accent_color: str = "#1E3A5F"
    heading1_size_pt: float = 16
    heading2_size_pt: float = 13
    title_size_pt: float = 18
    title_align: str = "center"
    header_institution: str = ""
    header_department: str = ""
    header_text: str = ""
    footer_text: str = ""
    show_page_numbers: bool = True
    page_number_align: str = "center"


class ReportDocumentModel(BaseModel):
    title: str
    subtitle: str = ""
    category: str
    writing_style: str = "academic"
    report_length: str = "standard"
    deliverable_type: str = "full_report"
    mock_banner: str | None = None
    metadata_table: list[dict[str, str]] = Field(default_factory=list)
    sections: list[ReportSectionBlock] = Field(default_factory=list)
    branding: BrandingConfig = Field(default_factory=BrandingConfig)
    sources_appendix: list[dict[str, str]] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    document_format: DocumentFormat = Field(default_factory=DocumentFormat)


class ReportSaveRequest(BaseModel):
    title: str | None = None
    status: Literal["draft", "reviewed", "final"] | None = None
    document_model: ReportDocumentModel
    change_note: str = "Manual edit in Report Editor"


class SettingsUpdate(BaseModel):
    llm_provider: Literal["mock", "ollama", "groq"] | None = None
    groq_api_key: str | None = None
    groq_model: str | None = None
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    institution_name: str | None = None
    header_text: str | None = None
    footer_text: str | None = None
    primary_color: str | None = None
    accent_color: str | None = None


class TemplateSectionWrite(BaseModel):
    id: str = ""
    title: str
    query: str = ""
    extras: str = "none"


class TemplateWriteRequest(BaseModel):
    name: str
    description: str = ""
    categories: list[str] = Field(default_factory=lambda: ["workshop"])
    writing_style: str = "academic"
    default_length: str = "standard"
    sections: list[TemplateSectionWrite] = Field(default_factory=list)
    layout: dict[str, Any] = Field(default_factory=dict)
    template_type: str = "custom"
    source_kind: Literal["custom", "college"] = "custom"


class TemplateSelectRequest(BaseModel):
    event_id: str
    template_id: str


class ProviderTestRequest(BaseModel):
    provider: Literal["mock", "ollama", "groq"]
    groq_api_key: str | None = None
    groq_model: str | None = None
    ollama_base_url: str | None = None
    ollama_model: str | None = None

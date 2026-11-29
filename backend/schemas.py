"""Pydantic v2 request and response validation schemas for GrowthPilot AI API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ICPWeightsUpdate(BaseModel):
    vertical_fit: float = Field(allow_inf_nan=False, ge=0.0, le=1.0)
    search_demand_spike: float = Field(allow_inf_nan=False, ge=0.0, le=1.0)
    budget_potential: float = Field(allow_inf_nan=False, ge=0.0, le=1.0)
    signal_recency: float = Field(allow_inf_nan=False, ge=0.0, le=1.0)


class OutreachDecisionRequest(BaseModel):
    account_id: str = Field(min_length=3, max_length=32)
    status: Literal["draft", "approved_for_export", "rejected"]
    email_subject: str | None = Field(default=None, max_length=240)
    email_draft: str | None = Field(default=None, max_length=4000)
    linkedin_draft: str | None = Field(default=None, max_length=2000)
    reviewer_note: str | None = Field(default=None, max_length=500)


class MediaSimulationRequest(BaseModel):
    segment_id: str = Field(min_length=3, max_length=16)
    budget_usd: float = Field(allow_inf_nan=False, ge=5000.0, le=2_000_000.0)
    flight_weeks: int = Field(allow_inf_nan=False, ge=1, le=52)
    placement_mix: Literal["app_native_search", "partner_booking_confirm", "destination_takeover"] = "app_native_search"
    advertiser_name: str | None = Field(default=None, max_length=120)


class AssetStatusUpdate(BaseModel):
    status: Literal["Approved", "Pending QA", "Missing"]


class FeedbackSubmitRequest(BaseModel):
    account_id: str = Field(min_length=3, max_length=32)
    submitted_by: str = Field(min_length=2, max_length=80)
    submitted_by_team: Literal["Sales", "Ad Ops", "Account Mgmt", "Support"]
    feedback_type: Literal["bug", "feature_request", "question", "other"]
    product_area: Literal[
        "Campaign Buying",
        "Targeting & Audience Data",
        "Ad Ops & Trafficking",
        "Reporting & Attribution",
        "Demand Gen Tools",
        "Unclear",
    ]
    urgency: Literal["high", "medium", "low"]
    escalate_now: bool = False
    product_opp_id: str | None = Field(default="", max_length=24)
    feedback_text: str = Field(min_length=5, max_length=1000)


class RiceUpdateRequest(BaseModel):
    reach: float = Field(allow_inf_nan=False, ge=1.0, le=10.0)
    impact: float = Field(allow_inf_nan=False, ge=0.25, le=3.0)
    confidence: float = Field(allow_inf_nan=False, ge=0.1, le=1.0)
    effort: float = Field(allow_inf_nan=False, ge=0.5, le=20.0)
    status: Literal["Shipped", "Planned (Q1)", "In Discovery", "Backlog"] | None = None


class ReleaseApprovalRequest(BaseModel):
    approved: bool
    reviewer_note: str | None = Field(default=None, max_length=500)

"""污染复采调度接口：可复采来源筛选、签条领取/确认、改派申请与裁决、采样回报。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.schemas import (
    ActionResult,
    ClaimSlipPayload,
    DispatchConfirmPayload,
    MaterialPayload,
    ReassignDecisionPayload,
    ReassignPayload,
)
from app.services.resampling import resampling_service

router = APIRouter(prefix="/api/resampling", tags=["污染复采调度"])


@router.get("/claimable")
def claimable(sea_area: str | None = Query(default=None)) -> dict[str, Any]:
    """筛出所选海域仍未经复核、可领取复采签条的来源。"""
    return resampling_service.claimable_sources(sea_area)


@router.get("/slips")
def list_slips() -> dict[str, Any]:
    slips = resampling_service.list_slips()
    return {"items": slips, "total": len(slips)}


@router.get("/requests")
def list_requests() -> dict[str, Any]:
    requests = resampling_service.list_requests()
    return {"items": requests, "total": len(requests)}


@router.get("/slips/{slip_id}")
def get_slip(slip_id: int) -> dict[str, Any]:
    slip = resampling_service.get_slip(slip_id)
    if slip is None:
        return ActionResult(ok=False, message=f"复采签条 {slip_id} 不存在").model_dump()
    return slip


@router.post("/slips/claim")
def claim_slip(payload: ClaimSlipPayload) -> ActionResult:
    slip, message = resampling_service.claim_slip(
        pollution_id=payload.pollution_id,
        point=payload.point,
        time_window=payload.time_window,
        team=payload.team,
        operator=payload.operator,
    )
    return ActionResult(ok=slip is not None, message=message, entry=slip)


@router.post("/slips/{slip_id}/confirm-field")
def confirm_field(slip_id: int, payload: DispatchConfirmPayload) -> ActionResult:
    slip, message = resampling_service.confirm_field(slip_id, payload.operator)
    return ActionResult(ok=slip is not None, message=message, entry=slip)


@router.post("/requests")
def create_reassign(payload: ReassignPayload) -> ActionResult:
    request, message = resampling_service.create_reassign(
        slip_id=payload.slip_id,
        target_pollution_id=payload.target_pollution_id,
        team=payload.team,
        operator=payload.operator,
        reason=payload.reason,
    )
    return ActionResult(ok=request is not None, message=message, entry=request)


@router.post("/requests/{request_id}/dispatch")
def confirm_dispatch(request_id: int, payload: DispatchConfirmPayload) -> ActionResult:
    request, message = resampling_service.mark_request_dispatched(request_id, payload.operator)
    return ActionResult(ok=request is not None, message=message, entry=request)


@router.post("/requests/{request_id}/decision")
def decide_reassign(request_id: int, payload: ReassignDecisionPayload) -> ActionResult:
    request, message = resampling_service.decide_reassign(
        request_id, approve=payload.approve, operator=payload.operator, decision_note=payload.note
    )
    return ActionResult(ok=request is not None, message=message, entry=request)


@router.post("/slips/{slip_id}/materials")
def report_materials(slip_id: int, payload: MaterialPayload) -> ActionResult:
    slip, message = resampling_service.report_materials(
        slip_id,
        operator=payload.operator,
        material=payload.material,
        sample_code=payload.sample_code,
        observed=payload.observed,
    )
    return ActionResult(ok=slip is not None, message=message, entry=slip)


@router.get("/report-materials")
def report_materials(sea_area: str = Query(..., description="评价海域")) -> dict[str, Any]:
    """评价报告按污染复采签条取实际回报的现场材料。"""
    return resampling_service.materials_for_report(sea_area)

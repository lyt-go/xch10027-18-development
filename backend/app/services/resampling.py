"""污染复采调度领域服务。

围绕污染复采签条（resampling_slip）与改派申请（reassign_request）实现：
- 可复采对象筛选：只列出所选海域仍未经复核的来源，已排除/已复核来源不可领取；
- 同点同窗唯一有效签条：同复采点同时段只允许一张未失效签条；
- 改派冲突留痕：改派申请与原班出现场确认并存且未定稿时，原签条冻结；
- 采样材料归源：现场样品始终挂在实际执行来源的签条下，评价报告按签条取证。
"""
from __future__ import annotations

from typing import Any

from app.store import store

# 签条与申请的状态常量，避免状态字符串散落各处。
SLIP_DISPATCHED = "已派遣"          # 已领取，尚未出现场确认
SLIP_FIELD_CONFIRMED = "现场已确认"  # 原班已确认出动
SLIP_LOCKED = "调度冻结"            # 存在未定稿改派申请，等待裁决
SLIP_WITHDRAWN = "已撤回"           # 改派接纳后原签条失效
SLIP_SAMPLED = "已采样"             # 现场已回报材料
SLIP_CLOSED = "已复核"              # 复查结论已定稿

SLIP_ACTIVE = (SLIP_DISPATCHED, SLIP_FIELD_CONFIRMED, SLIP_LOCKED, SLIP_SAMPLED)

REQUEST_PENDING = "待裁决"
REQUEST_APPROVED = "已接纳"
REQUEST_REJECTED = "已驳回"

# 已完成复核的排查状态/污染程度，不允许再领取复采签条。
REVIEWED_POLLUTION_STATUS = ("已确认", "已复核")
EXCLUDED_LEVEL = "已排除"


class ResamplingService:
    """污染复采签条与改派申请的调度服务，不继承通用骨架，规则独立成域。"""

    SLIP_MODULE = "resampling_slip"
    REQUEST_MODULE = "reassign_request"
    POLLUTION_MODULE = "pollution_source"

    # ── 可复采对象筛选 ───────────────────────────────────────

    def claimable_sources(self, sea_area: str | None = None) -> dict[str, Any]:
        """筛出可领取复采签条的来源：所属海域仍未经复核，且未被排除。

        已经排除的邻段油迹、同海域已复核来源都不会出现；同时给出每条来源当前
        在同海域占用的有效签条数，便于排查员判断点位余量。
        """
        rows = store.rows(self.POLLUTION_MODULE)
        slips = store.rows(self.SLIP_MODULE)
        items: list[dict[str, Any]] = []
        for row in rows:
            if sea_area and sea_area not in str(row.get("排查区域", "")):
                continue
            if not self._is_open_source(row):
                continue
            area = str(row.get("排查区域", ""))
            active = [
                s for s in slips
                if s.get("status") in SLIP_ACTIVE and area in str(s.get("sea_area", ""))
            ]
            items.append({
                "pollution_id": row["id"],
                "sea_area": area,
                "pollution_type": row.get("污染类型", ""),
                "suspected_source": row.get("疑似来源", ""),
                "review_state": "未经复核",
                "active_slip_count": len(active),
                "claimable": True,
            })
        return {"sea_area": sea_area or "", "total": len(items), "items": items}

    @staticmethod
    def _is_open_source(row: dict[str, Any]) -> bool:
        if row.get("status") in REVIEWED_POLLUTION_STATUS:
            return False
        if row.get("排查状态") in REVIEWED_POLLUTION_STATUS:
            return False
        if str(row.get("污染程度", "")) == EXCLUDED_LEVEL:
            return False
        return True

    # ── 签条查询 ─────────────────────────────────────────────

    def list_slips(self) -> list[dict[str, Any]]:
        return list(store.rows(self.SLIP_MODULE))

    def list_requests(self) -> list[dict[str, Any]]:
        return list(store.rows(self.REQUEST_MODULE))

    def get_slip(self, slip_id: int) -> dict[str, Any] | None:
        return store.find(self.SLIP_MODULE, slip_id)

    def get_request(self, request_id: int) -> dict[str, Any] | None:
        return store.find(self.REQUEST_MODULE, request_id)

    # ── 领取签条 ─────────────────────────────────────────────

    def claim_slip(
        self,
        *,
        pollution_id: int,
        point: str,
        time_window: str,
        team: str,
        operator: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """按筛选出的可复采来源领取污染复采签条，同点同窗冲突直接拒绝。"""
        with store.edit(self.SLIP_MODULE):
            source = store.find(self.POLLUTION_MODULE, pollution_id)
            if source is None:
                return None, f"排查记录 {pollution_id} 不存在，无法领取复采签条"
            if not self._is_open_source(source):
                return None, "该来源已经复核或已排除，不在可复采范围内，不能占点"
            conflict = self._find_window_conflict(point, time_window)
            if conflict is not None:
                return None, (
                    f"{point} 在{time_window}已有有效签条 #{conflict['id']}"
                    f"（来源 {conflict.get('source_label', '')}），同点同窗只能有一张有效签条"
                )
            rows = store.rows(self.SLIP_MODULE)
            slip = {
                "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
                "pollution_id": pollution_id,
                "source_label": source.get("疑似来源", ""),
                "sea_area": source.get("排查区域", ""),
                "point": point,
                "time_window": time_window,
                "team": team,
                "operator": operator,
                "status": SLIP_DISPATCHED,
                "pending": True,
                "abnormal": False,
                "field_confirmed": False,
                "field_confirmed_at": None,
                "actual_source": source.get("疑似来源", ""),
                "review_evidence": "",
                "materials": [],
                "handover": None,
                "history": [
                    {
                        "action": "领取签条",
                        "operator": operator,
                        "detail": f"{team} 按来源「{source.get('疑似来源','')}」领取{point} {time_window}复采签条",
                    }
                ],
            }
            rows.append(slip)
            return slip, f"复采签条 #{slip['id']} 已领取，待出现场确认"

    def _find_window_conflict(self, point: str, time_window: str) -> dict[str, Any] | None:
        for slip in store.rows(self.SLIP_MODULE):
            if slip.get("status") not in SLIP_ACTIVE:
                continue
            if slip.get("point") == point and slip.get("time_window") == time_window:
                return slip
        return None

    # ── 出现场确认 ───────────────────────────────────────────

    def confirm_field(self, slip_id: int, operator: str) -> tuple[dict[str, Any] | None, str]:
        """原班发出出现场确认；若改派申请未定稿，签条进入调度冻结而非直接出动。"""
        with store.edit(self.SLIP_MODULE):
            slip = store.find(self.SLIP_MODULE, slip_id)
            if slip is None:
                return None, f"复采签条 {slip_id} 不存在"
            if slip["status"] in (SLIP_WITHDRAWN, SLIP_CLOSED):
                prefix = "" if str(slip["status"]).startswith("已") else "已"
                return None, f"签条 #{slip_id} {prefix}{slip['status']}，不能再确认出现场"
            pending = [
                r for r in store.rows(self.REQUEST_MODULE)
                if r.get("slip_id") == slip_id and r.get("status") == REQUEST_PENDING
            ]
            slip["field_confirmed"] = True
            slip["field_confirmed_at"] = self._now()
            if pending:
                slip["status"] = SLIP_LOCKED
                detail = (
                    f"{operator} 已确认出现场，但改派申请 #{pending[0]['id']} 尚未定稿，签条冻结等待调度"
                )
            else:
                slip["status"] = SLIP_FIELD_CONFIRMED
                detail = f"{operator} 确认出现场，签条进入「{SLIP_FIELD_CONFIRMED}」"
            slip["history"].append({"action": "出现场确认", "operator": operator, "detail": detail})
            return slip, detail

    # ── 改派申请 ─────────────────────────────────────────────

    def create_reassign(
        self,
        *,
        slip_id: int,
        target_pollution_id: int,
        team: str,
        operator: str,
        reason: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """另一班按调度流程，对同一时段同一复采点提交改派申请。"""
        with store.edit(self.REQUEST_MODULE):
            slip = store.find(self.SLIP_MODULE, slip_id)
            if slip is None:
                return None, f"复采签条 {slip_id} 不存在，无法改派"
            if slip["status"] in (SLIP_WITHDRAWN, SLIP_CLOSED):
                return None, f"原签条 #{slip_id} 已{slip['status']}，改派无意义"
            if slip.get("materials"):
                return None, (
                    f"签条 #{slip_id} 已出现场并回报采样材料，不能再改派；"
                    "样品保留在实际执行来源下，应按原复查结论走复核"
                )
            requests = store.rows(self.REQUEST_MODULE)
            if any(r.get("slip_id") == slip_id and r.get("status") == REQUEST_PENDING for r in requests):
                return None, f"签条 #{slip_id} 已有未定稿改派申请，不能重复提交"
            target = store.find(self.POLLUTION_MODULE, target_pollution_id)
            if target is None:
                return None, f"目标排查记录 {target_pollution_id} 不存在"
            if not self._is_open_source(target):
                return None, "改派目标来源已经复核或已排除，不能作为复采来源"
            if target.get("疑似来源") == slip.get("source_label"):
                return None, "改派目标与原签条来源相同，无需改派"
            # 同点同窗校验：目标来源在该点位/时段不得另有有效签条（原签条本身除外）。
            blocked = self._find_window_conflict(slip["point"], slip["time_window"])
            if blocked is not None and blocked["id"] != slip_id:
                return None, (
                    f"{slip['point']} {slip['time_window']}已被签条 #{blocked['id']} 占用，改派无法落签"
                )
            request = {
                "id": max((int(r.get("id", 0)) for r in requests), default=0) + 1,
                "slip_id": slip_id,
                "point": slip["point"],
                "time_window": slip["time_window"],
                "origin_pollution_id": slip["pollution_id"],
                "origin_source": slip["source_label"],
                "target_pollution_id": target_pollution_id,
                "target_source": target.get("疑似来源", ""),
                "team": team,
                "operator": operator,
                "reason": reason,
                "status": REQUEST_PENDING,
                "pending": True,
                "abnormal": False,
                "rival_confirmed": False,
                "decision": None,
                "history": [
                    {
                        "action": "提交改派",
                        "operator": operator,
                        "detail": (
                            f"{team} 申请把 {slip['point']} {slip['time_window']} 的复采来源"
                            f"由「{slip['source_label']}」改派为「{target.get('疑似来源','')}」：{reason}"
                        ),
                    }
                ],
            }
            requests.append(request)
        # 改派进入未定稿：原签条冻结，两个派遣请求并存等待裁决。
        self._freeze_slip(slip_id, request["id"], operator)
        return request, f"改派申请 #{request['id']} 已提交，原签条 #{slip_id} 冻结待裁决"

    def _freeze_slip(self, slip_id: int, request_id: int, operator: str) -> None:
        with store.edit(self.SLIP_MODULE):
            slip = store.find(self.SLIP_MODULE, slip_id)
            if slip is None or slip["status"] == SLIP_LOCKED:
                return
            previous = slip["status"]
            slip["status"] = SLIP_LOCKED
            slip["history"].append({
                "action": "调度冻结",
                "operator": operator,
                "detail": f"改派申请 #{request_id} 未定稿，签条由「{previous}」冻结；同点同窗两张派遣请求冲突待决",
            })

    def mark_request_dispatched(self, request_id: int, operator: str) -> tuple[dict[str, Any] | None, str]:
        """另一班从改派任务确认出动；与原班的出现场确认构成两边各自留痕。"""
        with store.edit(self.REQUEST_MODULE):
            request = store.find(self.REQUEST_MODULE, request_id)
            if request is None:
                return None, f"改派申请 {request_id} 不存在"
            if request["status"] != REQUEST_PENDING:
                return None, f"改派申请 #{request_id} 已{request['status']}，无需再确认出动"
            request["rival_confirmed"] = True
            request["history"].append({
                "action": "出动确认",
                "operator": operator,
                "detail": f"{request.get('team','')} 从改派任务确认出动，与原班出现场确认并存待调度裁决",
            })
            return request, f"改派申请 #{request_id} 已记录另一班出动确认"

    # ── 调度裁决 ─────────────────────────────────────────────

    def decide_reassign(
        self, request_id: int, *, approve: bool, operator: str, decision_note: str = ""
    ) -> tuple[dict[str, Any] | None, str]:
        """调度在出现场前对改派申请裁决；接纳则原签条撤回并落到接手来源。"""
        request = store.find(self.REQUEST_MODULE, request_id)
        if request is None:
            return None, f"改派申请 {request_id} 不存在"
        if request["status"] != REQUEST_PENDING:
            return None, f"改派申请 #{request_id} 已定稿为「{request['status']}」，不能重复裁决"
        slip_id = request["slip_id"]
        origin = store.find(self.SLIP_MODULE, slip_id)
        if origin is None:
            return None, f"原签条 {slip_id} 已不存在，裁决中止"
        if origin.get("materials"):
            return None, "原签条已有现场采样材料，出现场后不再接纳改派，应驳回并按原来源复查"

        if approve:
            return self._approve_reassign(request, origin, operator, decision_note)
        return self._reject_reassign(request, origin, operator, decision_note)

    def _approve_reassign(
        self, request: dict, origin: dict, operator: str, note: str
    ) -> tuple[dict[str, Any] | None, str]:
        slip_id = origin["id"]
        # 先在签条表内开新签并撤回原签，保证同点同窗始终只有一张有效签条。
        with store.edit(self.SLIP_MODULE):
            # 事务内重新取活对象：事务外查到的 origin 不会随事务记录一起落库。
            live_origin = store.find(self.SLIP_MODULE, slip_id)
            if live_origin is None:
                return None, f"原签条 {slip_id} 已不存在，裁决中止"
            conflict = self._find_window_conflict(live_origin["point"], live_origin["time_window"])
            if conflict is not None and conflict["id"] != slip_id:
                return None, (
                    f"{live_origin['point']} {live_origin['time_window']}已被签条 #{conflict['id']} 占用，无法接纳改派"
                )
            rows = store.rows(self.SLIP_MODULE)
            new_slip = {
                "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
                "pollution_id": request["target_pollution_id"],
                "source_label": request["target_source"],
                "sea_area": live_origin["sea_area"],
                "point": live_origin["point"],
                "time_window": live_origin["time_window"],
                "team": request["team"],
                "operator": request["operator"],
                "status": SLIP_DISPATCHED,
                "pending": True,
                "abnormal": False,
                "field_confirmed": bool(request.get("rival_confirmed")),
                "field_confirmed_at": self._now() if request.get("rival_confirmed") else None,
                "actual_source": request["target_source"],
                "review_evidence": "",
                "materials": [],
                "handover": {
                    "from_slip": slip_id,
                    "from_source": request["origin_source"],
                    "to_source": request["target_source"],
                    "request_id": request["id"],
                    "reason": request.get("reason", ""),
                },
                "history": [
                    {
                        "action": "改派接签",
                        "operator": operator,
                        "detail": (
                            f"调度接纳改派 #{request['id']}，接手来源「{request['target_source']}」，"
                            f"原签条 #{slip_id}（{request['origin_source']}）撤回"
                        ),
                    }
                ],
            }
            if request.get("rival_confirmed"):
                new_slip["status"] = SLIP_FIELD_CONFIRMED
            rows.append(new_slip)

            live_origin["status"] = SLIP_WITHDRAWN
            live_origin["pending"] = False
            live_origin["handover"] = {
                "withdrawn_for_request": request["id"],
                "successor_slip": new_slip["id"],
                "successor_source": request["target_source"],
                "operator": operator,
            }
            live_origin["history"].append({
                "action": "签条撤回",
                "operator": operator,
                "detail": (
                    f"出现场前调度接纳改派 #{request['id']}，本签条撤回；"
                    f"接手人 {request['team']}/{request['operator']}，新签条 #{new_slip['id']}"
                ),
            })
            new_id = new_slip["id"]

        with store.edit(self.REQUEST_MODULE):
            latest = store.find(self.REQUEST_MODULE, request["id"])
            latest["status"] = REQUEST_APPROVED
            latest["pending"] = False
            latest["decision"] = {
                "approved": True,
                "operator": operator,
                "note": note or "出现场前接纳改派",
                "successor_slip": new_id,
            }
            latest["history"].append({
                "action": "调度裁决",
                "operator": operator,
                "detail": f"接纳改派：原签条 #{slip_id} 撤回，新签条 #{new_id} 落于「{latest['target_source']}」",
            })
        return latest, (
            f"改派已接纳：原签条 #{slip_id} 撤回（可查撤回记录与接手人），新签条 #{new_id} 落于"
            f"「{request['target_source']}」"
        )

    def _reject_reassign(
        self, request: dict, origin: dict, operator: str, note: str
    ) -> tuple[dict[str, Any] | None, str]:
        slip_id = origin["id"]
        with store.edit(self.REQUEST_MODULE):
            live_request = store.find(self.REQUEST_MODULE, request["id"])
            if live_request is None:
                return None, f"改派申请 {request['id']} 已不存在"
            live_request["status"] = REQUEST_REJECTED
            live_request["pending"] = False
            live_request["decision"] = {"approved": False, "operator": operator, "note": note or "调度驳回改派"}
            live_request["history"].append({
                "action": "调度裁决",
                "operator": operator,
                "detail": f"驳回改派：潮沟3号点同窗仍由原签条 #{slip_id}（{live_request['origin_source']}）执行",
            })
        with store.edit(self.SLIP_MODULE):
            slip = store.find(self.SLIP_MODULE, slip_id)
            if slip is not None and slip["status"] == SLIP_LOCKED:
                target = SLIP_FIELD_CONFIRMED if slip.get("field_confirmed") else SLIP_DISPATCHED
                slip["status"] = target
                slip["history"].append({
                    "action": "冻结解除",
                    "operator": operator,
                    "detail": f"改派 #{request['id']} 已驳回，签条恢复「{target}」，继续按原来源复查",
                })
        return live_request, f"改派已驳回：原签条 #{slip_id} 恢复有效，按原来源「{live_request['origin_source']}」复查"

    # ── 采样回报 ─────────────────────────────────────────────

    def report_materials(
        self, slip_id: int, *, operator: str, material: str, sample_code: str, observed: str
    ) -> tuple[dict[str, Any] | None, str]:
        """现场把实际采样材料回报到签条，材料始终挂在实际执行来源下。"""
        with store.edit(self.SLIP_MODULE):
            slip = store.find(self.SLIP_MODULE, slip_id)
            if slip is None:
                return None, f"复采签条 {slip_id} 不存在"
            if slip["status"] in (SLIP_WITHDRAWN, SLIP_CLOSED):
                prefix = "" if str(slip["status"]).startswith("已") else "已"
                return None, f"签条 #{slip_id} {prefix}{slip['status']}，不能回报采样材料"
            entry = {
                "sample_code": sample_code,
                "material": material,
                "observed": observed,
                "operator": operator,
                "reported_at": self._now(),
                "executed_source": slip["actual_source"],
                "point": slip["point"],
                "time_window": slip["time_window"],
            }
            slip.setdefault("materials", []).append(entry)
            # 评价证据写明本次实际按哪个来源复查（含改派交汇关系）。
            evidence = (
                f"{slip['point']} {slip['time_window']} 实际按来源「{slip['actual_source']}」复查，"
                f"样品 {sample_code}：{material}；现场观察：{observed}"
            )
            if slip.get("handover"):
                evidence += (
                    f"；本签条由改派承接，原来源「{slip['handover'].get('from_source','')}」"
                    f"的签条 #{slip['handover'].get('from_slip','')} 已撤回"
                )
            slip["review_evidence"] = evidence
            slip["status"] = SLIP_SAMPLED
            slip["history"].append({
                "action": "采样回报",
                "operator": operator,
                "detail": f"样品 {sample_code} 归入实际执行来源「{slip['actual_source']}」",
            })
            return slip, f"采样材料已回报到签条 #{slip_id}，归源于「{slip['actual_source']}」"

    # ── 评价报告取证 ─────────────────────────────────────────

    def materials_for_report(self, sea_area: str) -> dict[str, Any]:
        """评价报告按污染复采签条取实际回报的现场材料。"""
        slips = [
            s for s in store.rows(self.SLIP_MODULE)
            if sea_area in str(s.get("sea_area", "")) and s.get("materials")
        ]
        materials: list[dict[str, Any]] = []
        for slip in slips:
            for material in slip["materials"]:
                materials.append({
                    "slip_id": slip["id"],
                    "point": slip["point"],
                    "time_window": slip["time_window"],
                    "executed_source": slip["actual_source"],
                    "origin_source": slip.get("handover", {}).get("from_source") if slip.get("handover") else slip["actual_source"],
                    "reassigned": bool(slip.get("handover")),
                    "sample_code": material.get("sample_code", ""),
                    "material": material.get("material", ""),
                    "observed": material.get("observed", ""),
                    "operator": material.get("operator", ""),
                    "reported_at": material.get("reported_at", ""),
                    "review_evidence": slip.get("review_evidence", ""),
                })
        return {
            "sea_area": sea_area,
            "total": len(materials),
            "materials": materials,
            "note": "评价证据仅取实际回报到复采签条的现场材料，并注明实际复查来源",
        }

    @staticmethod
    def _now() -> str:
        from datetime import datetime
        return datetime.now().isoformat(timespec="seconds")


resampling_service = ResamplingService()

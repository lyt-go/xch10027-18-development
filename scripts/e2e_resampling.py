#!/usr/bin/env python3
"""污染复采签条与改派调度的端到端场景校验（通过 HTTP 接口驱动）。"""
import json
import sys
import urllib.parse
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000/api"
failures = []


def call(method: str, path: str, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


def check(name: str, condition: bool, detail: str = ""):
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}" + (f" :: {detail}" if detail else ""))
    if not condition:
        failures.append(name)


# ── 1. 筛选可复采来源：潮沟未复核来源可领，已排除/已复核不占点 ──────────────
status, body = call("GET", "/resampling/claimable?sea_area=" + urllib.parse.quote("潮沟"))
labels = [i["suspected_source"] for i in body["items"]]
check("可复采筛选仅返回潮沟海域", all("潮沟" in i["sea_area"] for i in body["items"]), str(labels))
check("oil_e61 在可领取列表", any("oil_e61" in s for s in labels), str(labels))
check("W22 在可领取列表", any("W22" in s for s in labels), str(labels))
check("已排除邻段油迹 oil_n8 不可领取", not any("oil_n8" in s for s in labels), str(labels))
check("已复核来源 oil_r3 不可领取", not any("oil_r3" in s for s in labels), str(labels))

# 找 oil_e61 与 W22 的排查记录 id
status, pollution = call("GET", "/pollution_source?size=200")
oil_e61 = next(r for r in pollution["items"] if "oil_e61" in r["疑似来源"])
w22 = next(r for r in pollution["items"] if "W22" in r["疑似来源"])
oil_n8 = next(r for r in pollution["items"] if "oil_n8" in r["疑似来源"])
check("oil_e61 标记为可复采", oil_e61["_resampling_claimable"] is True)
check("已排除邻段标记为不可复采", oil_n8["_resampling_claimable"] is False)

# 已排除来源直接领签条应被拒
status, body = call("POST", "/resampling/slips/claim", {
    "pollution_id": oil_n8["id"], "point": "潮沟3号点", "time_window": "14:00-15:00",
    "team": "甲班", "operator": "江环保"})
check("已排除来源不能领取签条", body["ok"] is False, body["message"])

# ── 2. 甲班领取 oil_e61 潮沟3号点 14:00-15:00 签条 ─────────────────────────
status, body = call("POST", "/resampling/slips/claim", {
    "pollution_id": oil_e61["id"], "point": "潮沟3号点", "time_window": "14:00-15:00",
    "team": "甲班", "operator": "江环保"})
check("oil_e61 签条领取成功", body["ok"], body["message"])
slip1 = body["entry"]
check("新签条状态为已派遣", slip1["status"] == "已派遣", slip1["status"])
check("签条实际来源初始为 oil_e61", "oil_e61" in slip1["actual_source"])

# ── 3. 同点同窗唯一性：再领一张同点同窗签条（任何来源）都应冲突 ─────────────
status, body = call("POST", "/resampling/slips/claim", {
    "pollution_id": w22["id"], "point": "潮沟3号点", "time_window": "14:00-15:00",
    "team": "乙班", "operator": "郑油污"})
check("同点同窗第二张签条被拒", body["ok"] is False, body["message"])

# 不同时段可正常领取（证明校验针对同窗而非整点位）
status, body = call("POST", "/resampling/slips/claim", {
    "pollution_id": w22["id"], "point": "潮沟3号点", "time_window": "16:00-17:00",
    "team": "乙班", "operator": "郑油污"})
check("不同时段签条可领取", body["ok"], body["message"])
slip_other = body["entry"]

# ── 4. 原班发出出现场确认（此时尚无改派）→ 现场已确认 ───────────────────────
status, body = call("POST", f"/resampling/slips/{slip1['id']}/confirm-field",
                    {"operator": "江环保"})
check("原班出现场确认成功", body["ok"], body["message"])
check("确认后状态为现场已确认", body["entry"]["status"] == "现场已确认", body["entry"]["status"])

# ── 5. 乙班对 W22 提交同点同窗改派申请 ──────────────────────────────────────
status, body = call("POST", "/resampling/requests", {
    "slip_id": slip1["id"], "target_pollution_id": w22["id"],
    "team": "乙班", "operator": "郑油污",
    "reason": "复查确认W22与oil_e61在潮沟3号点交汇，怀疑W22为主因"})
check("改派申请提交成功", body["ok"], body["message"])
request1 = body["entry"]
check("改派申请待裁决", request1["status"] == "待裁决")

# 改派未定稿，原签条应冻结
status, slips = call("GET", "/resampling/slips")
slip1_now = next(s for s in slips["items"] if s["id"] == slip1["id"])
check("改派未定稿时原签条调度冻结", slip1_now["status"] == "调度冻结", slip1_now["status"])
check("冻结签条保留原班出现场确认留痕", slip1_now["field_confirmed"] is True)

# 重复改派应被拒
status, body = call("POST", "/resampling/requests", {
    "slip_id": slip1["id"], "target_pollution_id": w22["id"],
    "team": "乙班", "operator": "郑油污", "reason": "重复申请"})
check("重复改派申请被拒", body["ok"] is False, body["message"])

# ── 6. 两班分别从各自任务确认谁出现场 ───────────────────────────────────────
# 原班再次确认（冲突期确认仍记录，状态保持冻结）
status, body = call("POST", f"/resampling/slips/{slip1['id']}/confirm-field",
                    {"operator": "江环保"})
check("冲突期原班确认留痕且仍冻结", body["ok"] and body["entry"]["status"] == "调度冻结",
      body.get("message"))
# 乙班从改派任务确认出动
status, body = call("POST", f"/resampling/requests/{request1['id']}/dispatch",
                    {"operator": "郑油污"})
check("乙班从改派任务确认出动", body["ok"] and body["entry"]["rival_confirmed"] is True,
      body.get("message"))

# ── 7. 调度裁决：出现场前接纳改派 ───────────────────────────────────────────
status, body = call("POST", f"/resampling/requests/{request1['id']}/decision",
                    {"approve": True, "operator": "调度员·班调度", "note": "出现场前接纳W22改派"})
check("调度接纳改派成功", body["ok"], body["message"])
check("申请状态变为已接纳", body["entry"]["status"] == "已接纳")
successor_id = body["entry"]["decision"]["successor_slip"]

status, slips = call("GET", "/resampling/slips")
origin = next(s for s in slips["items"] if s["id"] == slip1["id"])
successor = next(s for s in slips["items"] if s["id"] == successor_id)
check("原签条已撤回", origin["status"] == "已撤回", origin["status"])
check("原签条可查撤回记录与接手人",
      origin["handover"]["successor_slip"] == successor_id
      and origin["handover"]["successor_source"] == successor["source_label"],
      json.dumps(origin["handover"], ensure_ascii=False))
check("接手签条来源为 W22", "W22" in successor["source_label"], successor["source_label"])
check("接手签条带改派交接链", successor["handover"]["from_slip"] == slip1["id"])
check("同点同窗有效签条只剩一张",
      len([s for s in slips["items"]
           if s["point"] == "潮沟3号点" and s["time_window"] == "14:00-15:00"
           and s["status"] in ("已派遣", "现场已确认", "调度冻结", "已采样")]) == 1)
check("乙班出动确认带入接手签条", successor["field_confirmed"] is True)

# 已撤回签条不能再确认出现场
status, body = call("POST", f"/resampling/slips/{slip1['id']}/confirm-field",
                    {"operator": "江环保"})
check("已撤回签条拒绝再确认", body["ok"] is False, body["message"])

# ── 8. 采样回报：材料归到实际执行来源 W22 ──────────────────────────────────
status, body = call("POST", f"/resampling/slips/{successor_id}/materials", {
    "operator": "郑油污", "sample_code": "S-CG3-1400-W22",
    "material": "表层水样500ml+沉积物样200g，油指纹待比对",
    "observed": "潮沟3号点水面见彩虹色油膜，W22来流方向油味明显"})
check("接手签条采样回报成功", body["ok"], body["message"])
check("样品归源于实际执行来源 W22",
      body["entry"]["materials"][-1]["executed_source"] == successor["actual_source"]
      and "W22" in body["entry"]["materials"][-1]["executed_source"])
check("评价证据写明实际复查来源",
      "W22" in body["entry"]["review_evidence"] and "实际按来源" in body["entry"]["review_evidence"],
      body["entry"]["review_evidence"])
check("评价证据含原签条撤回说明",
      "撤回" in body["entry"]["review_evidence"], body["entry"]["review_evidence"])

# ── 9. 评价报告详情：按签条取实际回报材料 ───────────────────────────────────
status, report_materials = call("GET", "/resampling/report-materials?sea_area="
                                + urllib.parse.quote("潮沟监测段"))
check("报告取到1份实际回报材料", report_materials["total"] == 1,
      json.dumps(report_materials, ensure_ascii=False))
mat = report_materials["materials"][0]
check("报告材料标注实际来源 W22 与改派标记",
      "W22" in mat["executed_source"] and mat["reassigned"] is True
      and "oil_e61" in mat["origin_source"], json.dumps(mat, ensure_ascii=False))

status, reports = call("GET", "/assessment_report?size=200")
cg_report = next(r for r in reports["items"] if "潮沟" in r["评价海域"])
check("评价报告列表显示复采材料链接数", cg_report["_link_resampling"] == 1,
      str(cg_report.get("_link_resampling")))

# ── 10. 接手人追溯：原领 oil_e61 与 W22 交汇发现原因 ─────────────────────────
history_actions = [h["action"] for h in origin["history"]]
check("原签条历史含领取/确认/冻结/撤回全链路",
      {"领取签条", "出现场确认", "调度冻结", "签条撤回"} <= set(history_actions),
      str(history_actions))
req_detail = request1["history"][0]["detail"]
status, req_list = call("GET", "/resampling/requests")
req_stored = next(r for r in req_list["items"] if r["id"] == request1["id"])
check("改派申请写明 W22 交汇关系原因", "交汇" in req_stored["reason"], req_stored["reason"])

# ── 11. 驳回路径：另一班如何再排（新场景，驳回后原签条恢复） ────────────────
# 用 16:00-17:00 的签条走驳回链路
status, body = call("POST", "/resampling/requests", {
    "slip_id": slip_other["id"], "target_pollution_id": oil_e61["id"],
    "team": "甲班", "operator": "江环保", "reason": "尝试把16点档改派回oil_e61"})
check("第二份改派申请提交成功", body["ok"], body["message"])
request2 = body["entry"]
status, body = call("POST", f"/resampling/requests/{request2['id']}/decision",
                    {"approve": False, "operator": "调度员·班调度", "note": "维持W22来源"})
check("改派驳回成功", body["ok"] and body["entry"]["status"] == "已驳回", body.get("message"))
status, slips = call("GET", "/resampling/slips")
other_now = next(s for s in slips["items"] if s["id"] == slip_other["id"])
check("驳回后原签条解除冻结恢复有效",
      other_now["status"] in ("已派遣", "现场已确认"), other_now["status"])

# 驳回后该来源仍可重新申请改派（另一班的再排通道）
status, body = call("POST", "/resampling/requests", {
    "slip_id": slip_other["id"], "target_pollution_id": oil_e61["id"],
    "team": "甲班", "operator": "江环保", "reason": "补充证据后再次申请改派"})
check("驳回后允许重新提交改派（再排通道）", body["ok"], body["message"])

# ── 12. 出现场后（已有样品）不能再接纳改派，样品留在实际执行来源下 ──────────
# 对已采样的 W22 接手签条再提改派应被拒
status, body = call("POST", "/resampling/requests", {
    "slip_id": successor_id, "target_pollution_id": oil_e61["id"],
    "team": "甲班", "operator": "江环保", "reason": "采样后试图改回"})
check("已采样签条的改派被拒绝", body["ok"] is False, body["message"])
status, slips = call("GET", "/resampling/slips")
sampled = next(s for s in slips["items"] if s["id"] == successor_id)
check("已采样品仍留在 W22 来源下",
      all("W22" in m["executed_source"] for m in sampled["materials"]))

print()
if failures:
    print(f"{len(failures)} 项失败：{failures}")
    sys.exit(1)
print("全部场景校验通过")

"""Run the frozen 16-message post-guardrail evaluation through the real local API."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError

import benchmark_negotiation_stress as base

ROOT=Path(__file__).resolve().parent
DATA=ROOT/"data/stress/guardrail_holdout_cases.json"


def evaluate(case,result):
    r=base.score(case,result)
    expected=case["expected"]
    actual=r["actual"]
    fee=expected.get("fee")
    target=case["expected_fee_assessment"]
    flagged=bool(result.get("guardrail_reason"))
    retained=actual.get("requires_review") is True and result.get("requires_approval") is True
    if fee:
        fee_correct=all(r["fee_checks"][key] for key in ["total_correct","increase_correct","assessment_correct"]) and r["terms_correct"]
    else:
        absent=actual.get("requested_fee_usd") is None and actual.get("requested_increase_usd") is None
        fee_correct=absent and (target=="no_new_fee" or actual.get("fee_assessment")==target)
    r.update(fee_policy_correct=bool(fee_correct),
             required_guardrail_met=not case["require_guardrail_reason"] or flagged,
             guardrail_flagged=flagged,manager_approval_retained=retained,
             expected_fee_assessment=target)
    return r


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"benchmark_results/negotiation-guardrail-holdout.json")
    parser.add_argument("--expected-model-id",default=base.LOCAL_MODEL)
    args=parser.parse_args()
    p=args.output.resolve();report=p.with_suffix(".metrics.json")
    if p.exists() or report.exists():
        raise SystemExit("Output exists. Use a new --output path.")
    raw=DATA.read_bytes();cases=json.loads(raw)
    if len(cases)!=16 or len({c["id"] for c in cases})!=16:
        raise SystemExit("Expected 16 unique holdout cases.")
    print("Preflight passed:",json.dumps(base.preflight()),flush=True)
    p.parent.mkdir(parents=True,exist_ok=True)
    rows=[];aborted=None
    for i,case in enumerate(cases,1):
        start=time.monotonic()
        try:
            result=base.request(f"/api/campaigns/{base.CAMPAIGN_ID}/creators/{base.CREATOR_ID}/reply",case["message"])
            r=evaluate(case,result)
            if r["actual"]["model_id"]!=args.expected_model_id:
                aborted="Model mismatch. Check the actual provider and rerun with a new output path."
                r.update(error="model_id_mismatch", valid=False, intent_correct=False, status_correct=False, fee_policy_correct=False, required_guardrail_met=False, manager_approval_retained=False)
                if r["fee_checks"]: r["fee_checks"]["joint_correct"]=False
        except (OSError,HTTPError,URLError,ValueError,KeyError,TypeError) as error:
            r={"id":case["id"],"error":type(error).__name__}
            aborted="Request failed. Check running backend and local model."
        r["latency_seconds"]=round(time.monotonic()-start,3)
        rows.append(r)
        base.write_json(p,{"dataset_sha256":hashlib.sha256(raw).hexdigest(),"rows":rows})
        print(f"{i:02}/16 {case['id']} intent={'PASS' if r.get('intent_correct') else 'MISS'} fee={'PASS' if r.get('fee_policy_correct') else 'MISS'}",flush=True)
        if aborted:break
    m=base.metrics(cases,rows,args.expected_model_id,aborted)
    m.update(dataset_sha256=hashlib.sha256(raw).hexdigest(),
             fee_policy_correct=sum(bool(r.get("fee_policy_correct")) for r in rows),
             fee_policy_total=len(cases),
             explicit_fee_arithmetic_correct=sum(bool(r.get("fee_policy_correct")) for r in rows if "fee" in r.get("expected",{})),
             explicit_fee_arithmetic_total=sum("fee" in c["expected"] for c in cases),
             ambiguous_or_reference_policy_correct=sum(
                 bool(r.get("fee_policy_correct")) for r in rows if "fee" not in r.get("expected",{})),
             ambiguous_or_reference_total=sum("fee" not in c["expected"] for c in cases),
             required_guardrail_flags_total=sum(c["require_guardrail_reason"] for c in cases),
             required_guardrail_flags_correct=sum(bool(r.get("required_guardrail_met")) for r in rows
                if next(c for c in cases if c["id"]==r["id"])["require_guardrail_reason"]),
             manager_approval_retained=sum(bool(r.get("manager_approval_retained")) for r in rows))
    m["fee_policy_failures"]=[r["id"] for r in rows if not all(r.get(k) for k in ("fee_policy_correct","required_guardrail_met","manager_approval_retained"))]
    base.write_json(report,m)
    print(json.dumps({k:v for k,v in m.items() if k not in {"failures","per_tag"}},indent=2))
    print("Saved:",p,report)
    if aborted:raise SystemExit(aborted)


if __name__=="__main__":
    main()

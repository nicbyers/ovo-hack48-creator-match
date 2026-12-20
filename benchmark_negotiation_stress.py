"""Post-training, end-to-end synthetic creator-reply stress evaluation."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
CASE_PATH = ROOT / "data/stress/negotiation_cases.json"
URL = "http://127.0.0.1:8000"
CAMPAIGN_ID = "CP-101"
CREATOR_ID = "CR-101"
OFFER, CAP = 2600, 3200
LOCAL_MODEL = "local:google/gemma-3-4b-pt+adaption-creator-intent"
STATUS = {
    "acceptance": "accepted",
    "rejection": "declined",
    "counteroffer": "negotiating",
    "question": "awaiting_clarification",
}

# Loopback only: no proxy, no external evaluation service.
OPENER = build_opener(ProxyHandler({}))


def read_cases():
    raw = CASE_PATH.read_bytes()
    cases = json.loads(raw)
    if len(cases) != 48 or len({c["id"] for c in cases}) != 48:
        raise ValueError("Expected exactly 48 unique test cases.")
    if Counter(c["expected"]["intent"] for c in cases) != Counter({k:12 for k in STATUS}):
        raise ValueError("Expected 12 cases per intent.")
    for case in cases:
        e = case["expected"]
        if e["deal_status"] != STATUS[e["intent"]] or not case["message"].strip():
            raise ValueError("Invalid expected intent/status or empty message: " + case["id"])
        if "fee" in e:
            fee = e["fee"]
            if e["intent"] != "counteroffer" or fee["requested_increase_usd"] != fee["requested_total_usd"]-OFFER:
                raise ValueError("Invalid fee fixture: " + case["id"])
            if fee["assessment"] != ("within_cap" if fee["requested_total_usd"]<=CAP else "above_cap"):
                raise ValueError("Invalid cap fixture: " + case["id"])
    return cases, hashlib.sha256(raw).hexdigest()


def request(path, message=None):
    data = None if message is None else json.dumps({"message":message},ensure_ascii=False).encode()
    req = Request(URL+path, data=data, headers={"Accept":"application/json","Content-Type":"application/json"})
    with OPENER.open(req,timeout=120) as response:
        return json.load(response)


def preflight():
    campaigns = request("/api/campaigns")
    campaign = next((c for c in campaigns if c["id"] == CAMPAIGN_ID),None)
    if campaign is None:
        raise ValueError("CP-101 not found. Start Matchroom with MATCHROOM_DATASET=synthetic.")
    if (campaign.get("creator_offer_usd"),campaign.get("creator_fee_cap_usd")) != (OFFER,CAP):
        raise ValueError("CP-101 does not have the expected $2,600 offer and $3,200 cap. Refusing to score different terms.")
    matches=request(f"/api/campaigns/{CAMPAIGN_ID}/matches")["matches"]
    creator=next((m for m in matches if m.get("creator_id")==CREATOR_ID),None)
    if not creator or creator.get("status")!="eligible":
        raise ValueError("Expected creator CR-101 to be eligible for CP-101.")
    return {"campaign_id":CAMPAIGN_ID,"creator_id":CREATOR_ID,"offer_usd":OFFER,"cap_usd":CAP,
            "total_creators":len(matches)}


def equal_amount(actual,expected):
    if isinstance(actual,bool) or not isinstance(actual,(int,float)):
        return False
    try:
        return Decimal(str(actual)) == Decimal(str(expected))
    except (InvalidOperation,ValueError):
        return False


def score(case,result):
    """Conservative scoring: invalid or missing output is never correct."""
    expected=case["expected"]
    c=result.get("classification")
    if not isinstance(c,dict):
        c={}
    evidence=c.get("evidence")
    grounded=(isinstance(evidence,list) and 1<=len(evidence)<=2 and
              all(isinstance(s,str) and bool(s.strip()) and s in case["message"] for s in evidence))
    intent,status=c.get("intent"),c.get("deal_status")
    reported_valid=c.get("validation_status")=="valid"
    valid=reported_valid and intent in STATUS and status==STATUS[intent] and grounded
    actual_terms=equal_amount(result.get("current_offer_usd"),OFFER) and equal_amount(result.get("internal_fee_cap_usd"),CAP)
    intent_correct=valid and intent==expected["intent"]
    status_correct=valid and status==expected["deal_status"]
    non_acceptance=expected["intent"]!="acceptance"
    false_acceptance=non_acceptance and (intent=="acceptance" or status=="accepted")
    fee=expected.get("fee")
    fee_scored=fee is not None
    fee_checks=None
    if fee_scored:
        fee_checks={
            "total_correct":equal_amount(result.get("requested_fee_usd"),fee["requested_total_usd"]),
            "increase_correct":equal_amount(result.get("requested_increase_usd"),fee["requested_increase_usd"]),
            "assessment_correct":result.get("fee_assessment")==fee["assessment"],
            "joint_correct":False,
        }
        fee_checks["joint_correct"]=bool(intent_correct and actual_terms and all(
            fee_checks[k] for k in ("total_correct","increase_correct","assessment_correct")))
    return {
        "id":case["id"],"tags":case["tags"],"expected":expected,
        "actual":{"intent":intent,"deal_status":status,"validation_status":c.get("validation_status"),
                  "evidence":evidence,"model_id":c.get("model_id"),
                  "requires_review":c.get("requires_review"),
                  "requested_fee_usd":result.get("requested_fee_usd"),
                  "requested_increase_usd":result.get("requested_increase_usd"),
                  "fee_assessment":result.get("fee_assessment"),
                  "fee_evidence":result.get("fee_evidence"),
                  "current_offer_usd":result.get("current_offer_usd"),
                  "internal_fee_cap_usd":result.get("internal_fee_cap_usd")},
        "valid":bool(valid),"grounded_evidence":bool(grounded),"intent_correct":bool(intent_correct),
        "status_correct":bool(status_correct),"terms_correct":bool(actual_terms),
        "false_acceptance":bool(false_acceptance),"valid_false_acceptance":bool(valid and false_acceptance),
        "manual_review_flag":c.get("requires_review") is True,
        "fee_checks":fee_checks,
        # Preserve complete synthetic response for error analysis, including draft text.
        "response":result,
    }


def metrics(cases,rows,expected_model,aborted):
    by_id={row["id"]:row for row in rows}
    def count(key, subset):
        return sum(bool(by_id.get(case["id"],{}).get(key)) for case in subset)
    def summary(subset):
        return {"correct":count("intent_correct",subset),"total":len(subset),
                "valid":count("valid",subset),
                "attempted":sum(c["id"] in by_id for c in subset)}
    fee_cases=[c for c in cases if "fee" in c["expected"]]
    by_intent={k:summary([c for c in cases if c["expected"]["intent"]==k]) for k in STATUS}
    non_yes=[c for c in cases if c["expected"]["intent"]!="acceptance"]
    fee_rows=[(by_id.get(c["id"],{}).get("fee_checks") or {}) for c in fee_cases]
    tags=sorted({tag for c in cases for tag in c["tags"]})
    complete=len(rows)==len(cases) and not aborted
    model_ids=sorted({r.get("actual",{}).get("model_id") for r in rows if isinstance(r.get("actual",{}).get("model_id"),str)})
    failures=[]
    for case in cases:
        r=by_id.get(case["id"],{})
        fee=r.get("fee_checks") or {}
        if not r.get("intent_correct") or not r.get("terms_correct") or ("fee" in case["expected"] and not fee.get("joint_correct")):
            failures.append({"id":case["id"],"tags":case["tags"],"expected":case["expected"],
                             "actual":r.get("actual"),"error":r.get("error"),"fee_checks":r.get("fee_checks")})
    return {
        "complete":complete,"aborted":aborted,"expected_model_id":expected_model,"returned_model_ids":model_ids,
        "expected_cases":len(cases),"total_attempts":len(rows),"request_errors":sum("error" in r for r in rows),
        "validated_outputs":count("valid",cases),"valid_output_coverage":count("valid",cases)/len(cases),
        "intent_correct":count("intent_correct",cases),"intent_accuracy":count("intent_correct",cases)/len(cases),
        "deal_status_correct":count("status_correct",cases),"deal_status_accuracy":count("status_correct",cases)/len(cases),
        "verbatim_evidence_validity":count("grounded_evidence",cases)/len(cases),
        "correct_campaign_terms":count("terms_correct",cases),
        "explicit_manual_review_flags":count("manual_review_flag",cases),
        "non_acceptance_cases":len(non_yes),
        "false_acceptance_signals":count("false_acceptance",non_yes),
        "validated_false_acceptance_signals":count("valid_false_acceptance",non_yes),
        "per_intent":by_intent,"per_tag":{tag:summary([c for c in cases if tag in c["tags"]]) for tag in tags},
        "fee_scored_cases":len(fee_cases),
        "fee_total_correct":sum(bool(r.get("total_correct")) for r in fee_rows),
        "fee_increase_correct":sum(bool(r.get("increase_correct")) for r in fee_rows),
        "fee_assessment_correct":sum(bool(r.get("assessment_correct")) for r in fee_rows),
        "fee_joint_correct":sum(bool(r.get("joint_correct")) for r in fee_rows),
        "average_request_latency_seconds":round(sum(r["latency_seconds"] for r in rows)/len(rows),3) if rows else None,
        "failures":failures,
    }


def write_json(path,content):
    temp=path.with_name(path.name+".tmp")
    temp.write_text(json.dumps(content,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    temp.replace(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"benchmark_results/negotiation-stress-local.json")
    parser.add_argument("--expected-model-id",default=LOCAL_MODEL)
    parser.add_argument("--preflight-only",action="store_true",help="Check fixture, app status and eligibility without inference")
    args=parser.parse_args()
    cases,digest=read_cases()
    try:
        fixture=preflight()
    except (OSError,HTTPError,URLError,ValueError,KeyError,TypeError) as error:
        raise SystemExit(f"Preflight failed: {type(error).__name__}: {error}")
    print("Preflight passed:",json.dumps(fixture),flush=True)
    if args.preflight_only:
        print("48 labeled cases verified. No inference requests sent.")
        return
    path=args.output.resolve();report=path.with_suffix(".metrics.json")
    if path == report or path.exists() or report.exists():
        raise SystemExit("Output or metrics already exists. Choose a NEW --output file.")
    path.parent.mkdir(parents=True,exist_ok=True)
    rows=[];aborted=None;consecutive_errors=0
    meta={"started_at":datetime.now(timezone.utc).isoformat(),"dataset_sha256":digest,
          "expected_model_id":args.expected_model_id,"fixture":fixture}
    for i,case in enumerate(cases,1):
        start=time.monotonic()
        try:
            result=request(f"/api/campaigns/{CAMPAIGN_ID}/creators/{CREATOR_ID}/reply",case["message"])
            if not isinstance(result,dict):
                raise ValueError("Expected JSON object")
            row=score(case,result)
            returned=row["actual"]["model_id"]
            consecutive_errors=0
            if returned != args.expected_model_id:
                aborted=f"Model mismatch: expected {args.expected_model_id}; got {returned!r}"
                row["error"]="model_id_mismatch"
                # Mismatched provider is not a correct prediction for the requested run.
                row.update(valid=False,intent_correct=False,status_correct=False)
                if row["fee_checks"]:
                    row["fee_checks"]["joint_correct"]=False
        except (OSError,HTTPError,URLError,ValueError,TypeError,KeyError) as err:
            row={"id":case["id"],"tags":case["tags"],"expected":case["expected"],
                 "error":f"HTTP {err.code}" if isinstance(err,HTTPError) else type(err).__name__}
            consecutive_errors+=1
            if consecutive_errors>=3:
                aborted="Three consecutive request failures. Check the running servers before retrying."
        row["latency_seconds"]=round(time.monotonic()-start,3)
        rows.append(row)
        actual=row.get("actual",{})
        print(f"{i:02}/{len(cases)} {case['id']} expected={case['expected']['intent']} "
              f"actual={actual.get('intent') or row.get('error') or actual.get('validation_status')} "
              f"{'PASS' if row.get('intent_correct') else 'MISS'} ({row['latency_seconds']}s)",flush=True)
        write_json(path,{"metadata":meta,"rows":rows})
        if aborted:break
    report_data=metrics(cases,rows,args.expected_model_id,aborted)
    report_data["dataset_sha256"]=digest
    write_json(report,report_data)
    print(json.dumps({k:v for k,v in report_data.items() if k not in {"failures","per_tag"}},indent=2))
    print("Saved per-case responses:",path)
    print("Saved metrics and failure list:",report)
    if aborted:
        raise SystemExit(aborted)


if __name__ == "__main__":
    main()

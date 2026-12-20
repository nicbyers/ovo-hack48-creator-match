"""Evaluate Matchroom predictions without exposing expected labels to models."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote

ROOT=Path(__file__).resolve().parent
def load(name): return json.loads((ROOT/name).read_text())
def read_predictions(path): return json.loads(Path(path).read_text())
def ratio(correct,total): return round(correct/total,4) if total else None
def matching_eval(predictions):
    # Each prediction is one campaign ID and creator ID, status, and numeric score if available.
    index={}
    for p in predictions:
        key=(p["campaign_id"],p["creator_id"])
        if key in index: raise ValueError(f"Duplicate match prediction: {key}")
        index[key]=p
    results={}; stats=defaultdict(lambda:[0,0,0])
    for c in load("matching_cases.json"):
        p=index.get((c["campaign_id"],c["creator_id"]))
        status=c["expected_status"]; stats[status][1]+=1
        if p is not None:
            stats[status][2]+=1
            stats[status][0]+=p.get("status")==status
        results[c["id"]]=(c,p)
    correct=sum(v[0] for v in stats.values()); n=sum(v[1] for v in stats.values()); provided=sum(v[2] for v in stats.values())
    pairs=load("matching_pairs.json"); order_correct=order_total=order_scored=0
    for pair in pairs:
        if not pair["expect_order_if_both_eligible"]: continue
        order_total+=1
        _,a=results[pair["preferred_case_id"]]; _,b=results[pair["contrast_case_id"]]
        if a is None or b is None: continue
        sa,sb=a.get("score"),b.get("score")
        if not isinstance(sa,(int,float)) or not isinstance(sb,(int,float)): continue
        order_scored+=1
        # A pair counts as correct only if both eligible and preferred score is strictly higher.
        order_correct+=a.get("status")==b.get("status")=="eligible" and sa>sb
    return {"status_accuracy":ratio(correct,n),"coverage":ratio(provided,n),
            "per_status":{k:{"correct":v[0],"total":v[1],"provided":v[2],"recall":ratio(v[0],v[1])} for k,v in stats.items()},
            "macro_status_recall":round(sum(v[0]/v[1] for v in stats.values())/len(stats),4),
            "eligible_pairwise_order_accuracy":ratio(order_correct,order_total),"eligible_pairs_scored":order_scored,"eligible_pairs_total":order_total}
def reply_eval(predictions):
    index={}
    for p in predictions:
        if p["id"] in index: raise ValueError(f"Duplicate reply prediction: {p['id']}")
        index[p["id"]]=p
    stats=defaultdict(lambda:[0,0,0]); n=0; status_correct=evidence_valid=covered=0
    for c in load("reply_intent_cases.json"):
        e=c["expected"]; label=e["intent"]; n+=1; stats[label][1]+=1
        p=index.get(c["id"])
        if p is None: continue
        covered+=1; stats[label][2]+=1
        stats[label][0]+=p.get("intent")==label
        status_correct+=p.get("deal_status")==e["deal_status"]
        ev=p.get("evidence")
        evidence_valid+=isinstance(ev,list) and 1<=len(ev)<=2 and all(isinstance(s,str) and bool(s.strip()) and s in c["message"] for s in ev)
    # Exact excerpts being present is necessary but does not establish semantic support.
    return {"intent_accuracy":ratio(sum(v[0] for v in stats.values()),n),"coverage":ratio(covered,n),
            "deal_status_accuracy":ratio(status_correct,n),"verbatim_evidence_validity":ratio(evidence_valid,n),
            "per_intent":{k:{"correct":v[0],"total":v[1],"provided":v[2],"recall":ratio(v[0],v[1])} for k,v in stats.items()}}
def fetch(url):
    with urlopen(url,timeout=30) as r: return json.load(r)
def live_matches(base):
    data=[]
    for c in load("campaigns.json"):
        cid=c["id"]; result=fetch(base.rstrip("/")+"/api/campaigns/"+quote(cid)+"/matches")
        for m in result["matches"]:
            data.append({"campaign_id":cid,"creator_id":m["creator_id"],"status":m["status"],"score":m.get("score")})
    return data
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",help="Live Matchroom API origin, after synthetic fixtures are loaded")
    p.add_argument("--match-predictions",help="JSON array containing campaign_id, creator_id, status, score")
    p.add_argument("--reply-predictions",help="JSON array containing id, intent, deal_status, evidence")
    args=p.parse_args()
    if args.base_url and args.match_predictions: p.error("Choose either --base-url or --match-predictions")
    if not (args.base_url or args.match_predictions or args.reply_predictions): p.error("Supply at least one prediction source")
    out={}
    if args.base_url or args.match_predictions:
        out["matching"]=matching_eval(live_matches(args.base_url) if args.base_url else read_predictions(args.match_predictions))
    if args.reply_predictions: out["reply_intent"]=reply_eval(read_predictions(args.reply_predictions))
    print(json.dumps(out,indent=2))

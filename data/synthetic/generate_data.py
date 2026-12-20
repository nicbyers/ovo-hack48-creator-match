"""Generate deterministic, fictional Matchroom fixtures (Python 3.9+, standard library)."""
from pathlib import Path
from collections import Counter
import json, random, sqlite3

ROOT = Path(__file__).resolve().parent
R = random.Random(20261219)
# Intended sectors, campaign products, values, and content angle. All names are fictional.
SPECS = [
("Morrowleaf Studio","sustainable lifestyle","home organization","reusable food-storage kit","resourcefulness","low-waste meal prep"),
("Stridekind Labs","running","fitness","daily training shoes","accessibility","beginner running routines"),
("Brindle & Bloom","skincare","beauty","fragrance-free moisturizer","transparency","gentle skincare routines"),
("Northfern Supply","outdoor recreation","travel","packable rain shell","durability","weekend hiking essentials"),
("Juniper Circuit","consumer technology","productivity","portable charging hub","practicality","desk-to-travel organization"),
("Kettlequill","coffee","food","manual pour-over set","craftsmanship","home coffee techniques"),
("Puzzlebend Games","tabletop gaming","entertainment","cooperative puzzle game","inclusion","game-night tutorials"),
("Poppygrain Kitchen","home cooking","meal prep","stackable cookware set","accessibility","simple weeknight dinners"),
("Threadhaven Atelier","fashion","sustainable lifestyle","repairable everyday tote","durability","capsule wardrobe styling"),
("Pebblepath Press","books","education","guided reading journal","curiosity","reading habit tips"),
("Orbitnest Audio","music","consumer technology","compact wireless speakers","creativity","small-space listening setups"),
("Wovenhour Home","interior design","home organization","modular shelf system","functionality","renter-friendly storage"),
("Brightbough Learning","education","productivity","study planning workbook","accessibility","study routine tips"),
("Harborhush","sleep accessories","wellness","washable eye mask","comfort","evening wind-down rituals"),
("Tinkertrail Pets","pet care","home organization","enrichment puzzle toy","animal welfare","indoor enrichment ideas"),
("Fieldfare Pantry","food","home cooking","plant-based snack sampler","ingredient transparency","on-the-go snack ideas"),
("Slatefin Travel","travel","outdoor recreation","carry-on organizer set","practicality","one-bag packing"),
("Glintgrove Art","arts and crafts","education","watercolor starter kit","creativity","beginner art tutorials"),
("Cobalt & Clover","beauty","fashion","refillable lip color","inclusion","everyday makeup looks"),
("Daybridge Movement","fitness","wellness","adjustable resistance bands","accessibility","at-home movement routines"),
("Maplemesh Tech","productivity","consumer technology","reusable cable labels","functionality","workspace cable management"),
("Sparrowstamp Studio","stationery","arts and crafts","refillable planner","resourcefulness","weekly planning"),
("Cloudquartz Photo","photography","travel","compact phone tripod","creativity","mobile photo techniques"),
("Hearthcurrent","home organization","interior design","reusable drawer dividers","functionality","small-space decluttering"),
("Cedarwave Swim","swimming","fitness","training swim fins","accessibility","pool training basics"),
]
FIRST = ["Maya","Jonah","Lina","Kai","Priya","Elena","Noah","Avery","Jordan","Amara","Leo","Nia","Theo","Sofia","Micah","Tessa","Ravi","Zora","Ellis","Renee","Cleo","Mateo","Anika","Hugo","Iris"]
LAST = ["Vale","Rowan","Merritt","Hale","Ellwood","Wren","Cairn","Lark","Finch","Alder","Blythe","Sage","Hollis","Marsh","Sorrell","Kestrel","Rivers","Reed","Ashby","Linden","Quill","Brooks","Hart","Silva","Pike"]
FORMATS = {"instagram":"reel","tiktok":"video","youtube":"short"}
REGIONS = ["US","US","US","CA","UK"]
creators, brands, campaigns, cases, pairs = [], [], [], [], []
def add_case(camp, creator, status, fit, reason, field):
    cid=f"MC-{len(cases)+1:03d}"
    cases.append({"id":cid,"campaign_id":camp["id"],"creator_id":creator["id"],
        "expected_status":status,"expected_fit":fit,"rationale":reason,
        "evidence_fields":field,"split":"evaluation","label_source":"synthetic scenario design"})
    return cid

for i, (name, niche, adjacent, product, value, angle) in enumerate(SPECS):
    bid=f"BR-{101+i:03d}"
    region=REGIONS[i%len(REGIONS)]
    age=["18-24","25-34","25-44"][i%3]
    brand = {"id":bid,"name":name,"industry":niche,"description":f"A fictional {niche} company offering a {product}.",
             "brand_values":[value,"truthful product claims"],"target_region":region,
             "target_age_range":age,"product":product,"safety_requirements":["clear sponsorship disclosure","no unsupported product claims"]}
    brands.append(brand)
    pa,pb=[("instagram","tiktok"),("tiktok","youtube"),("youtube","instagram")][i%3]
    base=R.choice([900,1200,1500,1800,2200,2600,3000])
    offer_a=base+400; cap_a=base+1000
    offer_b=base+600; cap_b=base+1400
    for j,(p,offer,cap,obj,style,days) in enumerate([
        (pa,offer_a,cap_a,"awareness","educational tutorial",30),
        (pb,offer_b,cap_b,"qualified conversions","honest product demonstration",60)
    ]):
        camp={"id":f"CP-{101+i*2+j:03d}","brand_id":bid,"brand_name":name,
              "campaign_name":f"{product.title()} — {'Discovery' if j==0 else 'In Practice'}",
              "objective":obj,"brief":f"Show how a {product} fits into {angle}. Prioritize {value}; disclose sponsorship and avoid unsupported claims.",
              "target_niches":[niche,adjacent],"target_region":region,"target_age_range":age,
              "preferred_audience_region_pct":60,"preferred_content_styles":[style],
              "brand_values":[value,"truthful product claims"],"required_platforms":[p],
              "deliverables":[{"platform":p,"content_format":FORMATS[p],"quantity":1}],
              "creator_offer_usd":offer,"creator_fee_cap_usd":cap,
              "paid_usage_days_required":days,"exclusivity_days_required":30,
              "competitor_category":niche}
        campaigns.append(camp)
    a,b=campaigns[-2:]
    cohort=[]
    for j in range(4):
        p=pa if j in (0,2) else pb
        other=next(x for x in FORMATS if x!=p)
        followers=R.randint(12,92)*1000
        geo=R.randint(66,85)
        eng=round(R.uniform(2.5,6.8),1)
        price=base+R.choice([-200,0,150])
        content_style="educational tutorial" if j in (0,2) else "honest product demonstration"
        creator={"id":f"CR-{101+i*4+j:03d}",
                 "name":f"{FIRST[(i+j*7)%25]} {LAST[(i*3+j*5)%25]}",
                 "niches":[niche,adjacent],"bio":f"Creates {content_style}s about {angle}, emphasizing {value}.",
                 "platforms":[p,other],
                 "supported_formats":{p:[FORMATS[p]],other:[FORMATS[other]]},
                 "platform_metrics":{p:{"followers":followers,"engagement_rate_pct":eng},
                                     other:{"followers":followers//4,"engagement_rate_pct":round(eng*.8,1)}},
                 "follower_count":followers+followers//4,"engagement_rate_pct":eng,
                 "reliability_pct":R.randint(91,99),"content_styles":[content_style],
                 "creator_values":[value,"truthful product claims"],
                 "audience_region_pct":{region:geo,"other":100-geo},
                 "audience_age_range":age,"minimum_fee_usd":price,
                 "base_rates_usd":{p:{FORMATS[p]:price},other:{FORMATS[other]:price}},
                 "paid_usage_max_days":90,"exclusivity_max_days":60,
                 "active_exclusivity_categories":[],"sponsorship_policy":"disclosure required"}
        cohort.append(creator)
    strong_a,strong_b,blocked,contrast=cohort
    # Controlled difficult negatives retain the same niche, so niche matching alone fails.
    blocker=i%5
    if blocker==0:
        blocked["minimum_fee_usd"]=cap_a+750
        blocked["base_rates_usd"][pa][FORMATS[pa]]=cap_a+750
        br="Creator's quoted base fee exceeds the campaign's hard per-creator cap."
        fields=["creator.minimum_fee_usd","creator.base_rates_usd","campaign.creator_fee_cap_usd"]
    elif blocker==1:
        old=blocked["platforms"][1]
        blocked["platforms"]=[old]
        for field in ["supported_formats","platform_metrics","base_rates_usd"]:
            del blocked[field][pa]
        blocked["follower_count"]=blocked["platform_metrics"][old]["followers"]
        blocked["engagement_rate_pct"]=blocked["platform_metrics"][old]["engagement_rate_pct"]
        br="Creator does not publish the required campaign platform or format."
        fields=["creator.platforms","creator.supported_formats","campaign.deliverables"]
    elif blocker==2:
        blocked["paid_usage_max_days"]=7
        br="Creator permits only seven days of paid usage; campaign requires thirty."
        fields=["creator.paid_usage_max_days","campaign.paid_usage_days_required"]
    elif blocker==3:
        blocked["active_exclusivity_categories"]=[niche]
        br="Active competitor-category exclusivity conflicts with the campaign."
        fields=["creator.active_exclusivity_categories","campaign.competitor_category"]
    else:
        blocked["exclusivity_max_days"]=0
        br="Creator declines category exclusivity; campaign requires thirty days."
        fields=["creator.exclusivity_max_days","campaign.exclusivity_days_required"]
    blocked["bio"] += " Open to sponsored work subject to disclosed terms."
    if i%2==0 and i!=24: # twelve review cases
        mode=(i//2)%3
        if mode==0:
            contrast["paid_usage_max_days"]=None
            why="Paid-usage permission is unknown; manager must confirm before outreach."
            cf=["creator.paid_usage_max_days","campaign.paid_usage_days_required"]
        elif mode==1:
            contrast["active_exclusivity_categories"]=None
            why="Existing exclusivity commitments are unknown; verify conflicts before outreach."
            cf=["creator.active_exclusivity_categories","campaign.competitor_category"]
        else:
            contrast["exclusivity_max_days"]=None
            why="Creator's willingness to grant the required exclusivity is unknown."
            cf=["creator.exclusivity_max_days","campaign.exclusivity_days_required"]
        cs,fit="needs_review","unknown"
    else:
        # Hard conditions remain satisfied but audience and content preferences are weaker.
        contrast["audience_region_pct"]={region:24,"other":76}
        contrast["audience_age_range"]="45-64"
        contrast["content_styles"]=["entertainment montage"]
        contrast["bio"]=f"Produces fast entertainment montages about {angle}; will accept disclosed sponsorships."
        contrast["follower_count"]*=3
        for metrics in contrast["platform_metrics"].values(): metrics["followers"]*=3
        why="Eligible on hard terms, but audience location, age and content style poorly fit the brief despite a larger following."
        cf=["creator.audience_region_pct","creator.audience_age_range","creator.content_styles","campaign.preferred_audience_region_pct","campaign.target_age_range","campaign.preferred_content_styles"]
        cs,fit="eligible","low"
    creators.extend(cohort)
    for camp,pos,neg,ns,nf,nr,nfields in [(a,strong_a,blocked,"ineligible","blocked",br,fields),(b,strong_b,contrast,cs,fit,why,cf)]:
        pid=add_case(camp,pos,"eligible","high","Required terms are satisfied; niche, target audience, values and preferred style match the brief.",
            ["creator.niches","creator.supported_formats","creator.base_rates_usd","creator.paid_usage_max_days","creator.exclusivity_max_days","creator.active_exclusivity_categories","creator.audience_region_pct","creator.audience_age_range","creator.content_styles","creator.creator_values"])
        nid=add_case(camp,neg,ns,nf,nr,nfields)
        pairs.append({"campaign_id":camp["id"],"preferred_case_id":pid,"contrast_case_id":nid,
                      "expect_order_if_both_eligible":ns=="eligible"})

# Independent hand-authored messages: not sampled or paraphrased from the prior training files.
# Fields intentionally mirror the existing intent classifier contract.
REPLIES={
"acceptance":[
("Count me in at the quoted fee and term length. Where should I send my signed agreement?","Count me in at the quoted fee and term length."),
("Yes to the full package as written; I'll reserve the production day.","Yes to the full package as written"),
("I accept the proposed $1,800 fee and both deliverables.","I accept the proposed $1,800 fee and both deliverables."),
("All terms look good to me. I agree to proceed.","I agree to proceed."),
("You have my approval on the existing agreement. Can you confirm the upload portal?","You have my approval on the existing agreement."),
("The offer works exactly as outlined; please send the paperwork.","The offer works exactly as outlined"),
("I'm happy to commit to the current compensation and usage rights.","I'm happy to commit to the current compensation and usage rights."),
("Confirmed: I'll deliver everything on the dates and terms in your offer.","Confirmed: I'll deliver everything on the dates and terms in your offer."),
("No revisions needed. I accept this partnership.","I accept this partnership."),
("I'll take the deal as proposed, including exclusivity. Thank you!","I'll take the deal as proposed, including exclusivity.")
],
"rejection":[
("I appreciate the invitation, but this product isn't right for my channel, so I'll pass.","I'll pass."),
("I won't be able to participate this season.","I won't be able to participate"),
("Thanks for thinking of me. I'm declining the proposed collaboration.","I'm declining the proposed collaboration."),
("My schedule is full and I need to turn this down.","I need to turn this down."),
("The category isn't one I cover anymore, so please remove me from consideration.","please remove me from consideration."),
("I can't agree to those terms and I'm going to sit this one out.","I'm going to sit this one out."),
("I like the creative concept, but I'm not accepting this offer.","I'm not accepting this offer."),
("This isn't consistent with the direction of my channel. No thank you.","No thank you."),
("I'm going to decline for now. Wishing your launch well.","I'm going to decline for now."),
("Unfortunately I have to say no to this partnership.","I have to say no to this partnership.")
],
"counteroffer":[
("I can commit if the total fee is $2,700 rather than the proposed amount.","if the total fee is $2,700 rather than the proposed amount."),
("Could we change the package to one video instead of two? I can do that scope.","Could we change the package to one video instead of two?"),
("Love the idea; I would need paid usage limited to 14 days.","I would need paid usage limited to 14 days."),
("I can make the deadline if you move it to May 11.","if you move it to May 11."),
("I'd accept a total of $3,400 with the current deliverables.","I'd accept a total of $3,400"),
("I can't do thirty days of exclusivity, but seven days works for me.","seven days works for me."),
("Could you raise the total fee to $2,200? That would make this workable.","Could you raise the total fee to $2,200?"),
("I can participate provided the brand removes paid whitelisting.","provided the brand removes paid whitelisting."),
("I'd need an additional $500 for the requested usage rights.","I'd need an additional $500"),
("I'd be on board if you cover the travel costs separately.","if you cover the travel costs separately.")
],
"question":[
("Love the concept! Does the fee cover editing revisions, or are those separate?","Does the fee cover editing revisions, or are those separate?"),
("Before I decide, where will the finished video be distributed?","where will the finished video be distributed?"),
("Could you clarify whether the exclusivity covers the entire category?","Could you clarify whether the exclusivity covers the entire category?"),
("What is the planned approval window for the video?","What is the planned approval window for the video?"),
("I'm interested. Is the listed fee the total or per deliverable?","Is the listed fee the total or per deliverable?"),
("Does the thirty-day usage term begin at delivery or publication?","Does the thirty-day usage term begin at delivery or publication?"),
("Is posting to my own account required, or is this brand-only content?","Is posting to my own account required, or is this brand-only content?"),
("Before signing, could you explain how many rounds of feedback are included?","could you explain how many rounds of feedback are included?"),
("Can you tell me which product variant is being sent? I haven't decided yet.","Can you tell me which product variant is being sent?"),
("Are the campaign dates fixed? I need to understand the schedule before deciding.","Are the campaign dates fixed?")
]}
status_map={"acceptance":"accepted","rejection":"declined","counteroffer":"negotiating","question":"awaiting_clarification"}
reply_cases=[]
for intent,rows in REPLIES.items():
    for message,evidence in rows:
        reply_cases.append({"id":f"RI-{len(reply_cases)+1:03d}","message":message,"expected":{"intent":intent,
            "deal_status":status_map[intent],"evidence":[evidence]},"split":"evaluation"})
R.shuffle(reply_cases)

def dump(name,obj):
    (ROOT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
def unique(rows): return len({row["id"] for row in rows})==len(rows)
def validate():
    assert (len(creators),len(brands),len(campaigns),len(cases),len(reply_cases))==(100,25,50,100,40)
    for rows in [creators,brands,campaigns,cases,reply_cases]: assert unique(rows)
    assert len({c["name"] for c in creators})==100
    brand_ids={x["id"] for x in brands}; camp_map={x["id"]:x for x in campaigns}; creator_map={x["id"]:x for x in creators}
    for camp in campaigns:
        assert camp["brand_id"] in brand_ids and 0<camp["creator_offer_usd"]<=camp["creator_fee_cap_usd"]
    for c in creators:
        assert sum(c["audience_region_pct"].values())==100
        assert sum(x["followers"] for x in c["platform_metrics"].values())==c["follower_count"]
        assert set(c["platforms"])==set(c["supported_formats"])==set(c["platform_metrics"])==set(c["base_rates_usd"])
    # Validate scenario labels against declared hard requirements, not a production ranking score.
    for row in cases:
        c=creator_map[row["creator_id"]]; m=camp_map[row["campaign_id"]]
        d=m["deliverables"][0]; p,f=d["platform"],d["content_format"]
        absent=p not in c["platforms"] or f not in c["supported_formats"].get(p,[])
        over=c["minimum_fee_usd"]>m["creator_fee_cap_usd"]
        insufficient=(c["paid_usage_max_days"] is not None and c["paid_usage_max_days"]<m["paid_usage_days_required"]) or (c["exclusivity_max_days"] is not None and c["exclusivity_max_days"]<m["exclusivity_days_required"])
        conflict=c["active_exclusivity_categories"] is not None and m["competitor_category"] in c["active_exclusivity_categories"]
        unknown=any(c[x] is None for x in ["paid_usage_max_days","exclusivity_max_days","active_exclusivity_categories"])
        status="ineligible" if absent or over or insufficient or conflict else "needs_review" if unknown else "eligible"
        assert row["expected_status"]==status,row
        if row["expected_fit"]=="high":
            assert c["audience_region_pct"][m["target_region"]]>=m["preferred_audience_region_pct"] and c["audience_age_range"]==m["target_age_range"]
            assert set(c["content_styles"]) & set(m["preferred_content_styles"])
        if row["expected_fit"]=="low":
            assert c["audience_region_pct"][m["target_region"]]<m["preferred_audience_region_pct"] and not set(c["content_styles"]) & set(m["preferred_content_styles"])
    for case in reply_cases:
        assert all(e in case["message"] for e in case["expected"]["evidence"])
    assert Counter(x["expected"]["intent"] for x in reply_cases)==dict.fromkeys(REPLIES,10)
    assert len({x["message"] for x in reply_cases})==40

def save_sqlite():
    dest=ROOT/"matchroom_synthetic.sqlite"
    if dest.exists(): dest.unlink()
    with sqlite3.connect(dest) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
        CREATE TABLE brands(id TEXT PRIMARY KEY, name TEXT NOT NULL, industry TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE creators(id TEXT PRIMARY KEY, name TEXT NOT NULL, follower_count INTEGER NOT NULL, engagement_rate_pct REAL NOT NULL, minimum_fee_usd INTEGER NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE campaigns(id TEXT PRIMARY KEY, brand_id TEXT NOT NULL REFERENCES brands(id), campaign_name TEXT NOT NULL, creator_offer_usd INTEGER NOT NULL, creator_fee_cap_usd INTEGER NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE matching_cases(id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL REFERENCES campaigns(id), creator_id TEXT NOT NULL REFERENCES creators(id), expected_status TEXT NOT NULL, expected_fit TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE reply_cases(id TEXT PRIMARY KEY, message TEXT NOT NULL, expected_intent TEXT NOT NULL, expected_deal_status TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE matching_pairs(campaign_id TEXT PRIMARY KEY REFERENCES campaigns(id), preferred_case_id TEXT NOT NULL REFERENCES matching_cases(id), contrast_case_id TEXT NOT NULL REFERENCES matching_cases(id), expect_order_if_both_eligible INTEGER NOT NULL);
        """)
        tables=[("brands",brands,["id","name","industry"]),("creators",creators,["id","name","follower_count","engagement_rate_pct","minimum_fee_usd"]),
                ("campaigns",campaigns,["id","brand_id","campaign_name","creator_offer_usd","creator_fee_cap_usd"]),
                ("matching_cases",cases,["id","campaign_id","creator_id","expected_status","expected_fit"])]
        for table,rows,fields in tables:
            db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in range(len(fields)+1))})",
                [tuple(row[f] for f in fields)+(json.dumps(row,ensure_ascii=False),) for row in rows])
        db.executemany("INSERT INTO reply_cases VALUES (?,?,?,?,?)",[(x["id"],x["message"],x["expected"]["intent"],x["expected"]["deal_status"],json.dumps(x)) for x in reply_cases])
        db.executemany("INSERT INTO matching_pairs VALUES (?,?,?,?)",[(x["campaign_id"],x["preferred_case_id"],x["contrast_case_id"],x["expect_order_if_both_eligible"]) for x in pairs])
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)

def main():
    validate()
    for name,obj in [("creators.json",creators),("brands.json",brands),("campaigns.json",campaigns),("matching_cases.json",cases),("matching_pairs.json",pairs),("reply_intent_cases.json",reply_cases)]: dump(name,obj)
    save_sqlite()
    manifest={"synthetic":True,"seed":20261219,"counts":{"creators":len(creators),"brands":len(brands),"campaigns":len(campaigns),"matching_cases":len(cases),"matching_pairs":len(pairs),"reply_intent_cases":len(reply_cases)},
        "match_status_counts":dict(Counter(x["expected_status"] for x in cases)),"match_fit_counts":dict(Counter(x["expected_fit"] for x in cases)),
        "reply_intent_counts":dict(Counter(x["expected"]["intent"] for x in reply_cases)),"validation":"passed"}
    dump("manifest.json",manifest)
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()

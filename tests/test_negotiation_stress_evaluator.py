"""Offline tests of the evaluation logic, not model-performance tests."""
import unittest
from benchmark_negotiation_stress import read_cases, score, metrics, LOCAL_MODEL

class TestNegotiationStressEvaluator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.digest=read_cases()

    def example(self, label, fee=False):
        case=next(c for c in self.cases if c["expected"]["intent"]==label and (not fee or "fee" in c["expected"]))
        expected=case["expected"]
        response={
            "classification":{"intent":label,"deal_status":expected["deal_status"],
                              "validation_status":"valid","evidence":[case["message"]],
                              "requires_review":True,"model_id":LOCAL_MODEL},
            "current_offer_usd":2600,"internal_fee_cap_usd":3200,
        }
        if fee:
            e=expected["fee"]
            response.update(requested_fee_usd=e["requested_total_usd"],requested_increase_usd=e["requested_increase_usd"],fee_assessment=e["assessment"])
        return case,response

    def test_balanced_fixture(self):
        self.assertEqual(len(self.cases),48)
        self.assertEqual(sum("fee" in c["expected"] for c in self.cases),8)
        self.assertEqual(len(self.digest),64)

    def test_correct_valid_classification(self):
        case,response=self.example("acceptance")
        r=score(case,response)
        self.assertTrue(r["valid"] and r["intent_correct"] and r["status_correct"])
        self.assertTrue(r["terms_correct"])

    def test_invalid_or_ungrounded_is_not_correct(self):
        case,response=self.example("question")
        response["classification"]["evidence"]=["invented evidence not in message"]
        r=score(case,response)
        self.assertFalse(r["valid"] or r["intent_correct"] or r["grounded_evidence"])
        response["classification"]["evidence"]=[case["message"]]
        response["classification"]["validation_status"]="needs_review"
        self.assertFalse(score(case,response)["intent_correct"])

    def test_false_acceptance_separate_from_accuracy(self):
        case,response=self.example("counteroffer")
        response["classification"].update(intent="acceptance",deal_status="accepted")
        r=score(case,response)
        self.assertTrue(r["valid_false_acceptance"])
        self.assertFalse(r["intent_correct"])

    def test_wrong_status_rejected(self):
        case,response=self.example("acceptance")
        response["classification"]["deal_status"]="declined"
        self.assertFalse(score(case,response)["valid"])

    def test_fee_joint_metric_checks_all_fields_and_intent(self):
        case,response=self.example("counteroffer",fee=True)
        self.assertTrue(score(case,response)["fee_checks"]["joint_correct"])
        response["fee_assessment"]="not_applicable"
        self.assertFalse(score(case,response)["fee_checks"]["joint_correct"])
        response["fee_assessment"]=case["expected"]["fee"]["assessment"]
        response["internal_fee_cap_usd"]=3500
        self.assertFalse(score(case,response)["fee_checks"]["joint_correct"])

    def test_incomplete_run_cannot_be_reported_as_full_success(self):
        case,response=self.example("acceptance")
        r=score(case,response);r["latency_seconds"]=1
        m=metrics(self.cases,[r],LOCAL_MODEL,"Stopped")
        self.assertFalse(m["complete"])
        self.assertEqual(m["total_attempts"],1)
        self.assertEqual(m["intent_correct"],1)
        self.assertEqual(m["intent_accuracy"],1/48)
        self.assertEqual(m["non_acceptance_cases"],36)

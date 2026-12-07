import sys,unittest,itertools,copy
from pathlib import Path
from fractions import Fraction
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'upstream/astra'))
from partial_candidate import solve,repayment_compatible_unit
from bridge_semantics import ContractError
from reference_engine import evaluate

def req(k,d,y=0,m=0,order=1):return {'requestId':k,'receivedOrder':order,'originalDemandGrams':d,'alreadyIssuedGrams':y,'approvedCumulativeMinGrams':m}
def lot(g,k='l',expiry=None):return {'lotId':k,'eligibleUnreservedGrams':g,'expiryDateLocal':expiry}
def oracle(rows,lots,reserve,u):
    # Exhaust every feasible vector; objective computed without candidate bisection.
    rows=sorted(rows,key=lambda r:(r['receivedOrder'],r['requestId']))
    avail=[l['eligibleUnreservedGrams'] for l in lots];cap=min(max(0,sum(avail)-reserve)//u,sum(g//u for g in avail));opts=[]
    for r in rows:
        opts.append(range((r['originalDemandGrams']-r['alreadyIssuedGrams'])//u+1))
    best=None;vbest=None
    for v in itertools.product(*opts):
        if sum(v)>cap or any(r['alreadyIssuedGrams']+x*u<r['approvedCumulativeMinGrams'] for r,x in zip(rows,v)):continue
        z=min((Fraction(r['alreadyIssuedGrams']+x*u,r['originalDemandGrams']) for r,x in zip(rows,v)),default=Fraction(1))
        objective=(z,sum(v),v)
        if best is None or objective>best:best=objective;vbest=v
    return vbest
class PartialCandidateTests(unittest.TestCase):
    def test_cumulative_not_reset_fairness(self):
        rows=[req('a',6,3,order=1),req('b',3,0,order=2)];r=solve(rows,[lot(2)],0)
        self.assertEqual([x['additionalGrams'] for x in r['lines']],[0,2]);self.assertEqual(r['minimumCumulativeRatio'],'1/2')
    def test_cumulative_minima(self):
        r=solve([req('a',10,4,6),req('b',10,0,3,2)],[lot(5)],0)
        self.assertEqual([x['additionalGrams'] for x in r['lines']],[2,3]);self.assertEqual(r['status'],'OPTIMAL')
        self.assertEqual(solve([req('a',10,4,6),req('b',10,0,3,2)],[lot(4)],0)['status'],'INFEASIBLE')
    def test_fragmentation_and_fefo(self):
        r=solve([req('a',8,2)],[lot(3,'x','2027-01-01'),lot(3,'y','2027-02-01')],0,2)
        self.assertEqual(r['newIssueGrams'],4);self.assertEqual([x['assignedGrams'] for x in r['assignments']],[2,2]);self.assertEqual([x['lotId'] for x in r['assignments']],['x','y'])
    def test_empty_and_full_requests(self):
        self.assertIsNone(solve([],[],0)['minimumCumulativeRatio']);r=solve([req('a',6,6)],[lot(10)],0);self.assertEqual(r['newIssueGrams'],0);self.assertEqual(r['minimumCumulativeRatio'],'1')
    def test_prior_issue_above_demand_rejected(self):
        with self.assertRaises(ContractError):solve([req('a',3,4)],[lot(1)],0)
    def test_exact_repayment_quantum(self):
        self.assertEqual(repayment_compatible_unit(3,3,2),6)
        self.assertEqual(repayment_compatible_unit(1000,3,2),1000)
        self.assertEqual(repayment_compatible_unit(1,5,3),3)
        self.assertEqual(repayment_compatible_unit(2,6,4),2)
        with self.assertRaises(ContractError):repayment_compatible_unit(1,1,2)
    def test_grid_against_exhaustive_reference(self):
        cases=0;infeasible=0
        for da,db in itertools.product(range(1,5),repeat=2):
            for ya,yb in itertools.product(range(da+1),range(db+1)):
                for u in (1,2):
                    for cap in range(0,da+db+1):
                        rows=[req('a',da,ya,min(da,ya+1),1),req('b',db,yb,min(db,yb+1),2)];lots=[lot(cap)];expected=oracle(rows,lots,0,u);r=solve(rows,lots,0,u);cases+=1
                        if expected is None:self.assertEqual(r['status'],'INFEASIBLE');infeasible+=1
                        else:self.assertEqual(tuple(x['additionalGrams']//u for x in r['lines']),expected)
        # Counts independently derived from loop dimensions; printed in separate evidence script.
        self.assertGreater(cases,1000);self.assertGreater(infeasible,0)
    def test_fresh_scope_matches_astra_m2(self):
        cases=0
        for da,db,cap in itertools.product(range(1,5),range(1,5),range(0,9)):
            rows=[req('a',da,order=1),req('b',db,order=2)];r=solve(rows,[lot(cap)],0)
            d={'contractVersion':'1.0.0-review','seedBankId':'b','seasonId':'s','snapshotRevision':0,'asOfDate':'2026-12-03','allocationObjective':'MAX_MIN','variety':{'varietyId':'v','enforceWholePackets':False},'eligibleLots':[{'lotId':'l','eligibleUnreservedGrams':cap,'expiryDateLocal':None,'qualityCurrentPassed':True}],'reservePolicy':{'policyVersion':1,'policyMode':'FIXED_GRAMS','reserveGrams':0},'tieBreakRule':'RECEIVED_ORDER','requests':[{'requestId':x['requestId'],'anonymousGroupCode':x['requestId'],'receivedOrder':x['receivedOrder'],'requestedGrams':x['originalDemandGrams'],'approvedMinGrams':0} for x in rows]}
            a=evaluate('allocation',d);self.assertEqual([x['additionalGrams'] for x in r['lines']],[x['recommendedGrams'] for x in a['lines']]);cases+=1
        self.assertEqual(cases,144)
if __name__=='__main__':unittest.main(verbosity=2)

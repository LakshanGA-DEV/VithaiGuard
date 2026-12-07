"""Unapproved candidate for multi-round cumulative fairness (synthetic research only).
Not a replacement for Astra M2. No direct ledger writes.
"""
from fractions import Fraction
from math import gcd,lcm
from bridge_semantics import require,exact_int

def repayment_compatible_unit(packet_grams,multiplier_num,multiplier_den):
    """Candidate issue quantum if each per-lot loan must have exact due grams.
    This is not a policy decision; using it can leave additional seed unused.
    """
    u=exact_int(packet_grams,'packet grams',1);n=exact_int(multiplier_num,'repayment numerator',1);d=exact_int(multiplier_den,'repayment denominator',1)
    require(n>=d,'repayment below principal is outside current ledger')
    return lcm(u,d//gcd(n,d))

def solve(requests,lots,reserve_grams,unit=1):
    """Lexicographic: max minimum cumulative service, max additional grams,
    then max additional issue in received order / stable ID. Fresh zero-issued
    requests are a special case. Every new lot assignment is a multiple of unit.
    All quantities are exact grams; input order does not break ties.
    """
    require(len(requests)<=1000 and len(lots)<=1000,'candidate count bounds')
    unit=exact_int(unit,'unit',1);floor=exact_int(reserve_grams,'reserve')
    rows=sorted(requests,key=lambda r:(r['receivedOrder'],r['requestId']))
    ids=[r['requestId'] for r in rows];require(len(ids)==len(set(ids)) and all(ids),'duplicate or empty request identity')
    ls=sorted(lots,key=lambda l:(l['expiryDateLocal'] or '9999-12-31',l['lotId']))
    lotids=[l['lotId'] for l in ls];require(len(lotids)==len(set(lotids)) and all(lotids),'duplicate or empty lot identity')
    available=[exact_int(l['eligibleUnreservedGrams']) for l in ls]
    total=sum(available);cap=min(max(0,total-floor)//unit,sum(g//unit for g in available))
    ds=[];ys=[];low=[];up=[]
    for r in rows:
        exact_int(r['receivedOrder'],'received order',1)
        d=exact_int(r['originalDemandGrams'],'original demand',1);y=exact_int(r['alreadyIssuedGrams'],'previous issues');m=exact_int(r['approvedCumulativeMinGrams'],'cumulative minimum')
        require(y<=d and m<=d,'prior issue or minimum above original demand')
        ds.append(d);ys.append(y);low.append((max(0,m-y)+unit-1)//unit);up.append((d-y)//unit)
    n=min(cap,sum(up))
    if sum(low)>n or any(a>b for a,b in zip(low,up)):
        return {'status':'INFEASIBLE','unitGrams':unit,'newIssueGrams':0,'minimumCumulativeRatio':None,'lines':[],'assignments':[]}
    def needs(z):return [max(l,0,-(-(z*d-y)//unit)) for d,y,l in zip(ds,ys,low)]
    # Each attainable ratio is a rational with denominator at most max(originalDemand).
    # Exact bisection below the minimum gap, then lexicographic residual completion.
    lo=Fraction(0);hi=Fraction(1)
    for _ in range(2*max(ds,default=1).bit_length()+4):
        mid=(lo+hi)/2;x=needs(mid)
        if sum(x)<=n and all(a<=b for a,b in zip(x,up)):lo=mid
        else:hi=mid
    x=needs(lo);left=n-sum(x)
    for i,u in enumerate(up):
        take=min(left,u-x[i]);x[i]+=take;left-=take
    require(left==0,'unexpected residual capacity')
    ratios=[Fraction(y+a*unit,d) for y,a,d in zip(ys,x,ds)]
    minimum=min(ratios,default=None)
    lines=[{'requestId':k,'originalDemandGrams':d,'alreadyIssuedGrams':y,'additionalGrams':a*unit,'cumulativeIssuedGrams':y+a*unit,'remainingGrams':d-y-a*unit,'cumulativeRatio':str(q)} for k,d,y,a,q in zip(ids,ds,ys,x,ratios)]
    rest=[g//unit for g in available];assign=[]
    for k,a in zip(ids,x):
        for i,lid in enumerate(lotids):
            v=min(a,rest[i])
            if v:assign.append({'requestId':k,'lotId':lid,'assignedGrams':v*unit});rest[i]-=v;a-=v
            if not a:break
        require(a==0,'unexpected unassigned units')
    return {'status':'OPTIMAL','unitGrams':unit,'newIssueGrams':sum(x)*unit,'minimumCumulativeRatio':str(minimum) if minimum is not None else None,'lines':lines,'assignments':assign}

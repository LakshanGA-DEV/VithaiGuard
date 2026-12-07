"""Pure mathematical DTO entry points; no state-changing IO."""
import hashlib
import json
import math
import random
import time
from datetime import date
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.validators import extend

WireValidator=extend(Draft202012Validator,type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer",lambda checker,value:type(value) is int))

VERSION='1.0.0-review'
ROOT=Path(__file__).resolve().parents[1]
@lru_cache(None)
def validator(name):
    schema=json.loads((ROOT/'COMPUTATIONAL_SCHEMAS'/(name+'.schema.json')).read_text())
    return WireValidator(schema,format_checker=FormatChecker())

def unique(rows,key):
    if len({r[key] for r in rows})!=len(rows):
        raise ValueError('duplicate '+key)

def base(d):
    payload=json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    return dict(contractVersion=VERSION,methodVersion='ref-1',snapshotRevision=d['snapshotRevision'],
                inputDigestSha256=hashlib.sha256(payload.encode()).hexdigest(),reasonCodes=[],warningCodes=[],explanationFactors=[])

def explain(out,code,warning=False,**params):
    keys=out['warningCodes' if warning else 'reasonCodes']
    if code not in keys:keys.append(code)
    out['explanationFactors'].append(dict(code=code,params=params))

def reserve(d):
    e,c,r=(d[k] for k in ('eligibleMassGrams','committedGrams','reserveGrams'))
    free=max(0,e-c)
    deficit=max(0,r-free)
    out=dict(contractVersion=VERSION,policyVersion=d['policyVersion'],allocatableSurplusGrams=max(0,free-r),
             protectedGrams=min(free,r),preExistingReserveDeficitGrams=deficit,commitmentDeficitGrams=max(0,c-e),warningCodes=[],explanationFactors=[])
    if deficit:explain(out,'RESERVE_DEFICIT',True,deficitGrams=deficit)
    return out

def maxmin(demand,lower,upper,total,unit):
    # Distinct ratios have denominators <= max demand; distance >= 1/D².
    lo,hi=Fraction(0),Fraction(1)
    def needs(z):return [max(m,math.ceil(z*d/unit)) for m,d in zip(lower,demand)]
    for _ in range(2*max(demand,default=0).bit_length()+3):
        mid=(lo+hi)/2
        x=needs(mid)
        if sum(x)<=total and all(a<=b for a,b in zip(x,upper)):lo=mid
        else:hi=mid
    x=needs(lo)
    left=total-sum(x)
    for i,u in enumerate(upper):
        n=min(left,u-x[i]);x[i]+=n;left-=n
    return x

def allocation(d):
    start=time.monotonic_ns()
    out=base(d);v=d['variety'];unit=1
    num,den=v.get('packetGramsNum'),v.get('packetGramsDen')
    if (num is None)!=(den is None):raise ValueError('incomplete packet ratio')
    if v['enforceWholePackets']:
        unit,rem=divmod(num,den)
        if rem:raise ValueError('fractional gram packet')
    rows=sorted(d['requests'],key=lambda r:(r['receivedOrder'] if d['tieBreakRule']=='RECEIVED_ORDER' else r['anonymousGroupCode'],r['requestId']))
    unique(rows,'requestId');unique(d['eligibleLots'],'lotId')
    lots=[]
    for lot in d['eligibleLots']:
        expiry=lot['expiryDateLocal']
        if expiry is not None and date.fromisoformat(expiry).isoformat()!=expiry:raise ValueError('noncanonical date')
        if expiry:date.fromisoformat(expiry)
        if lot['qualityCurrentPassed'] and (expiry is None or expiry>d['asOfDate']):lots.append(lot)
        else:explain(out,'LOT_EXCLUDED',True,lotId=lot['lotId'])
    lots.sort(key=lambda l:(l['expiryDateLocal'] or '9999-12-31',l['lotId']))
    stock=sum(l['eligibleUnreservedGrams'] for l in lots);r=d['reservePolicy']['reserveGrams']
    cap=min(max(0,stock-r)//unit,sum(l['eligibleUnreservedGrams']//unit for l in lots))
    demand=[x['requestedGrams'] for x in rows]
    upper=[x//unit for x in demand];lower=[(x['approvedMinGrams']+unit-1)//unit for x in rows]
    n=min(cap,sum(upper));x=[0]*len(rows);method='SHORT_CIRCUIT_ZERO_OR_DEFICIT';status='FEASIBLE'
    if stock<r:explain(out,'RESERVE_DEFICIT',True,deficitGrams=r-stock)
    if sum(lower)>n or any(a>b for a,b in zip(lower,upper)):
        status='INFEASIBLE';explain(out,'INSUFFICIENT_CAPACITY',capacityUnits=cap)
    elif n:
        if d['allocationObjective']=='MAX_MIN' or any(lower) or unit!=1:
            x=maxmin(demand,lower,upper,n,unit);method='EXACT_MAX_MIN';status='OPTIMAL'
        else:
            total=sum(demand);x=[n*q//total for q in demand]
            order=sorted(range(len(x)),key=lambda i:-(n*demand[i]%total))
            for i in order[:n-sum(x)]:x[i]+=1
            method='PROPORTIONAL_REMAINDERS'
    lines=[];assign=[];ratios=[]
    remaining=[l['eligibleUnreservedGrams']//unit for l in lots]
    for row,count in zip(rows,x):
        g=count*unit;need=row['requestedGrams'];ratio=g/need if need else None
        if ratio is not None:ratios.append(ratio)
        lines.append(dict(requestId=row['requestId'],recommendedGrams=g,recommendedPackets=count if v['enforceWholePackets'] else None,fulfillmentRatio=ratio))
        for j,l in enumerate(lots):
            q=min(remaining[j],count)
            if q:assign.append(dict(requestId=row['requestId'],lotId=l['lotId'],assignedGrams=q*unit));remaining[j]-=q;count-=q
            if not count:break
    elapsed=(time.monotonic_ns()-start)/1e6
    if elapsed>d.get('solverTimeLimitMs',60000) and status!='INFEASIBLE':
        status='NONOPTIMAL_TIMEOUT'
        assign=[];lines=[];ratios=[];x=[]
        explain(out,'TIME_LIMIT',True,limitMs=d.get('solverTimeLimitMs',60000))
    issued=sum(x)*unit;unmet=sum(demand)-issued
    floor_binds=(status in ('FEASIBLE','OPTIMAL') and r>0 and
                 min(sum(upper),sum(l['eligibleUnreservedGrams']//unit for l in lots))>cap)
    if floor_binds:explain(out,'RESERVE_BINDING',reserveGrams=r)
    if unmet and status in ('FEASIBLE','OPTIMAL'):explain(out,'RATIONED',unmetGrams=unmet)
    return out|dict(status=status,solverPath=method,eligibleMassGrams=stock,reserveGrams=r,preExistingReserveDeficitGrams=max(0,r-stock),lines=lines,
                    lotAssignments=assign,bindingConstraints=['FIXED_RESERVE'] if floor_binds else [],
                    metrics=dict(totalRequestedGrams=sum(demand),totalRecommendedGrams=issued,unmetGrams=unmet,minFulfillmentRatio=min(ratios,default=None),executionMs=elapsed))

def conservation(d):
    out=base(d);unique(d['candidates'],'varietyId');unique(d['candidates'],'sourceLotId');slots=d['availablePlotSlots']
    admitted=[];exceptions=[];skipped=[]
    rarity=['CRITICALLY_RARE','RARE','MODERATE','COMMON','UNCLASSIFIED']
    for c in sorted(d['candidates'],key=lambda x:(x['windowDaysRemaining'],x['hasVerifiedBackup'],rarity.index(x['localRarityClass']),x['eligibleUnreservedGrams'],x['varietyId'])):
        low=c['eligibleUnreservedGrams']<=c['lowStockCutoffGrams']
        q=c['latestGerminationRatio'];reason=None
        item=dict(varietyId=c['varietyId'],sourceLotId=c['sourceLotId'],tier='URGENT' if low else 'ROUTINE',reservedGrams=0,plots=0)
        if c['sourceEligibleUnreservedGrams']>c['eligibleUnreservedGrams']:raise ValueError('inconsistent source balance')
        if c['qualityTestStatus']!='PASSED' or q is None or q<c['minGerminationRatio']:
            item['tier']='REVIEW';reason='QUALITY_REVIEW';exceptions.append(item)
        elif not low:reason='NO_TRIGGER';skipped.append(item)
        elif d['targetSeasonType'] not in c['allowedSeasonTypes']:reason='WINDOW_CLOSED';exceptions.append(item)
        elif min(c['sourceEligibleUnreservedGrams'],c['eligibleUnreservedGrams']-c['reserveGrams'])<c['minRepresentativeSampleGrams']:reason='SEED_LIMIT';exceptions.append(item)
        elif slots<c['plotCostUnits']:reason='PLOT_LIMIT';exceptions.append(item)
        else:
            reason='STOCK_URGENT';item.update(reservedGrams=c['minRepresentativeSampleGrams'],plots=c['plotCostUnits']);slots-=item['plots'];admitted.append(item)
        explain(out,reason,varietyId=c['varietyId'])
    return out|dict(status=('PARTIAL' if admitted else 'INFEASIBLE') if exceptions else 'FEASIBLE',admittedShortlist=admitted,exceptionList=exceptions,skippedCandidates=skipped)

def simulation(d):
    out=base(d);states=d['exogenousShockSpec']['states'];unique(states,'stateId');unique(d['openLoanCohorts'],'loanId')
    weights=[Fraction(str(s['probability'])) for s in states]
    if sum(weights)!=1:raise ValueError('probability sum')
    if any(c['varietyId']!=d['varietyId'] for c in d['openLoanCohorts']):raise ValueError('cohort variety mismatch')
    horizon=d['horizonSeasons'];plan=d['regenWithdrawalSchedule']
    if len(plan)!=horizon or sum(plan)>d['openingCommittedGrams']:raise ValueError('withdrawal schedule exceeds commitment')
    out.update(randomSeed=d['randomSeed'],status='COMPLETED',numPathsCompleted=0,numPathsFailed=0,horizonAnyShortageProb=None,horizonWilsonCi95=None,perSeasonStats=[],assumptions={'modelVersion':'IID_SHARED_STATE_V1','scenarioVersion':d['scenarioVersion']})
    if d['openingEligibleMassGrams'] is None:
        explain(out,'MISSING_OPENING',True);out['status']='SUPPRESSED_MISSING_DATA';return out
    scale=math.lcm(*(w.denominator for w in weights));bounds=[];acc=0
    for w in weights:acc+=int(w*scale);bounds.append(acc)
    from bisect import bisect_right
    rng=random.Random(d['randomSeed']);stats=[[0]*4 for _ in plan];hits=0
    for _ in range(d['numPaths']):
        eligible=d['openingEligibleMassGrams'];held=d['openingHeldGrams'];committed=d['openingCommittedGrams']
        due={};arrivals={};harvest=0;trace=[]
        for c in d['openLoanCohorts']:
            t=max(0,c['dueSeasonOffset']);due.setdefault(t,[]).append(c['outstandingGrams'])
        for t,withdraw in enumerate(plan):
            s=states[bisect_right(bounds,rng.randrange(scale))]
            # One realization per cohort; delayed receipts are never resampled.
            destination=t+s['delaySeasons']
            for debt in due.pop(t,[]):
                receipt=int(debt*Fraction(str(s['returnFraction'])))
                accepted=int(receipt*Fraction(str(s['acceptedFraction'])))
                arrivals.setdefault(destination,[]).append((receipt,accepted))
            received=sum(a for a,b in arrivals.get(t,[]));accepted=sum(b for a,b in arrivals.pop(t,[]))
            loss=int(eligible*Fraction(str(s['lossFraction'])))
            eligible+=accepted+harvest-loss;held+=received-accepted
            if withdraw and eligible<committed+d['reserveGrams']:break
            eligible-=withdraw;committed-=withdraw
            issue=min(s['requestedGrams'],max(0,eligible-committed-d['reserveGrams']))
            eligible-=issue;unmet=s['requestedGrams']-issue
            obligation,rem=divmod(issue*d['issueMultiplierNum'],d['issueMultiplierDen'])
            if rem:break
            due.setdefault(t+d['returnLagSeasons'],[]).append(obligation)
            harvest=withdraw*d['harvestPerWithdrawnGram']
            trace.append((int(unmet>0),unmet,eligible+held,received))
        if len(trace)!=horizon:out['numPathsFailed']+=1;continue
        out['numPathsCompleted']+=1;hits+=any(row[0] for row in trace)
        for totals,row in zip(stats,trace):
            for j,val in enumerate(row):totals[j]+=val
    if out['numPathsFailed']:
        explain(out,'PATH_FAILED',True,failedPaths=out['numPathsFailed']);out['status']='ERROR';return out
    n=d['numPaths'];p=hits/n;z=1.959963984540054
    center=(p+z*z/(2*n))/(1+z*z/n);half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    out.update(horizonAnyShortageProb=p,horizonWilsonCi95=[max(0,center-half),min(1,center+half)])
    if half>d['targetHalfWidth']:explain(out,'PRECISION_TARGET',True,halfWidth=half)
    for t,(count,u,stock,ret) in enumerate(stats):
        out['perSeasonStats'].append(dict(seasonOffset=t,shortageProbability=count/n,expectedUnfulfilledGrams=u/n,expectedClosingPhysicalGrams=stock/n,expectedActualReturnGrams=ret/n))
    return out

def evaluate(module,payload):
    """Validated public entry point; invalid DTO raises ValidationError or ValueError."""
    handlers={'simulation':simulation,'allocation':allocation,'reserve':reserve,'conservation':conservation}
    def exact_numbers(value):
        if isinstance(value,dict):
            for field,entry in value.items():
                if field.endswith(('Grams','GramsNum','GramsDen')) and entry is not None and type(entry) is not int:
                    raise ValueError('integer grams required: '+field)
                exact_numbers(entry)
        elif isinstance(value,list):
            for entry in value:exact_numbers(entry)
        elif isinstance(value,float) and not math.isfinite(value):raise ValueError('nonfinite input')
    exact_numbers(payload)
    validator(module+'_input').validate(payload)
    result=handlers[module](payload)
    validator(module+'_output').validate(result)
    return result

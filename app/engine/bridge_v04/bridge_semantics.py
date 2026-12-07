"""Independent semantic checks; no database access or engine-internal calls."""
from collections import Counter
from fractions import Fraction
from math import isclose, isfinite, sqrt
from datetime import date
import json, hashlib

VERSION='1.0.0-review'
class ContractError(ValueError): pass

def require(cond, message):
    if not cond: raise ContractError(message)

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)

def digest(value): return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()

def exact_int(value, name='integer', minimum=0, maximum=10**12):
    require(type(value) is int and minimum<=value<=maximum, f'invalid {name}')
    return value

def valid_date(value):
    require(isinstance(value,str) and len(value)==10, 'invalid date')
    try: require(date.fromisoformat(value).isoformat()==value, 'noncanonical date')
    except ValueError as e: raise ContractError('invalid date') from e
    return value

def bounds(value, depth=0):
    require(depth<=20,'excessive nesting')
    if isinstance(value,dict):
        require(len(value)<=100,'too many object keys')
        for key,entry in value.items():
            require(isinstance(key,str) and len(key)<=160,'invalid key')
            bounds(entry,depth+1)
    elif isinstance(value,list):
        require(len(value)<=3000,'too many entries')
        for entry in value: bounds(entry,depth+1)
    elif type(value) is int: require(abs(value)<=10**12,'integer outside lab bounds')
    elif type(value) is float: require(isfinite(value) and abs(value)<=10**12,'invalid number')
    elif isinstance(value,str): require(len(value)<=4096,'oversize string')
    else: require(value is None or type(value) is bool,'non-JSON input')

def ids(items,key):
    keys=[x[key] for x in items]; require(all(isinstance(x,str) and x for x in keys),f'invalid {key}')
    require(len(keys)==len(set(keys)),f'duplicate {key}');return keys

def nearly(a,b):
    return a is None and b is None or a is not None and b is not None and isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)

def validate_allocation(d,r):
    requests=d['requests']; ids(requests,'requestId'); ids(d['eligibleLots'],'lotId')
    rows=sorted(requests,key=lambda x:(x['receivedOrder'] if d['tieBreakRule']=='RECEIVED_ORDER' else x['anonymousGroupCode'],x['requestId']))
    v=d['variety']; unit=1
    if v['enforceWholePackets']:
        num=exact_int(v['packetGramsNum'],'packet numerator',1); den=exact_int(v['packetGramsDen'],'packet denominator',1)
        require(num%den==0,'fractional gram packet');unit=num//den
    a=valid_date(d['asOfDate'])
    eligible={x['lotId']:exact_int(x['eligibleUnreservedGrams']) for x in d['eligibleLots'] if x['qualityCurrentPassed'] and (x['expiryDateLocal'] is None or valid_date(x['expiryDateLocal'])>a)}
    stock=sum(eligible.values()); floor=exact_int(d['reservePolicy']['reserveGrams'])
    cap=min(max(0,stock-floor)//unit,sum(g//unit for g in eligible.values()))
    demand=[exact_int(x['requestedGrams']) for x in rows]; lower=[(exact_int(x['approvedMinGrams'])+unit-1)//unit for x in rows]; upper=[g//unit for g in demand]
    n=min(cap,sum(upper)); feasible=sum(lower)<=n and all(l<=u for l,u in zip(lower,upper))
    require(r['eligibleMassGrams']==stock and r['reserveGrams']==floor and r['preExistingReserveDeficitGrams']==max(0,floor-stock),'stock or reserve summary mismatch')
    status=r['status']; lines=r['lines']; assignments=r['lotAssignments']; m=r['metrics']
    require(m['totalRequestedGrams']==sum(demand),'requested metric mismatch')
    if status in ('ERROR','NONOPTIMAL_TIMEOUT'):
        require(not lines and not assignments and m['totalRecommendedGrams']==0 and m['unmetGrams']==sum(demand) and m['minFulfillmentRatio'] is None,'failed output actionable or inconsistent');return
    require(set(ids(lines,'requestId'))==set(x['requestId'] for x in rows),'missing or extra request line')
    byline={x['requestId']:x for x in lines}; quantities=[exact_int(byline[x['requestId']]['recommendedGrams']) for x in rows]
    for row,q,need in zip(rows,quantities,demand):
        line=byline[row['requestId']];require(q<=need and q%unit==0,'demand or packet bound')
        require(line['recommendedPackets']==(q//unit if v['enforceWholePackets'] else None),'packet metric mismatch')
        require(nearly(line['fulfillmentRatio'],q/need if need else None),'line ratio mismatch')
    require(sum(quantities)<=cap*unit,'capacity exceeded')
    require(m['totalRecommendedGrams']==sum(quantities) and m['unmetGrams']==sum(demand)-sum(quantities),'aggregate totals mismatch')
    ratio=min((q/g for q,g in zip(quantities,demand) if g),default=None)
    require(nearly(m['minFulfillmentRatio'],ratio),'minimum fulfillment mismatch')
    assigned=Counter(); bylot=Counter(); pairs=set()
    for x in assignments:
        key=x['requestId'],x['lotId'];g=exact_int(x['assignedGrams'],minimum=1)
        require(key not in pairs,'duplicate lot assignment');pairs.add(key)
        require(key[0] in byline and key[1] in eligible and g%unit==0,'unknown or fractional assignment');assigned[key[0]]+=g;bylot[key[1]]+=g
    require(all(assigned[k]==x['recommendedGrams'] for k,x in byline.items()),'lot/request mismatch')
    require(all(g<=eligible[k] for k,g in bylot.items()),'lot capacity exceeded')
    if status=='INFEASIBLE':
        require(not feasible and sum(quantities)==0 and not assignments,'false infeasibility or actionable infeasible result');return
    require(status in ('OPTIMAL','FEASIBLE') and feasible,'incorrect feasibility status')
    units=[g//unit for g in quantities]
    require(sum(units)==n and all(l<=q<=u for l,q,u in zip(lower,units,upper)),'not full feasible issue or unmet minimum')
    if d['allocationObjective']=='MAX_MIN' or any(lower) or unit!=1:
        # Certificate: an improvement over achieved exact ratio requires strictly greater
        # fulfillment for every positive request. Check that such improvement is impossible.
        z=min((Fraction(q*unit,g) for q,g in zip(units,demand) if g),default=Fraction(0))
        need=[max(l,(z*g//unit)+1) if g else l for l,g in zip(lower,demand)]
        require(not any(demand) or sum(need)>n or any(a>b for a,b in zip(need,upper)),'max-min objective not optimal')
        # At the attained ratio, allocate the remaining units to earliest tie order.
        base=[max(l,-(-z*g//unit)) for l,g in zip(lower,demand)]
        left=n-sum(base)
        for i,u in enumerate(upper):
            add=min(left,u-base[i]);base[i]+=add;left-=add
        require(base==units,'deterministic max-min tie mismatch')
    elif n:
        shares=[Fraction(n*g,sum(demand)) for g in demand]; expected=[int(x) for x in shares]
        order=sorted(range(len(shares)),key=lambda i:(-(shares[i]-expected[i]),i))
        for i in order[:n-sum(expected)]:expected[i]+=1
        require(expected==units,'proportional remainder mismatch')
    # FEFO and single-lot packet assignment certificate.
    remaining=eligible.copy();expected=[]
    ordered=sorted((x for x in d['eligibleLots'] if x['lotId'] in eligible),key=lambda x:(x['expiryDateLocal'] or '9999-12-31',x['lotId']))
    for row,g in zip(rows,quantities):
        for lot in ordered:
            k=lot['lotId'];take=min(g,(remaining[k]//unit)*unit)
            if take:expected.append((row['requestId'],k,take));remaining[k]-=take;g-=take
            if not g:break
        require(g==0,'FEFO assignment incomplete')
    require(expected==[(x['requestId'],x['lotId'],x['assignedGrams']) for x in assignments],'FEFO assignment mismatch')

def validate_reserve(d,r):
    e,c,f=[exact_int(d[k]) for k in ('eligibleMassGrams','committedGrams','reserveGrams')]
    free=max(0,e-c);protected=min(f,free)
    require(r['policyVersion']==d['policyVersion'],'reserve policy mismatch')
    require([r[k] for k in ('allocatableSurplusGrams','protectedGrams','preExistingReserveDeficitGrams','commitmentDeficitGrams')]==[max(0,free-f),protected,f-protected,max(0,c-e)],'reserve arithmetic mismatch')

def validate_simulation(d,r):
    require(r['randomSeed']==d['randomSeed'],'seed mismatch')
    require(r['assumptions']=={'modelVersion':d['exogenousShockSpec']['modelVersion'],'scenarioVersion':d['scenarioVersion']},'assumption mismatch')
    n=exact_int(r['numPathsCompleted']);f=exact_int(r['numPathsFailed']);N=d['numPaths']
    require(n+f<=N,'path count overflow');p=r['horizonAnyShortageProb'];ci=r['horizonWilsonCi95'];stats=r['perSeasonStats']
    if r['status']!='COMPLETED':
        require(p is None and ci is None and not stats,'failed paths exposed estimates');return
    require(n==N and f==0 and p is not None and ci is not None and len(ci)==2,'completed path accounting')
    require(nearly(p*n,round(p*n)),'probability not consistent with path counts')
    z=1.959963984540054;den=1+z*z/n;center=(p+z*z/(2*n))/den;half=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    require(nearly(ci[0],max(0,center-half)) and nearly(ci[1],min(1,center+half)),'Wilson interval mismatch')
    require([x['seasonOffset'] for x in stats]==list(range(d['horizonSeasons'])),'season sequence mismatch')
    probs=[x['shortageProbability'] for x in stats]
    require(all(nearly(q*n,round(q*n)) for q in probs) and max(probs)<=p+1e-10 and p<=sum(probs)+1e-10,'season/horizon probability contradiction')
    maxd=max(s['requestedGrams'] for s in d['exogenousShockSpec']['states'])
    require(all(x['expectedUnfulfilledGrams']<=maxd+1e-9 and x['expectedUnfulfilledGrams']+1e-9>=x['shortageProbability'] for x in stats),'unfulfilled quantity inconsistent')

def validate_conservation(d,r):
    candidates=d['candidates']; ids(candidates,'varietyId');ids(candidates,'sourceLotId')
    ref={x['varietyId']:x for x in candidates}; allrows=r['admittedShortlist']+r['exceptionList']+r['skippedCandidates']
    require(set(ids(allrows,'varietyId'))==set(ref),'missing or duplicate conservation candidate')
    require(all(x['sourceLotId']==ref[x['varietyId']]['sourceLotId'] for x in allrows),'source lot mismatch')
    require(all(x['reservedGrams']==0 and x['plots']==0 for x in r['exceptionList']+r['skippedCandidates']),'non-admitted recommendation actionable')
    slots=d['availablePlotSlots']; rarity=['CRITICALLY_RARE','RARE','MODERATE','COMMON','UNCLASSIFIED'];expected=[];exceptions=[];skipped=[]
    for c in sorted(candidates,key=lambda x:(x['windowDaysRemaining'],x['hasVerifiedBackup'],rarity.index(x['localRarityClass']),x['eligibleUnreservedGrams'],x['varietyId'])):
        k=c['varietyId'];q=c['latestGerminationRatio'];g=c['minRepresentativeSampleGrams'];low=c['eligibleUnreservedGrams']<=c['lowStockCutoffGrams']
        require(c['sourceEligibleUnreservedGrams']<=c['eligibleUnreservedGrams'],'source quantity exceeds aggregate')
        if c['qualityTestStatus']!='PASSED' or q is None or q<c['minGerminationRatio']:exceptions.append(k)
        elif not low:skipped.append(k)
        elif d['targetSeasonType'] not in c['allowedSeasonTypes'] or min(c['sourceEligibleUnreservedGrams'],c['eligibleUnreservedGrams']-c['reserveGrams'])<g or slots<c['plotCostUnits']:exceptions.append(k)
        else: expected.append((k,g,c['plotCostUnits']));slots-=c['plotCostUnits']
    require(expected==[(x['varietyId'],x['reservedGrams'],x['plots']) for x in r['admittedShortlist']],'conservation capacity/priority mismatch')
    require(exceptions==[x['varietyId'] for x in r['exceptionList']] and skipped==[x['varietyId'] for x in r['skippedCandidates']],'conservation classification mismatch')
    require(r['status']==(('PARTIAL' if expected else 'INFEASIBLE') if exceptions else 'FEASIBLE'),'conservation status mismatch')

def validate_result(module,d,r):
    require(r['contractVersion']==VERSION,'contract version mismatch')
    if module!='reserve':
        require(r['snapshotRevision']==d['snapshotRevision'] and r['inputDigestSha256']==digest(d),'snapshot identity mismatch')
        require(r['methodVersion']=='ref-1','engine method mismatch')
    # The upstream JSON schema validates typed factor parameters. This additional
    # check ensures codes and factors cannot silently diverge.
    codes=r.get('reasonCodes',[])+r.get('warningCodes',[])
    require(len(codes)==len(set(codes)) and set(codes)=={x['code'] for x in r['explanationFactors']},'explanation code/factor mismatch')
    {'allocation':validate_allocation,'reserve':validate_reserve,'simulation':validate_simulation,'conservation':validate_conservation}[module](d,r)

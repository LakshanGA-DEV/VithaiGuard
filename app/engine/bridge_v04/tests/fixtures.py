from ledger_bridge import open_db, transaction
STAMP='2026-12-03T10:00:00Z'
AS_OF='2026-12-03'
BANK='bank-1'; SEASON='sea-1'; VAR='var-1'; DUE='sea-2'
def fixture(path=':memory:', *, packet=False, reserve=2000, second_lot=True, opening_g=8000, held_g=2000, opening_passed=True, requests=None, multiplier=2):
    db=open_db(path,AS_OF,initialize=True)
    with transaction(db,True):
        db.execute("INSERT INTO seed_banks VALUES ('bank-1','SYN01','Synthetic bank','மாதிரி விதை வங்கி','Fixture district',NULL,'Fixture village','OTHER',0,0,?)",(STAMP,))
        db.execute("INSERT INTO bank_policies VALUES ('policy-1','bank-1',1,?,1,1,'CARRY_OPEN','RECEIVED_ORDER','2026-06-01','Synthetic policy',1,?)",(multiplier,STAMP))
        db.execute("INSERT INTO seed_varieties VALUES ('var-1','bank-1','V01','PADDY','Synthetic variety','மாதிரி விதை','[]',NULL,'TRADITIONAL_LANDRACE','RARE',?,?,?,0,?)",(1000 if packet else None,1 if packet else None,int(packet),STAMP))
        db.execute("INSERT INTO agricultural_seasons VALUES ('sea-1','bank-1','S1',1,'SAMBA','2026-08-01','2027-01-31','2027-02-28','ACTIVE',?)",(STAMP,))
        db.execute("INSERT INTO agricultural_seasons VALUES ('sea-2','bank-1','S2',2,'NAVARAI','2027-02-01','2027-05-31','2027-06-30','PLANNED',?)",(STAMP,))
        db.execute("INSERT INTO conservation_criteria VALUES ('criteria-1','bank-1','var-1',1,10000,0.75,180,1000,'[\"SAMBA\",\"NAVARAI\"]',0,1,'fixture-coord',1,?)",(STAMP,))
        db.execute("INSERT INTO reserve_policies VALUES ('floor-1','bank-1','var-1','sea-1',1,'FIXED_GRAMS',?,NULL,'Synthetic floor','fixture-coord',1,?)",(reserve,STAMP))
        db.execute("INSERT INTO reserve_policies VALUES ('floor-2','bank-1','var-1','sea-2',1,'FIXED_GRAMS',?,NULL,'Synthetic floor','fixture-coord',1,?)",(reserve,STAMP))
        add_lot(db,'lot-1',5000 if second_lot else opening_g,'2027-03-01',opening_passed)
        if second_lot:add_lot(db,'lot-2',opening_g-5000,'2027-04-01',opening_passed)
        if held_g:add_lot(db,'lot-held',held_g,None,False)
        if requests is None: requests=[{'id':'req-a','demand_g':6000},{'id':'req-b','demand_g':3000}]
        for order,req in enumerate(requests,1):
            k=req['id'];db.execute('INSERT INTO seed_requests VALUES(?,?,?,?,?,?,?,?,?,?,?)',(k,BANK,SEASON,VAR,'GROUP-'+k,order,req['demand_g'],req.get('minimum_g',0),'2026-12-01','OPEN',STAMP))
    return db
def add_lot(db,k,qty,expiry,passed):
    db.execute('INSERT INTO seed_lots VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(k,BANK,VAR,k,'2026-08-01',expiry,'OPENING_COUNT','PASSED' if passed else 'UNTESTED','ELIGIBLE' if passed else 'HOLD_UNTESTED','SYNTHETIC_FIXTURE',0,STAMP))
    if passed:db.execute('INSERT INTO quality_tests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',('qt-'+k,BANK,k,'2026-10-01','RAG_DOLL_CLOTH',100,90,None,None,0,0,'fixture-coord','PASSED',None,STAMP))
    movement(db,k,'open-'+k,qty,'OPENING_BALANCE','2026-08-01')
def movement(db,lot,key,delta,kind='PHYSICAL_LOSS',day=AS_OF):
    db.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,BANK,lot,SEASON,kind,delta,key,1,None,'fixture-coord',day,'Synthetic movement','SYNTHETIC_FIXTURE',STAMP))
def reserve_lot(db,qty,lot='lot-1',key='reservation-1',status='COMMITTED'):
    db.execute('INSERT INTO regeneration_reservations VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,BANK,VAR,lot,SEASON,qty,1,status,None,None,'fixture-coord','Synthetic commitment',STAMP))
def scenario():
    return {'scenarioVersion':'LAB-DEVELOPMENT-ONLY','randomSeed':319,'numPaths':100,'targetHalfWidth':0.2,'horizonSeasons':2,'returnLagSeasons':1,'harvestPerWithdrawnGram':2,'exogenousShockSpec':{'modelVersion':'IID_SHARED_STATE_V1','states':[{'stateId':'base','probability':1,'requestedGrams':6000,'lossFraction':0,'returnFraction':1,'acceptedFraction':1,'delaySeasons':0}]}}

"""Native trip, salvage, encounter and job rules. IDs are per-save, never wall clock."""
from .runtime import emit,choose
from .atlas import REGIONS
from .stories import JOBS
from .switches import choose_plan
from . import sights
from .lots import lots
import textwrap

def rolls(r):
    k=r.key
    # A deferred change stays pending when the player is still in a yard.
    # Check the distances again in Road when they leave, even in the same hour.
    lines=f'''
let FCWFirst := {r.number}
let FCWHour := floor GameHour
let fcNew := 0
if eval {k}Crossed != FCWTrip
    let {k}Crossed := FCWTrip
    let FCWPasses := FCWPasses + 1
{textwrap.indent(choose_plan(r),'    ')}
{textwrap.indent(sights.deal(r),'    ')}
    let {k}Shift := ({k}Layout * 17 + FCWSeed + (GetRandomPercent)) % 9
    let {k}Toll := 0
    let {k}Raised := 0
    let {k}Scout := 0
    let fcCount := 2 + FCWNight
    if eval (player.GetLevel) >= 8
        let fcCount := fcCount + 1
    endif
    if eval (player.GetLevel) >= 18 || {k}Threat == 4
        let fcCount := fcCount + 1
    endif
    let {k}Charge := fcCount
    let fcNew := 1
endif
let fcCount := {k}Charge
if eval !fcNew && FCWNight != {k}Day
    if eval (player.GetDistance {k}Turn) <= 4100 || (player.GetDistance {k}Outfit0) <= 4100 || (player.GetDistance {k}Outfit1) <= 4100 || (player.GetDistance {k}Outfit2) <= 4100
        SetFunctionValue fcCount
        return
    endif
endif
if fcNew
'''
    for side in ('North','South'):
        for index in range(5):
            lines+=f'    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}{side}Gun{index} {k}{side}Home{index} (fcCount > {index} && !FCWCalm)\n'
        lines+=f'''    if eval {k}Threat == 1 || {k}Threat == 3
        {k}{side}Block.Enable
        {k}{side}Flame.Enable
        {k}{side}Smoke.Enable
    else
        {k}{side}Block.Disable
        {k}{side}Flame.Disable
        {k}{side}Smoke.Disable
    endif
'''
    lines+=f'''    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}SpurGun0 {k}SpurHome0 ((FCWNight || {k}Threat == 4) && !FCWCalm)
    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}SpurGun1 {k}SpurHome1 (FCWNight && fcCount >= 4 && !FCWCalm)
    if eval FCWCalm
        {k}Gangs.Disable
    else
        {k}Gangs.Enable
    endif
endif
if eval FCWNight && !{k}Day && !fcNew && !FCWCalm
    if eval !{k}SpurGun0.GetDead
        {k}SpurGun0.Enable
    endif
    if eval !{k}SpurGun1.GetDead
        {k}SpurGun1.Enable
    endif
elseif eval !FCWNight && {k}Day && !fcNew
    if eval {k}Threat != 4
        {k}SpurGun0.Disable
    endif
    {k}SpurGun1.Disable
endif
'''
    # One of three watches per yard. A payroll attracts thieves and a
    # relieved day crew leaves after sunset. Never swap actors underfoot.
    for p in lots(r):
        n=p.number
        lines+=f'''if fcNew
    let fcRoll := ({k}Shift + {n} * {r.seed%4+2}) % 9
    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}Staff{n} {k}StaffHome{n} (fcRoll > 1 && !FCWNight)
    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}Robber{2*n} {k}RobberHome{2*n} ((fcRoll == 0 || (FCWNight && fcRoll <= 6)) && !FCWCalm)
    Call (CompileScript "FCTheLongHaul/Reinforce.txt") {k}Robber{2*n+1} {k}RobberHome{2*n+1} (FCWNight && fcRoll < 4 && !FCWCalm)
elseif eval FCWNight != {k}Day
    let fcRoll := ({k}Shift + {n} * {r.seed%4+2}) % 9
    if FCWNight
        {k}Staff{n}.Disable
        if eval fcRoll <= 6 && !FCWCalm && !{k}Robber{2*n}.GetDead
            {k}Robber{2*n}.Enable
        endif
        if eval fcRoll < 4 && !FCWCalm && !{k}Robber{2*n+1}.GetDead
            {k}Robber{2*n+1}.Enable
        endif
    else
        {k}Robber{2*n+1}.Disable
        if eval fcRoll > 0
            {k}Robber{2*n}.Disable
        endif
        if eval fcRoll > 1 && !{k}Staff{n}.GetDead
            {k}Staff{n}.Enable
        endif
    endif
endif
'''
    lines+=f'''let {k}Day := FCWNight
if fcArriving
    Call (CompileScript "FCTheLongHaul/Notice.txt") {k}Threat {r.number} fcCount
endif
SetFunctionValue fcCount
'''
    emit('Roll'+str(r.number),'fcArriving','int fcArriving\nint fcCount\nint fcNew\nint fcPlan\nint fcRoll\nint fcUpper\nint fcLower'+sights.LOCALS,lines)

def jobs(r,j):
    k=r.key
    # Persist a separate journal stage to process the result scripts exactly
    # once, even when multiple dialogue choices are made before the menu closes.
    route=f'''
if eval FCWNight && {k}Porch.GetDisabled
    {k}Porch.Enable
elseif eval !FCWNight && !{k}Porch.GetDisabled
    {k}Porch.Disable
endif
if eval {k}HouseState == 4 && {k}Guest.GetDisabled
    {k}Guest.Enable
endif
if eval FCWNight != {k}Day
    if eval (player.GetDistance {k}Turn) > 4100 && (player.GetDistance {k}Outfit0) > 4100 && (player.GetDistance {k}Outfit1) > 4100 && (player.GetDistance {k}Outfit2) > 4100
        Call (CompileScript "FCTheLongHaul/Roll{r.number}.txt") 0
    endif
endif
if eval {k}State >= 1 && {k}Stage < 10
    SetStage {k}Job 10
    SetObjectiveDisplayed {k}Job 10 1
    let {k}Stage := 10
endif
if eval {k}State >= 2 && {k}Stage < 20
    SetStage {k}Job 20
    SetObjectiveCompleted {k}Job 10 1
    SetObjectiveDisplayed {k}Job 20 1
    let {k}Stage := 20
endif
if eval ({k}State == 3 || {k}State == 5) && {k}Stage < 100
    let {k}Stage := 100
    let fcCaps := {j.pay}
    SetStage {k}Job 30
    if {k}State == 3
        let {k}State := 4
        {k}Local2.Enable
        {k}Light1.Enable
        {k}Light2.Enable
        {k}Light3.Enable
        let FCWRep := FCWRep + 1
        player.AddItem SpareParts 2 1
        ref fcRewardCar = player.AuxVarGetRef "_FCWWearOwner"
        if eval FCWWear < 100 && fcRewardCar && (IsFormValid fcRewardCar) && !fcRewardCar.GetDead
            if FCWWear > 26
                let FCWWear := FCWWear - 26
            else
                set FCWWear to 0
            endif
            fcRewardCar.AuxVarSetFlt "_FCWWear" FCWWear
        endif
    else
        let {k}State := 6
        let fcCaps := fcCaps + {40+r.number*7}
        let FCWRep := FCWRep - 1
        {k}Light1.Enable
    endif
    SetObjectiveCompleted {k}Job 20 1
    SetStage {k}Job 100
    CompleteQuest {k}Job
    player.AddItem Caps001 fcCaps 1
    RewardXP {j.xp}
    let FCWJobCount := FCWJobCount + 1
    let FCWPayout := FCWPayout + fcCaps
    MessageEx "{j.name}  /  %g caps. Road jobs %g of 8." fcCaps FCWJobCount
    if FCWJobCount == 8
        MessageEx "THE LONG HAUL  /  All eight dispatches are accounted for."
        RewardXP 500
    endif
endif
if fcAction == 4
    if eval (player.GetDistance {k}Task) < 450
        if {k}State < 2
            set {k}State to 2
            MessageEx "Found the {j.thing}. Return to {j.lead}."
        else
            MessageEx "Already recovered."
        endif
    endif
elseif fcAction == 5
    if eval (player.GetDistance {k}Box) < 420
        if eval {k}BoxRun != FCWTrip
            let {k}BoxRun := FCWTrip
            Call (CompileScript "FCTheLongHaul/Loot.txt") fcAction {r.number}
        else
            MessageEx "Trunk empty. Try another crossing."
        endif
    endif
elseif fcAction == 6
    if eval (player.GetDistance {k}Service) < 470
        player.AuxVarSetRef "_FCWGarage" {k}ServicePad
        MessageBoxExAlt (CompileScript "FCTheLongHaul/Service.txt") "THE LONG HAUL   /   {r.town.upper()}%rGarage, supplies and recovery|Repair with 2 scrap or 60 caps|Fuel up to 31 caps|Water and stimpak 38 caps|Recover car 160 caps|Check wear and cargo|Leave"
    endif
elseif fcAction == 7
    if eval (player.GetDistance {k}Kit) < 420
        if eval {k}KitRun != FCWTrip
            let {k}KitRun := FCWTrip
            Call (CompileScript "FCTheLongHaul/Loot.txt") fcAction {r.number}
        else
            MessageEx "Road kit empty."
        endif
    endif
elseif fcAction == 8
    if eval (player.GetDistance {k}NorthFreight) < 420 || (player.GetDistance {k}SouthFreight) < 420
        if eval {k}FreightRun != FCWTrip
            let {k}FreightRun := FCWTrip
            Call (CompileScript "FCTheLongHaul/Loot.txt") fcAction {r.number}
        else
            MessageEx "Freight already signed out for this district."
        endif
    endif
elseif fcAction == 9
    if eval (player.GetDistance {k}Radio) < 450
        Call (CompileScript "FCTheLongHaul/Notice.txt") {k}Threat {r.number} {k}Charge
        MessageEx "{r.end} is a dead end. Speak to {j.lead} at the garage."
    endif
    return
elseif fcAction == 10
'''
    # The supply locker is personal to this stop and pays once a trip.
    # The site remains a legitimate route option after the scavenging.
    cases=[]
    for p in lots(r):
        n=p.number
        cases.append((f'(player.GetDistance {k}Outfit{n}) < 448',f'''if eval {k}StopRun{n} != FCWTrip
    let {k}StopRun{n} := FCWTrip
    Call (CompileScript "FCTheLongHaul/Loot.txt") {10+n} {r.number}
else
    MessageEx "{p.title}. Already picked clean."
endif'''))
    route+=f'''{textwrap.indent(choose(cases),'    ')}
    return
endif
if eval !{k}Raised && (player.GetDistance {k}Stop) < 1580
    let {k}Raised := 1
    MessageEx "{r.town}   /   {j.lead} takes calls here. Follow the yellow sign to {r.end}."
endif
if eval !{k}Scout && (player.GetDistance {k}Turn) < 2000
    let {k}Scout := 1
    MessageEx "{r.end}   /   Dead end. Check the box and salvage trunk by the fence."
endif
if eval ({k}Toll == 0 || {k}Toll == 2) && (player.GetDistance {k}North) < 915
    let {k}Toll := {k}Toll + 1
    Call (CompileScript "FCTheLongHaul/Hit.txt") {k}Threat 0
elseif eval ({k}Toll == 0 || {k}Toll == 1) && (player.GetDistance {k}South) < 915
    let {k}Toll := {k}Toll + 2
    Call (CompileScript "FCTheLongHaul/Hit.txt") {k}Threat 1
endif
SetFunctionValue {k}Stage
'''
    emit('Road'+str(r.number),'fcAction','int fcAction\nint fcCaps',route)

def generate_jobs(info):
    for r,j,zone in zip(REGIONS,JOBS,info['roads'],strict=True):
        assert zone['id']==r.number
        rolls(r)
        jobs(r,j)

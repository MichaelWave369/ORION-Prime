"""Molar inventory model, with explicit chemical reaction extents and sinks.

Not a calibrated spacecraft design or an operating specification.
"""
from dataclasses import dataclass, replace
from math import isfinite

SPECIES = ("O2", "N2", "CO2", "H2O", "H2", "CH4", "C6H12O6")
# Element counts per molecule, in C/H/O/N order.
ATOMS = ((0,0,2,0),(0,0,0,2),(1,0,2,0),(0,2,1,0),(0,2,0,0),(1,4,0,0),(6,12,6,0))
O2,N2,CO2,H2O,H2,CH4,GLUCOSE = range(7)
ZERO = (0.0,)*7
GASES = (O2,N2,CO2,H2O,H2,CH4)
R = 8.314462618  # J / (mol K)

def finite_nonnegative(x):
    return type(x) in (int,float) and isfinite(x) and x >= 0

def mix(**values):
    if not set(values)<=set(SPECIES): raise ValueError("unknown species")
    return tuple(float(values.get(k,0)) for k in SPECIES)

def change(pool, i, delta):
    result = list(pool)
    result[i] += delta
    if -1e-9 < result[i] < 0: result[i] = 0.0
    return tuple(result)

def add(a,b):
    return tuple(x+y for x,y in zip(a,b,strict=True))

@dataclass(frozen=True)
class Zone:
    name: str
    volume_m3: float
    heat_capacity_kj_k: float
    heat_kj: float
    gas: tuple
    @property
    def temperature_k(self):
        return self.heat_kj/self.heat_capacity_kj_k
    def partial_kpa(self, index):
        return self.gas[index]*R*self.temperature_k/(self.volume_m3*1000)
    @property
    def pressure_kpa(self):
        return sum(self.partial_kpa(i) for i in GASES)

@dataclass(frozen=True)
class State:
    tick: int
    zones: tuple[Zone,Zone]
    potable: tuple
    wastewater: tuple
    reject: tuple
    food: tuple
    captured: tuple
    hydrogen: tuple
    methane: tuple
    external: tuple
    battery_kwh: float
    generated_kwh: float
    consumed_kwh: float
    thermal_input_kj: float
    thermal_rejected_kj: float
    unmet_respiration_mol: float
    unmet_water_mol: float

    def validate(self):
        if type(self.tick) is not int or self.tick<0: raise ValueError("tick")
        if len(self.zones)!=2 or tuple(z.name for z in self.zones)!=("habitat","service"):
            raise ValueError("zones")
        for z in self.zones:
            if not all(finite_nonnegative(x) and x>0 for x in (z.volume_m3,z.heat_capacity_kj_k,z.heat_kj)):
                raise ValueError("zone geometry/heat")
            validate_pool(z.gas,GASES)
        for p,allowed in ((self.potable,(H2O,)),(self.wastewater,(H2O,)),(self.reject,(H2O,)),
                          (self.food,(GLUCOSE,)),(self.captured,(CO2,)),(self.hydrogen,(H2,)),
                          (self.methane,(CH4,)),(self.external,GASES)):
            validate_pool(p,allowed)
        for x in (self.battery_kwh,self.generated_kwh,self.consumed_kwh,self.thermal_input_kj,
                  self.thermal_rejected_kj,self.unmet_respiration_mol,self.unmet_water_mol):
            if not finite_nonnegative(x): raise ValueError("invalid ledger")
        if self.battery_kwh>120: raise ValueError("battery capacity")

def validate_pool(p,allowed):
    if len(p)!=len(SPECIES): raise ValueError("species count")
    if any(not finite_nonnegative(v) or (i not in allowed and v!=0) for i,v in enumerate(p)):
        raise ValueError("invalid pool")

def initial():
    def zone(name,volume,scale):
        return Zone(name,volume,5000*scale,5000*scale*295,
                    mix(O2=6000*scale,N2=23000*scale,CO2=20*scale,H2O=100*scale))
    return State(0,(zone("habitat",700,1),zone("service",350,.5)),mix(H2O=20000),ZERO,ZERO,
                 mix(C6H12O6=1500),ZERO,ZERO,ZERO,ZERO,100,0,0,0,0,0,0)

@dataclass(frozen=True)
class Action:
    mix_fraction: float = .5
    scrub_mol: float = 50
    electrolysis_mol: float = 90
    sabatier_mol: float = 20
    recover_mol: float = 80
    cooling_kj: float = 6000

# Purely synthetic operating bounds, deliberately not physical control parameters.
BOUNDS = {"mix_fraction":.75,"scrub_mol":100,"electrolysis_mol":160,
          "sabatier_mol":40,"recover_mol":150,"cooling_kj":10000}

@dataclass(frozen=True)
class Fault:
    mixing: float = 1
    scrubber: float = 1
    electrolyzer: float = 1
    recovery: float = 1
    solar: float = 1
    cooling: float = 1
    leak_fraction: float = 0
    executive_down: bool = False

@dataclass(frozen=True)
class Result:
    state: State
    flows: dict

def step(s: State,a: Action,f: Fault=Fault()) -> Result:
    s.validate()
    for k,b in BOUNDS.items():
        v=getattr(a,k)
        if not finite_nonnegative(v) or v>b: raise ValueError("invalid action "+k)
    for k in ("mixing","scrubber","electrolyzer","recovery","solar","cooling"):
        v=getattr(f,k)
        if not finite_nonnegative(v) or v>1: raise ValueError("invalid fault "+k)
    if not finite_nonnegative(f.leak_fraction) or f.leak_fraction>.1: raise ValueError("leak")
    h,v=s.zones
    hg,vg=h.gas,v.gas
    potable,waste,reject,food,cap,h2,ch4,external=(s.potable,s.wastewater,s.reject,s.food,
                                                 s.captured,s.hydrogen,s.methane,s.external)
    generated=min(120-s.battery_kwh,16*f.solar)
    power=s.battery_kwh+generated
    def powered(request,cost):
        nonlocal power
        extent=min(request,power/cost)
        power=max(0.0,power-extent*cost)
        return extent
    base=powered(2,1)
    # Metabolic abstraction: glucose + 6 O2 -> 6 CO2 + 6 H2O.
    demand=8.0
    resp=min(demand,food[GLUCOSE],hg[O2]/6)
    food=change(food,GLUCOSE,-resp)
    hg=change(change(hg,O2,-6*resp),CO2,6*resp)
    waste=change(waste,H2O,6*resp)
    water_demand=60.0
    drink=min(water_demand,potable[H2O])
    potable=change(potable,H2O,-drink)
    waste=change(waste,H2O,drink)
    # Mixing exchanges conserved amounts with volume-scaled flow, not CFD.
    fraction=powered(a.mix_fraction*f.mixing,2)
    volume_ratio=v.volume_m3/h.volume_m3
    moved=[0.0]*7
    for i in GASES:
        flux=fraction*(volume_ratio*hg[i]-vg[i])/(1+volume_ratio)
        hg=change(hg,i,-flux)
        vg=change(vg,i,flux)
        moved[i]=flux
    # Equipment in the service zone.
    scrub=powered(min(a.scrub_mol*f.scrubber,vg[CO2]),.02)
    vg=change(vg,CO2,-scrub)
    cap=change(cap,CO2,scrub)
    e=powered(min(a.electrolysis_mol*f.electrolyzer,potable[H2O]),.07)
    potable=change(potable,H2O,-e)
    vg=change(vg,O2,.5*e)
    h2=change(h2,H2,e)
    # CO2 + 4 H2 -> CH4 + 2 H2O. Products remain stored, not vented.
    sab=powered(min(a.sabatier_mol,cap[CO2],h2[H2]/4),.04)
    cap=change(cap,CO2,-sab)
    h2=change(h2,H2,-4*sab)
    ch4=change(ch4,CH4,sab)
    potable=change(potable,H2O,2*sab)
    water=powered(min(a.recover_mol*f.recovery,waste[H2O]),.025)
    waste=change(waste,H2O,-water)
    potable=change(potable,H2O,.98*water)
    reject=change(reject,H2O,.02*water)
    lost=tuple(x*f.leak_fraction for x in hg)
    hg=tuple(x-y for x,y in zip(hg,lost,strict=True))
    external=add(external,lost)
    # Lumped sensible heat ledger. Not a first-law chemical energy model:
    # all heat sources are independent synthetic inputs, not reaction enthalpies.
    heat_input=4000.0+2000.0
    hh=h.heat_kj+4000
    vh=v.heat_kj+2000
    q=.75*(hh/h.heat_capacity_kj_k-vh/v.heat_capacity_kj_k)/(1/h.heat_capacity_kj_k+1/v.heat_capacity_kj_k)
    hh-=q
    vh+=q
    cooled=powered(min(a.cooling_kj*f.cooling,max(0,vh-1)),.0003)
    vh-=cooled
    result=replace(s,tick=s.tick+1,zones=(replace(h,heat_kj=hh,gas=hg),replace(v,heat_kj=vh,gas=vg)),
                   potable=potable,wastewater=waste,reject=reject,food=food,captured=cap,hydrogen=h2,
                   methane=ch4,external=external,battery_kwh=power,generated_kwh=s.generated_kwh+generated,
                   consumed_kwh=s.consumed_kwh+s.battery_kwh+generated-power,
                   thermal_input_kj=s.thermal_input_kj+heat_input,thermal_rejected_kj=s.thermal_rejected_kj+cooled,
                   unmet_respiration_mol=s.unmet_respiration_mol+(demand-resp),
                   unmet_water_mol=s.unmet_water_mol+(water_demand-drink))
    result.validate()
    return Result(result,{"respiration_glucose_mol":resp,"drinking_water_mol":drink,"exchange_mol":moved,
                          "scrub_mol":scrub,"electrolysis_water_mol":e,"sabatier_co2_mol":sab,
                          "recovered_water_feed_mol":water,"leaked_mol":lost,"base_load_unmet_kwh":2-base,
                          "conduction_kj":q,"cooling_kj":cooled})

def balances(s):
    pools=[z.gas for z in s.zones]+[s.potable,s.wastewater,s.reject,s.food,
                                   s.captured,s.hydrogen,s.methane,s.external]
    totals=[sum(p[i] for p in pools) for i in range(7)]
    return {**{k:sum(n*atoms[j] for n,atoms in zip(totals,ATOMS,strict=True))
              for j,k in enumerate(("carbon_mol","hydrogen_mol","oxygen_mol","nitrogen_mol"))},
            "electrical_kwh":s.battery_kwh+s.consumed_kwh-s.generated_kwh,
            "sensible_heat_kj":sum(z.heat_kj for z in s.zones)+s.thermal_rejected_kj-s.thermal_input_kj}

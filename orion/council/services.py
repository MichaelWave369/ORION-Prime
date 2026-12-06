"""Nine bounded services. No service method applies anything to a plant."""
from .contracts import SPECIALISTS, budget, intent

def evaluate(snapshot, outages=()):
    x=snapshot.record()
    obs, inv, eco, eq = (x[k] for k in ("observations","inventories","ecosystem","equipment"))
    invalid=set(x["missing"]+x["contradictions"])
    reports, proposals = [], []
    def record(issuer,status,reason,method,observations=None):
        reports.append(dict(issuer=issuer,status=status,reason=reason,method=method,
                            observations=observations or {}))
    for who in SPECIALISTS:
        if who in outages:
            record(who,"OFFLINE","fixture_outage","none")
        elif who=="Navigator":
            record(who,"ABSTAIN","no_trajectory_or_guidance_simulator","none")
        elif who=="Guardian":
            record(who,"ADVISORY","reports_constraints_only; independent_guardian_decides",
                   "deterministic_policy_report",x["constraints"])
        elif who=="Scientist":
            record(who,"ADVISORY","reports_anomalies_and_forecast_scope_not_causality",
                   "deterministic_provenance_checks",
                   dict(missing=x["missing"],contradictions=x["contradictions"],
                        ridge_disposition=x["forecasts"]["ridge"]["disposition"]))
        elif who=="Medic":
            ks=("habitat_o2_kpa","habitat_co2_kpa","habitat_temperature_k","atmospheric_imbalance")
            if invalid.intersection("observations/"+k for k in ks):
                record(who,"ABSTAIN","insufficient_environmental_telemetry","none")
            else:
                record(who,"ADVISORY","synthetic_environmental_exposure_flags_only_no_clinical_claim",
                       "deterministic_observation",{k:obs[k] for k in ks})
        else:
            needed={
                "LifeSupport":("observations/atmospheric_imbalance","inventories/water_mol","equipment/chemical_loop"),
                "Ecologist":("ecosystem/standing_mol","inventories/food_mol","equipment/lamp"),
                "Engineer":("equipment/cooling","equipment/lamp"),
                "Energy":("inventories/battery_kwh","observations/temperature_excursion_k","equipment/cooling"),
                "Quartermaster":("inventories/food_mol","observations/last_unmet_metabolism"),
            }[who]
            if invalid.intersection(needed):
                record(who,"ABSTAIN","invalid_required_telemetry","none")
                continue
            action=None
            if who=="LifeSupport":
                action="stabilize_air" if obs["atmospheric_imbalance"] else "recycle_water" if inv["water_mol"]<2400 else None
                facts=dict(imbalance=obs["atmospheric_imbalance"],potable_mol=inv["water_mol"])
            elif who=="Ecologist":
                action="sustain_crops" if eq["lamp"] and eco["standing_mol"]>=18 and inv["food_mol"]<240 else None
                facts=x["forecasts"]["garden"]
            elif who=="Engineer":
                action="defer_equipment" if not (eq["cooling"] and eq["lamp"]) else None
                facts=eq
            elif who=="Energy":
                action="reserve_power" if inv["battery_kwh"]<25 else "cool_priority" if obs["temperature_excursion_k"]>6 else None
                facts=dict(battery_kwh=inv["battery_kwh"],temp_excursion_k=obs["temperature_excursion_k"],
                           budget=budget(x))
            else:
                action="preserve_food" if inv["food_mol"]<192 else None
                facts=dict(food_mol=inv["food_mol"],hours_at_synthetic_nominal_demand=round(inv["food_mol"]/8,4))
            if action:
                p=intent(snapshot,action)
                if p["evidence_grade"]!="bounded":
                    record(who,"ABSTAIN","incomplete_or_conflicting_support","none",facts)
                    continue
                proposals.append(p)
            record(who,"PROPOSED" if action else "ADVISORY",action or "no_rule_trigger",
                   "deterministic_rules",facts)
    return reports, proposals

"""Independent substep stock experiment. Does not interpolate or control the hourly plant."""
from orion.council.contracts import digest


def evaluate():
    cases=[]
    for start in (5,6,7,8):
        for duration in (1,2,3,0):
            values=[]; stock=0; previous_flag=False; events=[]
            for q in range(1,25):
                disturbed=start<=q<start+duration
                stock=min(20,stock+7) if disturbed else max(0,stock-9)
                values.append(stock)
                cheap=stock>=7
                if cheap and not previous_flag:
                    events.append(q)
                previous_flag=cheap
            hazard={i+1 for i,v in enumerate(values) if v>=7}
            coarse=set(range(4,25,4))
            fine=set(range(1,25))
            event=coarse.union(events)
            cases.append(dict(start_quarter=start,pulse_quarters=duration,values=values,hazard=sorted(hazard),
                detected=dict(hourly=bool(hazard&coarse),quarter_hourly=bool(hazard&fine),
                              event_advised=bool(hazard&event)),
                cost=dict(hourly=len(coarse),quarter_hourly=len(fine),
                          event_advised=len(event)+len(fine)*.125)))
    methods={m:dict(detected=sum(c["detected"][m] for c in cases),cost_units=sum(c["cost"][m] for c in cases))
             for m in ("hourly","quarter_hourly","event_advised")}
    return dict(schema="orion.discrimination.subhour.v1",step_hours=.25,
                hypothesis="separate abstract stock; not integrated control or calibration",
                cheap_event_sensor_cost_per_quarter=.125, actual_substep_hazards=sum(bool(c["hazard"]) for c in cases),
                methods=methods,cases=cases,cases_sha256=digest(cases),execution_authority=False)

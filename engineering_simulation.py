"""Synthetic Project 3 discrete-event experiment; does NOT read or fabricate student data.

Assumptions are user-changeable: Poisson arrivals, exponential prep times,
fixed number of workers, and pre-order pickup duration. Report only simulated
results as simulated; validate parameters against observations before decisions.
"""
from __future__ import annotations
import argparse
import csv
import random
import statistics
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Assumptions:
    visitors: int = 80
    interval_minutes: int = 60
    workers: int = 3
    counter_service_minutes: float = 4.0
    preorder_share: float = 0.45
    pickup_service_minutes: float = 0.75
    trials: int = 40
    seed: int = 73


def queue_waits(arrivals: list[float], workers: int, mean_service: float, rng: random.Random) -> list[float]:
    """First-available-server queue, independent service durations."""
    ready=[0.0]*workers
    waits=[]
    for arrival in arrivals:
        idx=min(range(workers),key=lambda i:ready[i])
        start=max(arrival,ready[idx])
        waits.append(start-arrival)
        ready[idx]=start+rng.expovariate(1.0/mean_service)
    return waits


def one_trial(a:Assumptions,rng:random.Random) -> dict[str,float]:
    arrivals=sorted(rng.uniform(0,a.interval_minutes) for _ in range(a.visitors))
    baseline=queue_waits(arrivals,a.workers,a.counter_service_minutes,rng)
    preorder=[]; counter=[]
    for t in arrivals:
        (preorder if rng.random()<a.preorder_share else counter).append(t)
    wait_counter=queue_waits(counter,a.workers,a.counter_service_minutes,rng)
    # Assumption: dedicated pre-order pickup staff (one worker) and already prepared items.
    wait_pickup=queue_waits(preorder,1,a.pickup_service_minutes,rng)
    return {
        'baseline_avg_wait_min': statistics.mean(baseline),
        'scenario_avg_wait_min': statistics.mean(wait_counter+wait_pickup),
        'baseline_p95_wait_min': sorted(baseline)[int(.95*(len(baseline)-1))],
        'scenario_p95_wait_min': sorted(wait_counter+wait_pickup)[int(.95*(len(arrivals)-1))],
        'preorder_students':len(preorder),
        'traditional_students':len(counter),
    }


def run(a:Assumptions):
    if a.visitors<1 or a.interval_minutes<1 or a.workers<1 or a.trials<1 or not (0<=a.preorder_share<=1) or a.counter_service_minutes<=0 or a.pickup_service_minutes<=0:
        raise ValueError('Check model assumptions; use positive values and preorder share in [0,1].')
    rng=random.Random(a.seed)
    return [one_trial(a,rng) for _ in range(a.trials)]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Synthetic canteen queue simulation: model evidence only')
    parser.add_argument('--visitors',type=int,default=80)
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--preorder-share',type=float,default=.45)
    parser.add_argument('--trials',type=int,default=40)
    parser.add_argument('--output',default='simulated_queue_results.csv')
    args=parser.parse_args()
    a=Assumptions(visitors=args.visitors,workers=args.workers,preorder_share=args.preorder_share,trials=args.trials)
    rows=run(a)
    out=Path(args.output)
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['trial']+list(rows[0]))
        w.writeheader()
        for idx,record in enumerate(rows,1): w.writerow({'trial':idx,**{k:round(v,3) for k,v in record.items()}})
    print('SYNTHETIC MODEL ONLY. Parameters:',a)
    for key in ('baseline_avg_wait_min','scenario_avg_wait_min','baseline_p95_wait_min','scenario_p95_wait_min'):
        print(key,round(statistics.mean(r[key] for r in rows),2))
    print('Results saved:',out)

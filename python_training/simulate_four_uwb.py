"""Configurable 2-D four-node bistatic geometry experiment (synthetic, not CIR/CNN validation)."""
import argparse
import csv
import itertools
import json
import shutil
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import least_squares

NODE_IDS = (0, 1, 2, 4)
PAIRS = np.array(list(itertools.combinations(range(4), 2)))
LINKS = [f"{NODE_IDS[i]}-{NODE_IDS[j]}" for i, j in PAIRS]
C_M_NS = 0.299792458
DEFAULT = dict(room=[6., 4.], anchors=[[0., 0.], [6., 0.], [6., 4.], [0., 4.]],
               frames=120, seed=42, noise_ns=0.3, nlos_probability=0.1,
               nlos_bias_ns=2., dropout=0.05, duration_s=20.)


def validate(cfg):
    room = np.asarray(cfg["room"], dtype=float)
    a = np.asarray(cfg["anchors"], dtype=float)
    if room.shape != (2,) or not np.all(np.isfinite(room)) or np.any(room <= 0):
        raise ValueError("Room must contain two finite positive dimensions (m).")
    if a.shape != (4, 2) or not np.all(np.isfinite(a)) or np.any(a < 0) or np.any(a > room):
        raise ValueError("Four finite x/y node locations inside the room are required.")
    if min(np.linalg.norm(a[i]-a[j]) for i, j in PAIRS) < 1e-6:
        raise ValueError("Node locations must be distinct.")
    for i, j, k in itertools.combinations(range(4), 3):
        if np.linalg.matrix_rank(np.stack([a[j]-a[i], a[k]-a[i]])) < 2:
            raise ValueError("Every triple of nodes must be non-collinear.")
    for key in ["noise_ns", "nlos_bias_ns", "duration_s", "nlos_probability", "dropout"]:
        if not np.isfinite(cfg[key]) or cfg[key] < 0:
            raise ValueError(f"Invalid {key}.")
    if not 0 <= cfg["dropout"] <= 1 or not 0 <= cfg["nlos_probability"] <= 1:
        raise ValueError("Probabilities must be between 0 and 1.")
    if not isinstance(cfg["frames"], int) or not 3 <= cfg["frames"] <= 5000 or cfg["duration_s"] <= 0:
        raise ValueError("Use 3–5000 frames and a positive duration.")
    return room, a


def delays(x, anchors):
    d = np.linalg.norm(np.asarray(x)[..., None, :] - anchors, axis=-1)
    return (d[..., PAIRS[:, 0]] + d[..., PAIRS[:, 1]]) / C_M_NS


def simulate(cfg=None):
    cfg = {**DEFAULT, **(cfg or {})}
    room, a = validate(cfg)
    rng = np.random.default_rng(cfg["seed"])
    time = np.linspace(0, cfg["duration_s"], cfg["frames"])
    phase = 2*np.pi*time/cfg["duration_s"]
    truth = room * np.column_stack([.5+.34*np.cos(phase), .5+.32*np.sin(2*phase)])
    exact = delays(truth, a)
    nlos = rng.random(exact.shape) < cfg["nlos_probability"]
    lost = rng.random(exact.shape) < cfg["dropout"]
    observed = np.maximum(0., exact + rng.normal(0, cfg["noise_ns"], exact.shape)
                          + nlos*rng.exponential(cfg["nlos_bias_ns"], exact.shape))
    observed[lost] = np.nan
    estimates = np.full_like(truth, np.nan)
    grid = np.stack(np.meshgrid(np.linspace(0, room[0], 13), np.linspace(0, room[1], 13)), -1).reshape(-1, 2)
    grid_delays = delays(grid, a)
    scale = max(cfg["noise_ns"], 0.1)
    for t, z in enumerate(observed):
        valid = np.isfinite(z)
        if valid.sum() < 3:
            continue
        r = (grid_delays[:, valid]-z[valid])/scale
        cost = np.sum(2*(np.sqrt(1+r*r)-1), axis=1)
        result = least_squares(lambda x: (delays(x, a)[valid]-z[valid])/scale,
                               grid[np.argmin(cost)], bounds=(np.zeros(2), room),
                               loss="soft_l1", max_nfev=100)
        if result.success and np.linalg.matrix_rank(result.jac) == 2:
            estimates[t] = result.x
    error = np.linalg.norm(estimates-truth, axis=1)
    ok = np.isfinite(error)
    metrics = dict(provenance="synthetic_geometry_only", frames=len(time), valid_frames=int(ok.sum()),
                   coverage=float(ok.mean()), rmse_m=float(np.sqrt(np.mean(error[ok]**2))) if ok.any() else None,
                   mae_m=float(np.mean(error[ok])) if ok.any() else None,
                   p90_m=float(np.percentile(error[ok],90)) if ok.any() else None)
    return dict(config=cfg, time=time, truth=truth, estimates=estimates, error=error,
                exact=exact, observed=observed, nlos=nlos, lost=lost, metrics=metrics)


def export(result, output="simulation_results", show=False):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    cfg = result["config"]
    room, a = validate(cfg)
    (out/"config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    (out/"metrics.json").write_text(json.dumps(result["metrics"], indent=2), encoding="utf-8")
    def clean(row):
        return ["" if isinstance(x, (float, np.floating)) and not np.isfinite(x) else x for x in row]
    with (out/"trajectory.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_s","true_x_m","true_y_m","estimated_x_m","estimated_y_m","error_m","valid_links"])
        for t, p, q, e, z in zip(result["time"], result["truth"], result["estimates"], result["error"], result["observed"]):
            w.writerow(clean([t,*p,*q,e,int(np.isfinite(z).sum())]))
    with (out/"links.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_s","link","true_tof_ns","observed_tof_ns","nlos_injected","dropped"])
        for t in range(len(result["time"])):
            for j, link in enumerate(LINKS):
                w.writerow(clean([result["time"][t],link,result["exact"][t,j],result["observed"][t,j],
                                  int(result["nlos"][t,j]),int(result["lost"][t,j])]))
    fig, axes = plt.subplots(1,2,figsize=(12,5),layout="constrained")
    ax=axes[0]
    for i,j in PAIRS:
        ax.plot(*a[[i,j]].T,color="#b8c5d1",lw=1,ls="--",zorder=0)
    ax.plot(*result["truth"].T,color="#244d79",label="Ground truth")
    ax.plot(*result["estimates"].T,color="#008b80",label="Estimate",alpha=.8)
    ax.scatter(*a.T,color="#172d39",marker="s",s=70,zorder=4)
    for i,(x,y) in enumerate(a):
        ax.annotate(f"UWB {NODE_IDS[i]}",(x,y),xytext=(5,7),textcoords="offset points",clip_on=False)
    ax.set(xlim=(-.08*room[0],1.08*room[0]),ylim=(-.08*room[1],1.08*room[1]),xlabel="x (m)",ylabel="y (m)",title="Four fixed UWB nodes")
    ax.set_aspect("equal"); ax.legend(loc="best"); ax.grid(alpha=.2)
    axes[1].plot(result["time"],result["error"],color="#008b80")
    axes[1].set(xlabel="Time (s)",ylabel="Position error (m)",title="Frame-by-frame error")
    axes[1].grid(alpha=.2)
    fig.suptitle("Synthetic bistatic ToF simulation — geometry-only estimator",fontsize=13)
    fig.savefig(out/"simulation.png",dpi=180)
    if show: plt.show()
    plt.close(fig)
    archive=shutil.make_archive(str(out.resolve()),"zip",root_dir=out)
    return archive


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,help="JSON configuration (optional)")
    p.add_argument("--output",default="runs/simulation")
    args=p.parse_args()
    result=simulate(json.loads(args.config.read_text()) if args.config else None)
    print(json.dumps(result["metrics"],indent=2))
    print(export(result,args.output))

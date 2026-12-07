import sys, json, time, numpy as np
sys.path.insert(0, '/tmp/cs2fix/root/scripts')
import cs2_players as P
assert str(P.ROOT) == '/tmp/cs2fix/root', P.ROOT
t=time.time()
fj = json.loads(P.FIT.read_text())
M = P.Maps()
c = P.contributions(M, np.array([fj["beta"][k] for k in P.STATS]), np.array(fj["mline"]), fj["params"].get("pm", 0.0))
pf = P.prospect_fit(M, c, fj["params"], P.load_pdir())
print(json.dumps({k: pf[k] for k in ("keep","centred","cuts","nTune")}, default=str))
print({k:(v["b"],v["mse"],v["t"]) for k,v in pf["models"].items()})
print("reach", pf.get("reach"))
mode = sys.argv[1]
if mode == "refit_only": pf["centred"]["use"] = False
fj["prospects"] = pf
P.FIT.write_text(json.dumps(fj, indent=1, default=float))
P.build()
o = json.loads(P.OUT.read_text())
json.dump(o, open(f'/tmp/cs2fix/out_{mode}.json','w'))
print(time.time()-t)

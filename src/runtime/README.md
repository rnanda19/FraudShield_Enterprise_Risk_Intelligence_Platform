# src/runtime

Copied unchanged from Corporate Credit Risk IQ (`src/runtime/`, itself from the owner's BankHealth IQ K1 runtime).

WARP limits: thread cap at 92% of logical CPUs, RAM cap 92%, and a 20-second cooling hold after each 10 minutes of
continuous running, taken only when the hottest readable sensor is at or above 50 C. `temp_monitor.py` is the small
always-on-top temperature window (orange at 50 C, blinking red at 60 C); `temp_sources.py` reads the sensors.

FraudShield's 13 notebooks were executed before this runtime existed and are **not** re-executed or edited to import
it (that would change their saved outputs). Use it in any new or re-run notebook:

```python
import sys; sys.path.insert(0, str(PROJECT_ROOT / "src" / "runtime"))
import nb_runtime
rt = nb_runtime.start(monitor=True)   # thread cap 92%, RAM cap 92%, launches temperature monitor
...
rt.tick("after stage X")              # 20 s hold only after 10 min AND a sensor >= 50 C
rt.check_ram()                        # waits if RAM >= 92%
print(rt.summary())
```

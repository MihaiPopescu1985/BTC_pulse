# trials

Work kept because it is worth returning to, not because it runs. Nothing here
is on the publishing path, nothing here is tested, and **the imports are
broken** -- the drivers were written to sit inside a package that no longer
exists. The models themselves import; `run_*.py` does not.

What is left here is being migrated into `articles/`, one piece at a time, and
this folder goes when the last of it has moved. `GUIDELINES.md` says where
finished work goes instead.

## Hazards and exposure

`hazard_calibrated.py` estimates the calibrated probability of a sharp adverse
move within a fixed horizon: a logistic model over price features, with the
event thresholds taken from training-period quantiles, and every metric from
scikit-learn. `run_hazard_train.py` drives it and saves a model pack.

`exposure.py` with `run_exposure.py` turns regime probabilities and hazards
into a single exposure series. It estimates nothing -- it is a mapping, built
from clipping, scaling and threshold rules.

Both read a table of derived price features that no longer has a Python
producer: the feature computation moved into the browser. Rebuilding it is the
first job of whoever picks either of these up, and it is not worth doing in
advance.

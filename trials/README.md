# trials

Work kept because it is worth returning to, not because it runs. Nothing here
is on the publishing path, nothing here is tested, and **the imports are
broken** -- the drivers were written to sit inside a package that no longer
exists. The models themselves import; `run_*.py` does not.

What is left here is being migrated into `articles/`, one piece at a time, and
this folder goes when the last of it has moved. `GUIDELINES.md` says where
finished work goes instead.

## Exposure

`exposure.py` with `run_exposure.py` turns regime probabilities and hazard
probabilities into a single exposure series. It estimates nothing -- it is a
mapping, built from clipping, scaling and threshold rules.

It reads a table of derived price features that no longer has a Python
producer, the feature computation having moved into the browser, and it needs
the two models whose probabilities it combines. Rebuilding all of that is the
first job of whoever picks it up, and it is not worth doing in advance.

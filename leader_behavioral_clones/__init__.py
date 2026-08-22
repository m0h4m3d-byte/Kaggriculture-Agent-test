"""Umbrella package for all behavioral clones.

Each subpackage is a SELF-CONTAINED behavioral clone of exactly one replay
source (see README.md at this level for the structure and provenance rules).
Clones never import from each other; every clone carries its own state /
config / policy / actions / validation / tests layers so its provenance
chain stays independent and auditable.
"""

# DWG tools

Rebuild die areas, weights and section properties from a manufacturer DWG in which each die is drawn as a named block
(a closed polyline outline, plus inner loops for hollow dies).

```bash
cd tools/dwg
npm install
node dwg_to_json.mjs "FG 2000 Storefront.dwg" fg2000_dwg.json
python3 -I die_props.py fg2000_dwg.json die_props.json
```

`die_props.py` computes, for every block named like a part (`fg2100`, `mo243`, `rs1`, ...):

- exact area (shoelace plus circular segments for bulged arcs)
- centroid and centroidal I about the block's drawn x and y axes (arcs discretised)
- bounding box and whether the die is hollow

Weight per foot = area (in²) x 12 x density (0.0975 lb/in³ for 6063 aluminum, 0.2836 for steel).

Checked against OBE's FG 2000 structural chart: RS-1 steel I = 2.100 and FG-2104 I = 0.365 match exactly;
FG-2101 + FG-2102 is 3.208 vs 3.220. FG-2100 + FG-2102 (2.491 vs 2.607) and FG-2107 (3.085 vs 2.923) differ by about 5%.
The data file uses the lower value for design.

The DWG itself is OBE's published file and is not stored in this repo. Download it from the FG-2000 page on obe.com.

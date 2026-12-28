"""Writes the village's clothes: one file for men and women, one for the Elder."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elder import *
from stage import clear
def write(name, sets, materials):
    pieces = []
    for prefix, ps in sets:
        for p in ps: p.name = f'{prefix}_{p.name}'; pieces.append(p)
    save(pieces, materials, f'{ROOT}/runtime/assets/classic/people/{name}.glb', f'{ROOT}/art/classic/people/{name}.blend')
clear(); men, mens, gear_ = pieces(); women, womens, _ = her_pieces()
write('arroyo', [('man', men), ('woman', women)], {'hide': surface('arroyo_hide_men', mens), 'hers': surface('arroyo_hide_women', womens), 'gear': surface('arroyo_gear', gear_)})
clear(); ps, cloth, a = elder_pieces(); write('elder', [('elder', ps)], {'gown': surface('elder_gown', cloth), 'gear': surface('elder_gear', a)})

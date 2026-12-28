"""The Elder in the film: the same head for under a hood, hair drawn back, without the comb and the ear twigs."""
from people import ahelder
from person import Sitter
w = ahelder.person; person = Sitter("ahelder_hood", w.head.d, w.folds, w.tone, ahelder.tame, w.locks, w.iris, white=w.white, broad=0., stern=0.); person.head.ear = w.head.ear; person.head.brow_drop = w.head.brow_drop; person.milky = w.milky
person.head.grim = 0.22

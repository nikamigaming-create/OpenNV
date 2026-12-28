"""Where the eyes, nose, mouth and jaw lie in the old games' talking portraits, in picture points.

The faces in the shared cast were fitted to these: python -m worlds.classic.portraits prints how well each one sits.
"""
MARKS={
'killian':('m','killn',dict(eyeOL=(128,82),eyeIL=(147,83),eyeIR=(173,81),eyeOR=(192,80),browOL=(122,72),browIL=(151,71),browIR=(169,71),browOR=(193,71),tip=(165,106),base=(164,113),alaL=(152,110),alaR=(175,108),mouthL=(141,122),mouthR=(183,121),lipT=(163,125),lipB=(163,133),chin=(160,153),side1=(111,125),side2=(191,125),side3=(112,92),side4=(197,92))),
'gizmo':('m','gizmo',dict(eyeOL=(139,56),eyeIL=(157,57),eyeIR=(192,57),eyeOR=(210,56),browOL=(136,42),browIL=(163,46),browIR=(184,46),browOR=(213,42),tip=(175,79),base=(175,86),alaL=(160,83),alaR=(192,83),mouthL=(153,100),mouthR=(196,100),lipT=(175,97),lipB=(175,107),chin=(176,145),top=(172,1),side1=(119,100),side2=(230,100),side3=(123,57),side4=(222,57),side5=(121,130),side6=(228,130))),
'tandi':('f','tandi',dict(eyeOL=(75,74),eyeIL=(92,73),eyeIR=(117,74),eyeOR=(135,73),browOL=(72,66),browIL=(94,64),browIR=(115,64),browOR=(138,64),tip=(101,90),base=(102,98),alaL=(93,95),alaR=(112,95),mouthL=(86,113),mouthR=(119,112),lipT=(102,110),lipB=(103,121),chin=(105,140),side1=(70,113),side2=(140,113),side3=(65,80),side4=(143,80),side5=(76,126),side6=(133,126))),
'aradesh':('m','ardsh',dict(eyeOL=(79,79),eyeIL=(100,80),eyeIR=(129,81),eyeOR=(151,79),browOL=(75,52),browIL=(107,56),browIR=(122,56),browOR=(152,52),tip=(119,114),base=(115,121),alaL=(103,114),alaR=(132,112),mouthL=(96,132),mouthR=(142,130),lipT=(117,131),lipB=(117,146),chin=(117,177),top=(115,2),side1=(75,130),side2=(158,130),side3=(70,85),side4=(166,85),side5=(83,155),side6=(150,155))),
'nicole':('f','nicol',dict(eyeOL=(116,68),eyeIL=(134,69),eyeIR=(150,69),eyeOR=(165,68),browOL=(111,54),browIL=(133,57),browIR=(151,57),browOR=(169,55),tip=(142,88),base=(142,94),alaL=(134,92),alaR=(150,92),mouthL=(126,104),mouthR=(151,104),lipT=(142,101),lipB=(141,111),chin=(140,125),side1=(106,103),side2=(167,103),side3=(105,68),side4=(171,70),side5=(112,113),side6=(163,115))),
'butch':('m','butch',dict(eyeOL=(91,74),eyeIL=(116,74),eyeIR=(144,73),eyeOR=(168,73),browOL=(80,62),browIL=(122,63),browIR=(138,63),browOR=(177,62),tip=(132,86),base=(131,98),alaL=(116,95),alaR=(148,93),mouthL=(103,109),mouthR=(161,110),lipT=(131,108),lipB=(131,119),chin=(131,148),top=(133,3),side1=(74,110),side2=(182,110),side3=(68,73),side4=(189,73),side5=(79,130),side6=(174,130))),
'jain':('f','jainn',dict(eyeOL=(107,76),eyeIL=(122,76),eyeIR=(146,76),eyeOR=(162,75),tip=(131,93),base=(132,100),alaL=(122,97),alaR=(142,98),mouthL=(110,118),mouthR=(149,119),lipT=(130,115),lipB=(131,126),chin=(133,139),side3=(98,85),side4=(165,85))),
}

if __name__=='__main__':
    from . import core,likeness as L
    import numpy as np
    head=L.Head();race,people=L.population()
    for name,(sex,picture,marks) in MARKS.items():
        _,turn,off,odd=L.fit(head,marks,people[sex],.6);print(name,'mean miss',round(float(np.mean(list(off.values()))),1),'% of eye to chin; how unusual',round(odd,2))

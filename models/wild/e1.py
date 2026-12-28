import json,re,time
def save(p,s):
    for _ in range(40):
        try: open(p,'w',encoding='utf8',newline='\n').write(s); return
        except OSError: time.sleep(1)
    raise SystemExit('locked '+p)
p='runtime/config/classic-creatures-v1.json'
lines=open(p,encoding='utf8').read().split('\n')
for i,l in enumerate(lines):
    m=re.search(r'"ArtBase": "(\w+)"',l)
    if not m or '"habit1"' not in l or '"falls"' in l: continue
    c=re.search(r'creatures/(\w+)/skeleton',l).group(1)
    if c not in('radscorpion','nvmantis','giantant'): continue
    l=re.sub(r'("Animations": \{[^}]*)\}',lambda m:m.group(1)+f', "falls": "meshes/creatures/{c}/idleanims/mtspecialidle_knockdownfaceleft.kf"'+'}',l,1)
    l=re.sub(r'("SourceAnimations": \{[^}]*)\}',lambda m:m.group(1)+', "102": "falls"}',l,1)
    lines[i]=l
json.loads('\n'.join(lines)); save(p,'\n'.join(lines))
p='runtime/src/Campaigns/Classic/Native/ClassicCreatureBody.Merging.cs'
s=open(p,encoding='utf8').read()
s=s.replace("""    /// <summary>The states above those of the original, for animals of the open land: how they lie, and habits of their kind.</summary>
    internal const int LiesLeft = 100, LiesRight = 101, FirstHabit = 110;""","""    /// <summary>The states above those of the original, for animals of the open land: how they lie or go down, and habits of their kind.</summary>
    internal const int LiesLeft = 100, LiesRight = 101, GoesDown = 102, FirstHabit = 110;""")
save(p,s)
p='runtime/src/Campaigns/Classic/Native/ClassicCountryWildlife.cs'
s=open(p,encoding='utf8').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r("LyingOver = ClassicCreatureBody.LiesRight;","LyingOver = ClassicCreatureBody.LiesRight, GoingDown = ClassicCreatureBody.GoesDown;")
r("Running, Lying, LyingOver }","Running, Lying, LyingOver, GoingDown }")
r("""            ClassicDeed.Fall or ClassicDeed.Lie when Side() is""","""            ClassicDeed.Fall when body.Clips.ContainsKey(GoingDown) => (GoingDown, Down()),
            ClassicDeed.Lie when body.Clips.ContainsKey(GoingDown) => (GoingDown, 1),
            ClassicDeed.Fall or ClassicDeed.Lie when Side() is""")
r("            ClassicDeed.Fall => (Falling, Math.Min(1, animal.Since)),","            ClassicDeed.Fall => (Falling, Down()),")
r("        int? Habit() =>","        float Down() => Math.Min(1, animal.Since / ClassicWildlife.SecondsToFall);\n        int? Habit() =>")
r("        body.Shown.PublishPhase(state, phase, passed);","        body.Shown.PublishPhase(state, phase, passed);\n        // What has no clip for lying down is tipped over as a whole.\n        body.Shown.Face(Vector3.Forward);")
save(p,s)

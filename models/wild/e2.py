import re
exec(open('local/wild/e1.py').read().split("p='runtime")[0])
p='runtime/config/classic-creatures-v1.json'
s=open(p,encoding='utf8').read()
s=s.replace(', "falls": "meshes/creatures/nvmantis/idleanims/mtspecialidle_knockdownfaceleft.kf"','')
out=[]
for l in s.split('\n'):
    if '"ArtBase": "mamant"' in l: l=l.replace(', "102": "falls"','')
    out.append(l)
s='\n'.join(out); json.loads(s); save(p,s)
p='runtime/src/Campaigns/Classic/Native/ClassicCountryWildlife.cs'
s=open(p,encoding='utf8').read()
s=s.replace("    internal void ShowAll(float passed)\n","    /// <param name=\"fluent\">Up to how many metres away they move with every frame. A long lens needs more.</param>\n    internal void ShowAll(float passed, float fluent = Fluent)\n")
s=s.replace("animal.At.DistanceTo(_eye) / Fluent)","animal.At.DistanceTo(_eye) / fluent)")
save(p,s)

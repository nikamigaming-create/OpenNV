"""names.py <script> ...: names a script uses that neither it nor what it imports whole ever defines. Reads the source only, runs nothing."""
import ast,builtins,symtable,sys
from pathlib import Path
def defined(f,seen=()):
    out=set()
    for n in ast.walk(ast.parse(Path(f).read_text(encoding='utf8'))):
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)):out.add(n.name)
        elif isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store):out.add(n.id)
        elif isinstance(n,ast.Import):out|={(a.asname or a.name).split('.')[0] for a in n.names}
        elif isinstance(n,ast.ImportFrom):
            for a in n.names:
                if a.name=='*' and Path(n.module+'.py').exists() and n.module not in seen:out|=defined(n.module+'.py',(*seen,n.module))
                else:out.add(a.asname or a.name)
    return out
def walk(t,ok,where,bad):
    for s in t.get_symbols():
        if s.is_referenced() and (s.is_global() or t.get_type()=='module') and not s.is_assigned() and not s.is_imported() and s.get_name() not in ok:bad.add((s.get_name(),where))
    for c in t.get_children():walk(c,ok,c.get_name() if c.get_name() not in('lambda','genexpr','listcomp') else where,bad)
for f in sys.argv[1:]:
    src=Path(f).read_text(encoding='utf8');top=symtable.symtable(src,f,'exec');own={s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()};star=set()
    for n in ast.parse(src).body:
        if isinstance(n,ast.ImportFrom) and n.names[0].name=='*':star|=defined(n.module+'.py',(n.module,))
    bad=set();walk(top,own|star|set(dir(builtins))|{'__file__','__name__'},'top',bad);print(f,sorted(bad) or 'every name is known')
